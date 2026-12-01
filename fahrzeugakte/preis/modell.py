"""Bewertungsmodell: hedonische Regression auf den logarithmierten Preis.

Warum kein Black-Box-Modell? HICON-PRICE soll eine Zahl *mit Evidenz* liefern. Bei einem
log-linearen Modell ist jeder Effekt direkt ablesbar („matching numbers: +11 %“), und die
Bewertung lässt sich in Beiträge und Vergleichsverkäufe zerlegen.

Merkmale:
- Marktsegment (Modell) mit eigenem, stückweise linearem Zeittrend (Knoten jährlich)
- Zustandsnote, matching numbers, Dokumentation, Laufleistung relativ zum Segment
- Vorverkauf: lag derselbe Wagen früher über oder unter dem Segment? (nur Vergangenheit!)

Unsicherheit: Split-Conformal. Das Intervall stammt aus den tatsächlichen Fehlern der
letzten 12 Monate, die das Modell *vor* deren Bekanntwerden gemacht hat.
"""
from __future__ import annotations

import math
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import median
from typing import Optional

import numpy as np

from .bereinigen import Verkauf
from .markt import MODELLE

SEGMENTE = list(MODELLE)
BASISJAHR = 2016
KNOTEN = [2.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]  # Jahre seit 2016: 2018, 2020 … 2025
LAMBDA = 2.0  # Ridge-Strafterm, vorab festgelegt (nicht auf dem Backtest optimiert)
ZIEL_ABDECKUNG = 0.80


def jahre(d: date) -> float:
    return (d - date(BASISJAHR, 1, 1)).days / 365.25


@dataclass
class Vorverkauf:
    """Relativer Preis des letzten früheren Verkaufs desselben Fahrzeugs gegenüber dem
    Segment-Median zu jenem Zeitpunkt (log). 0, wenn keiner bekannt ist."""
    rel: float = 0.0
    vorhanden: bool = False
    datum: Optional[date] = None
    preis: Optional[float] = None
    quelle: str = ""


class SegmentMedian:
    """Median der Segmentpreise in den 365 Tagen bis zu einem Datum, nur aus Vergangenheit."""

    def __init__(self, verkaeufe: list[Verkauf]):
        self.je_segment: dict[str, list[tuple[date, float]]] = {}
        for v in sorted(verkaeufe, key=lambda v: v.datum):
            self.je_segment.setdefault(v.modell, []).append((v.datum, v.preis_chf))

    def __call__(self, segment: str, bis: date, tage: int = 365) -> Optional[float]:
        liste = self.je_segment.get(segment, [])
        daten = [d for d, _ in liste]
        hi = bisect_left(daten, bis + timedelta(days=1))
        lo = bisect_left(daten, bis - timedelta(days=tage))
        werte = [p for _, p in liste[lo:hi]]
        return median(werte) if len(werte) >= 3 else None


def vorverkaeufe(verkaeufe: list[Verkauf], leck: bool = False) -> dict[int, Vorverkauf]:
    """Für jeden Verkauf den letzten *früheren* Verkauf desselben Fahrzeugs.

    leck=True baut absichtlich den typischen Fehler nach: Es wird der zeitlich nächste
    andere Verkauf genommen, auch wenn er in der Zukunft liegt. Das sieht im Backtest
    grossartig aus und ist im Betrieb unmöglich."""
    sm = SegmentMedian(verkaeufe)
    je_fz: dict[str, list[Verkauf]] = {}
    for v in verkaeufe:
        je_fz.setdefault(v.fahrzeug, []).append(v)
    ergebnis = {}
    for liste in je_fz.values():
        liste.sort(key=lambda v: v.datum)
        for v in liste:
            if leck:
                andere = [w for w in liste if w is not v]
                frueher = min(andere, key=lambda w: abs((w.datum - v.datum).days), default=None)
            else:
                frueher = max((w for w in liste if w.datum < v.datum), key=lambda w: w.datum, default=None)
            ergebnis[v.zeile] = _vv(frueher, sm)
    return ergebnis


