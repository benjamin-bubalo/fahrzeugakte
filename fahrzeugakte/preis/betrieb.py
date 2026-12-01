"""Versionierung und Monitoring im Kleinen.

Versionierung: Jede Modellversion bekommt eine ID aus Datum und Prüfsumme über Trainingsdaten
und Parameter. Die Modellkarte hält fest, womit trainiert wurde, welche Koeffizienten gelten
und wie gut das Modell im Backtest war. Jede Bewertung nennt ihre Modellversion.

Monitoring: Verschieben sich die neuen Marktdaten gegenüber den Trainingsdaten (Population
Stability Index), und wird das Modell in den letzten Monaten schlechter oder verzerrt?
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from datetime import date, timedelta
from statistics import median

from .backtest import Prognose
from .bereinigen import Verkauf
from .modell import KNOTEN, LAMBDA, Ridge

CODE_VERSION = "preis-1.0"
PSI_BEOBACHTEN, PSI_ALARM = 0.10, 0.25


def version_id(verkaeufe: list[Verkauf], stichtag: date) -> str:
    h = hashlib.sha256()
    for v in sorted(verkaeufe, key=lambda v: (v.datum, v.fahrzeug, v.preis_chf)):
        h.update(f"{v.datum}|{v.fahrzeug}|{v.modell}|{v.preis_chf:.0f}|{v.zustand}|{v.km}|{v.dok}|{v.matching}\n".encode())
    h.update(json.dumps({"code": CODE_VERSION, "lambda": LAMBDA, "knoten": KNOTEN}).encode())
    return f"{stichtag:%Y%m%d}-{h.hexdigest()[:10]}"


def modellkarte(modell: Ridge, verkaeufe: list[Verkauf], version: str, backtest: dict, bereinigung: dict) -> dict:
    return {
        "version": version,
        "code": CODE_VERSION,
        "erstellt": date.today().isoformat(),
        "modelltyp": "Ridge-Regression auf log(Preis), Zeittrend je Segment stückweise linear",
        "parameter": {"lambda": LAMBDA, "knoten_jahre": [2016 + k for k in KNOTEN]},
        "trainingsdaten": {"anzahl": len(verkaeufe), "von": min(v.datum for v in verkaeufe).isoformat(),
                           "bis": max(v.datum for v in verkaeufe).isoformat(),
                           "segmente": dict(Counter(v.modell for v in verkaeufe))},
        "bereinigung": bereinigung,
        "backtest": backtest["hauptmodell"],
        "koeffizienten": {n: round(float(b), 5) for n, b in zip(modell.namen, modell.beta)},
        "hinweis": "Fiktive Marktdaten. Die Kennzahlen zeigen die Methode, nicht die Genauigkeit am echten Markt.",
    }


def psi(referenz: list, aktuell: list) -> float:
    """Population Stability Index über Kategorien. Werte über 0.25 gelten als deutliche
    Verschiebung, 0.10–0.25 als beobachten."""
    kats = set(referenz) | set(aktuell)
    r, a = Counter(referenz), Counter(aktuell)
    wert = 0.0
    for k in kats:
        pr = max(r[k] / len(referenz), 1e-4)
        pa = max(a[k] / len(aktuell), 1e-4)
        wert += (pa - pr) * math.log(pa / pr)
    return wert


def _km_klasse(km: int) -> str:
    return "<50k" if km < 50_000 else "50–100k" if km < 100_000 else "100–150k" if km < 150_000 else ">150k"


def monitoring(verkaeufe: list[Verkauf], prognosen: list[Prognose], roh: list[dict], monate: int = 6) -> dict:
    ende = max(v.datum for v in verkaeufe)
    grenze = ende - timedelta(days=30 * monate)
    ref_start = grenze - timedelta(days=730)
    ref = [v for v in verkaeufe if ref_start <= v.datum < grenze]
    akt = [v for v in verkaeufe if v.datum >= grenze]
    signale = {
        "zustand": psi([v.zustand for v in ref], [v.zustand for v in akt]),
        "segmentmix": psi([v.modell for v in ref], [v.modell for v in akt]),
        "laufleistung": psi([_km_klasse(v.km) for v in ref], [_km_klasse(v.km) for v in akt]),
    }

    def unverkauft(von, bis):
        lose = [z for z in roh if z["ergebnis"] != "angebot" and von <= date.fromisoformat(z["datum"]) < bis]
        return sum(z["ergebnis"] == "nicht verkauft" for z in lose) / len(lose) if lose else None

    p_ref = [p for p in prognosen if ref_start <= p.datum < grenze]
    p_akt = [p for p in prognosen if p.datum >= grenze]
    fehler = {
        "median_abweichung_referenz": median(abs(p.fehler) for p in p_ref) if p_ref else None,
        "median_abweichung_aktuell": median(abs(p.fehler) for p in p_akt) if p_akt else None,
        "verzerrung_aktuell": median(p.fehler for p in p_akt) if p_akt else None,
        "abdeckung_aktuell": (sum(p.im_intervall for p in p_akt if p.im_intervall is not None)
                              / max(1, sum(p.im_intervall is not None for p in p_akt))) if p_akt else None,
    }
    meldungen = []
    for name, w in signale.items():
        if w >= PSI_ALARM:
            meldungen.append(f"ALARM: deutliche Verschiebung bei {name} (PSI {w:.2f})")
        elif w >= PSI_BEOBACHTEN:
            meldungen.append(f"Beobachten: Verschiebung bei {name} (PSI {w:.2f})")
    if fehler["verzerrung_aktuell"] is not None and abs(fehler["verzerrung_aktuell"]) > 0.05:
        richtung = "über" if fehler["verzerrung_aktuell"] > 0 else "unter"
        meldungen.append(f"Modell {richtung}schätzt zuletzt im Median um {abs(fehler['verzerrung_aktuell']):.0%}")
    if fehler["median_abweichung_aktuell"] and fehler["median_abweichung_referenz"] and \
            fehler["median_abweichung_aktuell"] > 1.3 * fehler["median_abweichung_referenz"]:
        meldungen.append("Fehler zuletzt mehr als 30 % höher als im Referenzzeitraum")
    if len(akt) < 50:
        meldungen.append(f"Hinweis: nur {len(akt)} Verkäufe im aktuellen Fenster – der PSI ist bei kleinen "
                         "Stichproben unsicher, einzelne Signale können Zufall sein")
    zustand_ref = Counter(v.zustand for v in ref)
    zustand_akt = Counter(v.zustand for v in akt)
    return {
        "referenz": f"{ref_start} bis {grenze - timedelta(days=1)} ({len(ref)} Verkäufe)",
        "aktuell": f"{grenze} bis {ende} ({len(akt)} Verkäufe)",
        "psi": {k: round(v, 3) for k, v in signale.items()},
        "zustand_anteile": {"referenz": {k: round(zustand_ref[k] / len(ref), 2) for k in sorted(zustand_ref)},
                            "aktuell": {k: round(zustand_akt[k] / len(akt), 2) for k in sorted(zustand_akt)}},
        "quote_unverkauft": {"referenz": unverkauft(ref_start, grenze), "aktuell": unverkauft(grenze, ende + timedelta(days=1))},
        "fehler": fehler,
        "meldungen": meldungen or ["Keine Auffälligkeiten"],
    }
