"""Fiktive Marktdaten: Auktionsergebnisse und Händlerangebote 2016–2026.

Alles ist erfunden – Auktionshäuser, Händler, Fahrzeuge, Preise. Die Daten folgen einem
bekannten, verborgenen Preismodell, damit sich messen lässt, ob Bereinigung und Bewertung
funktionieren. Absichtlich eingebaute Stolpersteine, wie in echten Marktdaten:

- verschiedene Währungen (CHF, EUR, GBP)
- manche Häuser melden den Zuschlag ohne, andere mit Aufgeld (Käuferprovision)
- unverkaufte Lose und Händler-Angebotspreise (keine echten Transaktionspreise)
- dasselbe Los doppelt erfasst (z. B. von zwei Quellen eingelesen)
- dasselbe Fahrzeug über die Jahre mehrfach verkauft (Wiederverkäufe)
- Fahrgestellnummern mit Leerzeichen, Bindestrichen oder O statt 0
- ein Fahrzeug-individueller Wertfaktor (Farbe, Historie, „Ausstrahlung“), der in keinem
  Feld steht, aber bei Wiederverkäufen erhalten bleibt
- in den letzten Monaten eine Verschiebung im Angebot (mehr Restaurierungsobjekte) und
  ein nachgebender Markt – damit das Monitoring etwas zu melden hat
"""
from __future__ import annotations

import csv
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

# Modell-Schlüssel, Basispreis in CHF (Zustand 2, Stand Anfang 2016), Baujahre, typische km
MODELLE = {
    "porsche_911t":   {"marke": "Porsche", "modell": "911 T 2.4 Coupé", "basis": 118_000, "jahre": (1972, 1973), "km": 110_000, "fg": "911{j}{n:05d}"},
    "mb_280sl":       {"marke": "Mercedes-Benz", "modell": "280 SL", "basis": 112_000, "jahre": (1968, 1971), "km": 120_000, "fg": "113044{j}{n:06d}"},
    "jaguar_etype":   {"marke": "Jaguar", "modell": "E-Type Series 1 4.2 Roadster", "basis": 170_000, "jahre": (1964, 1967), "km": 95_000, "fg": "1E1{n:04d}"},
    "bmw_m3e30":      {"marke": "BMW", "modell": "M3 (E30)", "basis": 52_000, "jahre": (1986, 1991), "km": 150_000, "fg": "WBSAK03{n:02d}0J{n2:07d}"},
    "ferrari_308gtb": {"marke": "Ferrari", "modell": "308 GTB", "basis": 98_000, "jahre": (1976, 1980), "km": 55_000, "fg": "F106AB{n:05d}"},
    "alfa_giulia":    {"marke": "Alfa Romeo", "modell": "Giulia Sprint GT", "basis": 52_000, "jahre": (1963, 1966), "km": 85_000, "fg": "AR{n:06d}"},
    "vw_kaefer":      {"marke": "Volkswagen", "modell": "Käfer 1200", "basis": 14_000, "jahre": (1960, 1966), "km": 120_000, "fg": "{n:07d}"},
}

# Jährliche Marktentwicklung je Modell (verborgen). Gemeinsamer Zyklus plus Modelltrend.
ZYKLUS = {2016: -0.02, 2017: -0.03, 2018: -0.02, 2019: -0.01, 2020: -0.05, 2021: 0.12,
          2022: 0.10, 2023: -0.02, 2024: -0.04, 2025: -0.03, 2026: -0.06}
TREND = {"porsche_911t": 0.02, "mb_280sl": 0.0, "jaguar_etype": -0.01, "bmw_m3e30": 0.08,
         "ferrari_308gtb": 0.02, "alfa_giulia": 0.01, "vw_kaefer": -0.01}
ZUSTAND = {1: 1.38, 2: 1.0, 3: 0.70, 4: 0.42}  # Zustandsnote 1 = Concours, 4 = Restaurierungsobjekt

QUELLEN = {
    # name: (typ, währung, meldet_mit_aufgeld, aufgeld_satz)
    "Auktionshaus Seeblick (Zürich)": ("auktion", "CHF", True, 0.15),
    "Alpen Classic Auctions (Gstaad)": ("auktion", "CHF", False, 0.12),
    "Rheinland Classic Auktionen (Köln)": ("auktion", "EUR", False, 0.17),
    "Marston Auctions (Coventry)": ("auktion", "GBP", False, 0.125),
    "Garage Klassik Huber (Händler)": ("haendler", "CHF", None, 0.0),
    "Oldtimer Galerie Rhein (Händler)": ("haendler", "EUR", None, 0.0),
}

