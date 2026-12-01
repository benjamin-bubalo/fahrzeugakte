"""Backtest: so bewerten, als stünde man in der Vergangenheit.

Für jeden Monat wird nur mit Verkäufen trainiert, die *vor* diesem Monat stattfanden, und
dann jeder Verkauf des Monats bewertet. Genau so arbeitet das Modell im Betrieb.

Zum Vergleich wird gezeigt, wie zwei typische Datenlecks das Ergebnis schönrechnen:
1. zufällige statt zeitlicher Aufteilung (das Modell „kennt“ die künftige Marktentwicklung)
2. Vorverkaufs-Merkmal aus der Zukunft (der nächste Verkauf desselben Autos wird benutzt)
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import date
from statistics import mean, median
from typing import Optional

from .bereinigen import Verkauf
from .modell import (Vorverkauf, basislinie, conformal_q, merkmale_aus, trainieren,
                     vorverkaeufe)

AUFWAERMEN_AB = date(2022, 1, 1)  # ab hier werden Fehler für die Kalibrierung gesammelt
AUSWERTEN_AB = date(2023, 1, 1)  # ab hier wird gemessen


@dataclass
class Prognose:
    zeile: int
    datum: date
    segment: str
    ist: float
    modell: float
    basislinie: Optional[float]
    q: Optional[float]

    @property
    def fehler(self) -> float:
        return self.modell / self.ist - 1

    @property
    def im_intervall(self) -> Optional[bool]:
        if self.q is None:
            return None
        return abs(math.log(self.ist / self.modell)) <= self.q


def monate(von: date, bis: date):
    d = date(von.year, von.month, 1)
    while d <= bis:
        yield d
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def rollierend(verkaeufe: list[Verkauf], vv: dict[int, Vorverkauf], mit_vorverkauf: bool = True) -> list[Prognose]:
    ende = max(v.datum for v in verkaeufe)
    prognosen: list[Prognose] = []
    for m in monate(AUFWAERMEN_AB, ende):
        naechster = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
        train = [v for v in verkaeufe if v.datum < m]
        test = [v for v in verkaeufe if m <= v.datum < naechster]
        if not test:
            continue
        modell = trainieren(train, vv, mit_vorverkauf)
        # Kalibrierung nur aus Fehlern, die vor diesem Monat bekannt waren (letzte 12 Monate)
        frueh = [math.log(p.ist / p.modell) for p in prognosen if (m - p.datum).days <= 365]
        q = conformal_q(frueh)
        for v in test:
            p = math.exp(modell.log_preis(merkmale_aus(v, vv.get(v.zeile))))
            prognosen.append(Prognose(v.zeile, v.datum, v.modell, v.preis_chf, p, basislinie(train, v.modell, m), q))
    return [p for p in prognosen if p.datum >= AUSWERTEN_AB]


def zufallssplit(verkaeufe: list[Verkauf], vv: dict[int, Vorverkauf], seed: int = 1) -> list[Prognose]:
    """Der Fehler: 5-fache Kreuzvalidierung mit zufälliger Aufteilung über alle Jahre."""
    rnd = random.Random(seed)
    idx = list(range(len(verkaeufe)))
    rnd.shuffle(idx)
    prognosen = []
    for f in range(5):
        test_idx = set(idx[f::5])
        train = [v for i, v in enumerate(verkaeufe) if i not in test_idx]
        modell = trainieren(train, vv)
        for i in test_idx:
            v = verkaeufe[i]
            if v.datum >= AUSWERTEN_AB:
                p = math.exp(modell.log_preis(merkmale_aus(v, vv.get(v.zeile))))
                prognosen.append(Prognose(v.zeile, v.datum, v.modell, v.preis_chf, p, None, None))
    return prognosen


def kennzahlen(prognosen: list[Prognose]) -> dict:
    if not prognosen:
        return {}
    abw = [abs(p.fehler) for p in prognosen]
    basis = [abs(p.basislinie / p.ist - 1) for p in prognosen if p.basislinie]
    abdeckung = [p.im_intervall for p in prognosen if p.im_intervall is not None]
    return {
        "anzahl": len(prognosen),
        "median_abweichung": median(abw),
        "mittlere_abweichung": mean(abw),
        "anteil_innerhalb_10": sum(a <= 0.10 for a in abw) / len(abw),
        "verzerrung": median(p.fehler for p in prognosen),
        "basislinie_median_abweichung": median(basis) if basis else None,
        "intervall_abdeckung": sum(abdeckung) / len(abdeckung) if abdeckung else None,
        "intervall_mittlere_breite": mean(2 * (math.exp(p.q) - 1) for p in prognosen if p.q) if abdeckung else None,
    }


def alles(verkaeufe: list[Verkauf]) -> dict:
    vv_ok = vorverkaeufe(verkaeufe, leck=False)
    vv_leck = vorverkaeufe(verkaeufe, leck=True)
    haupt = rollierend(verkaeufe, vv_ok, mit_vorverkauf=True)
    ergebnis = {
        "hauptmodell": kennzahlen(haupt),
        "ohne_vorverkauf": kennzahlen(rollierend(verkaeufe, vv_ok, mit_vorverkauf=False)),
        "leck_vorverkauf_aus_zukunft": kennzahlen(rollierend(verkaeufe, vv_leck, mit_vorverkauf=True)),
        "leck_zufallssplit": kennzahlen(zufallssplit(verkaeufe, vv_ok)),
        "je_segment": {s: kennzahlen([p for p in haupt if p.segment == s]) for s in sorted({p.segment for p in haupt})},
        "je_jahr": {j: kennzahlen([p for p in haupt if p.datum.year == j]) for j in sorted({p.datum.year for p in haupt})},
    }
    return ergebnis, haupt