def _vv(frueher: Optional[Verkauf], sm: SegmentMedian) -> Vorverkauf:
    if frueher is None:
        return Vorverkauf()
    ref = sm(frueher.modell, frueher.datum)
    if not ref:
        return Vorverkauf()
    return Vorverkauf(math.log(frueher.preis_chf / ref), True, frueher.datum, frueher.preis_chf, frueher.quelle)


@dataclass
class Merkmale:
    segment: str
    datum: date
    zustand: int
    matching: bool
    dok: float
    km: int
    vorverkauf: Vorverkauf = field(default_factory=Vorverkauf)


def merkmale_aus(v: Verkauf, vv: Optional[Vorverkauf] = None) -> Merkmale:
    return Merkmale(v.modell, v.datum, v.zustand, v.matching, v.dok, v.km, vv or Vorverkauf())


def spaltennamen(mit_vorverkauf: bool = True) -> list[str]:
    namen = []
    for s in SEGMENTE:
        namen += [f"{s}:basis", f"{s}:trend"] + [f"{s}:knick{2016 + int(k)}" for k in KNOTEN]
    namen += ["zustand_1", "zustand_3", "zustand_4", "matching", "dokumentation", "laufleistung_log2"]
    if mit_vorverkauf:
        namen += ["vorverkauf_rel", "vorverkauf_vorhanden"]
    return namen


def zeile(m: Merkmale, mit_vorverkauf: bool = True) -> list[float]:
    t = jahre(m.datum)
    x = []
    for s in SEGMENTE:
        an = 1.0 if s == m.segment else 0.0
        x += [an, an * t] + [an * max(0.0, t - k) for k in KNOTEN]
    x += [float(m.zustand == 1), float(m.zustand == 3), float(m.zustand == 4), float(m.matching),
          m.dok, math.log2(max(m.km, 5_000) / MODELLE[m.segment]["km"])]
    if mit_vorverkauf:
        x += [m.vorverkauf.rel, float(m.vorverkauf.vorhanden)]
    return x


class Ridge:
    def __init__(self, mit_vorverkauf: bool = True, lam: float = LAMBDA):
        self.mit_vorverkauf = mit_vorverkauf
        self.lam = lam
        self.namen = spaltennamen(mit_vorverkauf)
        self.beta: Optional[np.ndarray] = None

    def fit(self, X: list[list[float]], y: list[float]) -> "Ridge":
        A, b = np.asarray(X), np.asarray(y)
        strafe = np.full(A.shape[1], self.lam)
        strafe[[i for i, n in enumerate(self.namen) if n.endswith(":basis")]] = 1e-6  # Niveaus nicht bestrafen
        self.beta = np.linalg.solve(A.T @ A + np.diag(strafe), A.T @ b)
        return self

    def log_preis(self, m: Merkmale) -> float:
        return float(np.asarray(zeile(m, self.mit_vorverkauf)) @ self.beta)

    def koeffizient(self, name: str) -> float:
        return float(self.beta[self.namen.index(name)])


def trainieren(verkaeufe: list[Verkauf], vv: dict[int, Vorverkauf], mit_vorverkauf: bool = True) -> Ridge:
    X = [zeile(merkmale_aus(v, vv.get(v.zeile)), mit_vorverkauf) for v in verkaeufe]
    y = [math.log(v.preis_chf) for v in verkaeufe]
    return Ridge(mit_vorverkauf).fit(X, y)


def basislinie(verkaeufe: list[Verkauf], segment: str, stichtag: date) -> Optional[float]:
    """Einfache Vergleichsmethode: Median desselben Modells in den letzten 12 (sonst 24) Monaten."""
    for tage in (365, 730):
        werte = [v.preis_chf for v in verkaeufe if v.modell == segment and stichtag - timedelta(days=tage) <= v.datum < stichtag]
        if len(werte) >= 3:
            return median(werte)
    return None


def conformal_q(residuen: list[float], ziel: float = ZIEL_ABDECKUNG) -> Optional[float]:
    """Quantil der absoluten log-Fehler mit endlicher Stichprobenkorrektur."""
    if len(residuen) < 10:
        return None
    r = sorted(abs(x) for x in residuen)
    k = min(len(r) - 1, math.ceil((len(r) + 1) * ziel) - 1)
    return r[k]