# Ungefähre Jahresmittelkurse (fiktiv vereinfacht): 1 Einheit = x CHF
WECHSELKURS = {
    "EUR": {2016: 1.09, 2017: 1.11, 2018: 1.15, 2019: 1.11, 2020: 1.07, 2021: 1.08, 2022: 1.00,
            2023: 0.97, 2024: 0.95, 2025: 0.94, 2026: 0.93},
    "GBP": {2016: 1.33, 2017: 1.27, 2018: 1.30, 2019: 1.27, 2020: 1.20, 2021: 1.26, 2022: 1.18,
            2023: 1.12, 2024: 1.12, 2025: 1.10, 2026: 1.08},
    "CHF": {j: 1.0 for j in range(2016, 2027)},
}

START, ENDE = date(2016, 1, 1), date(2026, 10, 31)

# (id, Datum, Quelle, Segment, Fahrgestellnummer wie gemeldet, Baujahr, km, Zustand, matching, Doku)
BEKANNTE = [
    ("akte_B", date(2017, 5, 20), "Auktionshaus Seeblick (Zürich)", "mb_280sl", "113044 12 004567", 1969, 128_000, 2, True, 0.6),
    ("akte_D", date(2023, 9, 16), "Alpen Classic Auctions (Gstaad)", "bmw_m3e30", "WBSAK0309J2195472", 1988, 171_000, 2, True, 0.5),
]


def index(modell: str, d: date) -> float:
    """Verborgener Marktindex (Anfang 2016 = 1), stetig über das Jahr interpoliert."""
    wert = 1.0
    for j in range(2016, d.year):
        wert *= math.exp(ZYKLUS[j] + TREND[modell])
    anteil = (d.timetuple().tm_yday - 1) / 365
    return wert * math.exp((ZYKLUS[d.year] + TREND[modell]) * anteil)


def wahrer_preis(m: str, d: date, zustand: int, matching: bool, dok: float, km: int, faktor: float) -> float:
    info = MODELLE[m]
    km_effekt = -0.05 * math.log2(max(km, 5_000) / info["km"])
    if m == "bmw_m3e30":
        km_effekt *= 2.5  # bei Youngtimern zählt die Laufleistung mehr
    return (info["basis"] * index(m, d) * ZUSTAND[zustand] * (1.12 if matching else 1.0)
            * (0.92 + 0.16 * dok) * math.exp(km_effekt) * faktor)


def _fgnr_schreibweise(fg: str, rnd: random.Random) -> str:
    r = rnd.random()
    if r < 0.12 and len(fg) > 6:
        return f"{fg[:3]} {fg[3:6]} {fg[6:]}"
    if r < 0.18 and len(fg) > 6:
        return f"{fg[:6]}-{fg[6:]}"
    if r < 0.23 and "0" in fg[1:]:
        i = fg.index("0", 1)
        return fg[:i] + "O" + fg[i + 1:]
    return fg


def erzeugen(ordner: Path, seed: int = 7) -> Path:
    rnd = random.Random(seed)
    ordner.mkdir(parents=True, exist_ok=True)
    fahrzeuge = []
    for m, info in MODELLE.items():
        anzahl = {"vw_kaefer": 75, "jaguar_etype": 65}.get(m, 85)
        for n in range(anzahl):
            j = rnd.randint(*info["jahre"])
            fg = info["fg"].format(j=str(j)[-1], n=1000 + n * 37, n2=2_100_000 + n * 911)
            fahrzeuge.append({
                "id": f"{m}_{n:03d}", "modell": m, "baujahr": j, "fgnr": fg,
                "zustand": rnd.choices([1, 2, 3, 4], [0.12, 0.48, 0.28, 0.12])[0],
                "matching": rnd.random() < 0.6, "dok": round(rnd.betavariate(2, 2), 2),
                "km": int(info["km"] * rnd.lognormvariate(0, 0.35)),
                "faktor": rnd.lognormvariate(0, 0.16),  # verborgen, bleibt bei Wiederverkauf
            })

    zeilen, wahr = [], []
    tage = (ENDE - START).days
    for fz in fahrzeuge:
        n_verkauf = rnd.choices([1, 2, 3], [0.62, 0.28, 0.10])[0]
        daten = sorted(START + timedelta(days=rnd.randrange(tage)) for _ in range(n_verkauf))
        km = fz["km"]
        for d in daten:
            km += rnd.randint(300, 4000) * max(1, (d.year - 2016) // 3)
            zustand, dok = fz["zustand"], fz["dok"]
            # Drift: in den letzten 6 Monaten kommen mehr Restaurierungsobjekte auf den Markt
            if d >= date(2026, 5, 1) and rnd.random() < 0.35:
                zustand = 4 if rnd.random() < 0.6 else 3
            quelle = rnd.choices(list(QUELLEN), [0.27, 0.19, 0.18, 0.14, 0.12, 0.10])[0]
            typ, waehrung, mit_aufgeld, aufgeld = QUELLEN[quelle]
            kurs = WECHSELKURS[waehrung][d.year]
            preis_chf = wahrer_preis(fz["modell"], d, zustand, fz["matching"], dok, km, fz["faktor"])
            preis_chf *= rnd.lognormvariate(0, 0.07)  # Tagesform der Auktion
            if typ == "haendler":
                ergebnis, preis = "angebot", preis_chf * rnd.uniform(1.08, 1.20) / kurs
            elif rnd.random() < 0.14:
                ergebnis, preis = "nicht verkauft", None
            else:
                ergebnis = "verkauft"
                zuschlag = preis_chf / (1 + aufgeld)  # wahrer Preis = Kosten inkl. Aufgeld
                preis = (zuschlag * (1 + aufgeld) if mit_aufgeld else zuschlag) / kurs
            info = MODELLE[fz["modell"]]
            z = {
                "quelle": quelle, "datum": d.isoformat(), "los": f"L{rnd.randint(100, 999)}",
                "marke": info["marke"], "modell": info["modell"], "baujahr": fz["baujahr"],
                "fahrgestellnummer": _fgnr_schreibweise(fz["fgnr"], rnd),
                "kilometer": km, "zustand": zustand, "matching_numbers": "ja" if fz["matching"] else "nein",
                "dokumentation": dok, "ergebnis": ergebnis,
                "preis": None if preis is None else round(preis, -1 if preis < 50_000 else -2),
                "waehrung": waehrung,
            }
            zeilen.append(z)
            wahr.append({"fahrzeug": fz["id"], "doppelt_von": None})
            if rnd.random() < 0.05:  # doppelt erfasst
                kopie = dict(z, fahrgestellnummer=_fgnr_schreibweise(fz["fgnr"], rnd), los=z["los"])
                zeilen.append(kopie)
                wahr.append({"fahrzeug": fz["id"], "doppelt_von": len(zeilen) - 2})

    # Zwei Fahrzeuge aus den Fahrzeugakten (Teil 1) tauchen auch in den Marktdaten auf
    for fz_id, d, quelle, m, fg, bj, km, zustand, matching, dok in BEKANNTE:
        typ, waehrung, mit_aufgeld, aufgeld = QUELLEN[quelle]
        kurs = WECHSELKURS[waehrung][d.year]
        p = wahrer_preis(m, d, zustand, matching, dok, km, 1.06)
        info = MODELLE[m]
        zeilen.append({"quelle": quelle, "datum": d.isoformat(), "los": f"L{rnd.randint(100, 999)}",
                       "marke": info["marke"], "modell": info["modell"], "baujahr": bj, "fahrgestellnummer": fg,
                       "kilometer": km, "zustand": zustand, "matching_numbers": "ja" if matching else "nein",
                       "dokumentation": dok, "ergebnis": "verkauft",
                       "preis": round((p if mit_aufgeld else p / (1 + aufgeld)) / kurs, -2), "waehrung": waehrung})
        wahr.append({"fahrzeug": fz_id, "doppelt_von": None})

    reihenfolge = sorted(range(len(zeilen)), key=lambda i: (zeilen[i]["datum"], rnd.random()))
    neu = {alt: n for n, alt in enumerate(reihenfolge)}
    zeilen = [zeilen[i] for i in reihenfolge]
    wahr = [dict(wahr[i], doppelt_von=None if wahr[i]["doppelt_von"] is None else neu[wahr[i]["doppelt_von"]])
            for i in reihenfolge]

    pfad = ordner / "marktdaten_roh.csv"
    with open(pfad, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(zeilen[0]), delimiter=";")
        w.writeheader()
        w.writerows(zeilen)
    (ordner / "referenz_markt.json").write_text(json.dumps({
        "hinweis": "Verborgene Wahrheit der fiktiven Marktdaten, nur für die Auswertung der Bereinigung.",
        "zeilen": wahr,
    }, ensure_ascii=False), encoding="utf-8")
    return pfad
