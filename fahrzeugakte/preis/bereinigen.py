"""Marktdaten bereinigen: aus Roh-Einträgen werden vergleichbare Transaktionspreise.

1. Nur echte Verkäufe zählen: unverkaufte Lose fallen weg, Händler-Angebotspreise werden
   getrennt gehalten (Angebot ist nicht Transaktion).
2. Einheitliche Basis: alles in CHF und inklusive Aufgeld, also das, was der Käufer bezahlt.
3. Doppelt erfasste Lose werden entfernt.
4. Fahrgestellnummern werden normalisiert (Leerzeichen, Bindestriche, O/0), damit
   Wiederverkäufe desselben Fahrzeugs zusammengefunden werden.

Wechselkurse und Aufgeld-Sätze sind öffentlich bekannte Konditionen und dürfen verwendet
werden. Die verborgene Wahrheit (referenz_markt.json) dient nur zur Messung.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

from .. import normalisieren as N
from .markt import MODELLE, QUELLEN, WECHSELKURS


@dataclass
class Verkauf:
    zeile: int
    datum: date
    modell: str
    fahrzeug: str  # normalisierte Fahrgestellnummer
    preis_chf: float
    zustand: int
    matching: bool
    dok: float
    km: int
    baujahr: int
    quelle: str


def modell_schluessel(marke: Optional[str], modell: Optional[str]) -> Optional[str]:
    """Ordnet freie Modellbezeichnungen (auch aus der Fahrzeugakte) einem Marktsegment zu."""
    t = N.text_norm(f"{marke or ''} {modell or ''}")
    regeln = [("porsche_911t", ("911",)), ("mb_280sl", ("280 sl", "280sl")), ("jaguar_etype", ("e-type", "e type")),
              ("bmw_m3e30", ("m3",)), ("ferrari_308gtb", ("308",)), ("alfa_giulia", ("giulia",)),
              ("vw_kaefer", ("käfer", "kaefer", "beetle"))]
    for schluessel, muster in regeln:
        if any(m in t for m in muster):
            return schluessel
    return None


def lesen(pfad: Path) -> list[dict]:
    with open(pfad, encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def bereinigen(roh: list[dict]) -> tuple[list[Verkauf], dict]:
    stat = {"roh": len(roh), "nicht_verkauft": 0, "angebote": 0, "unbekanntes_modell": 0, "duplikate": 0}
    verkaeufe: list[Verkauf] = []
    gesehen: dict[tuple, int] = {}
    duplikat_zeilen = []
    for i, z in enumerate(roh):
        if z["ergebnis"] == "nicht verkauft" or not z["preis"]:
            stat["nicht_verkauft"] += 1
            continue
        if z["ergebnis"] == "angebot":
            stat["angebote"] += 1
            continue
        m = modell_schluessel(z["marke"], z["modell"])
        if m is None:
            stat["unbekanntes_modell"] += 1
            continue
        d = date.fromisoformat(z["datum"])
        typ, waehrung, mit_aufgeld, aufgeld = QUELLEN[z["quelle"]]
        preis = float(z["preis"]) * WECHSELKURS[z["waehrung"]][d.year]
        if not mit_aufgeld:
            preis *= 1 + aufgeld
        fz = N.fgnr_vergleich(N.fgnr(z["fahrgestellnummer"]))
        schluessel = (z["quelle"], z["datum"], fz, round(preis))
        if schluessel in gesehen:
            stat["duplikate"] += 1
            duplikat_zeilen.append((i, gesehen[schluessel]))  # (entfernt, behalten)
            continue
        gesehen[schluessel] = i
        verkaeufe.append(Verkauf(i, d, m, fz, preis, int(z["zustand"]), z["matching_numbers"] == "ja",
                                 float(z["dokumentation"]), int(z["kilometer"]), int(z["baujahr"]), z["quelle"]))
    stat["verkaeufe"] = len(verkaeufe)
    stat["fahrzeuge"] = len({v.fahrzeug for v in verkaeufe})
    stat["wiederverkaeufe"] = stat["verkaeufe"] - stat["fahrzeuge"]
    stat["_duplikat_zeilen"] = duplikat_zeilen
    return verkaeufe, stat


def bereinigung_messen(verkaeufe: list[Verkauf], stat: dict, referenz: Path) -> dict:
    """Wie gut wurden Duplikate und Wiederverkäufe erkannt? (gegen die verborgene Wahrheit)"""
    wahr = json.loads(referenz.read_text(encoding="utf-8"))["zeilen"]
    # Ein Duplikat ist ein Paar; welche der beiden Zeilen entfernt wird, ist egal.
    erkannt = {tuple(sorted(p)) for p in stat["_duplikat_zeilen"]}
    relevant = {v.zeile for v in verkaeufe} | {i for p in erkannt for i in p}
    echte_dup = {tuple(sorted((i, w["doppelt_von"]))) for i, w in enumerate(wahr)
                 if w["doppelt_von"] is not None and i in relevant}
    # Zuordnung: zwei Verkäufe gehören genau dann zusammen, wenn sie dasselbe Fahrzeug sind
    paare_ok = paare_falsch = paare_verpasst = 0
    for a_i, a in enumerate(verkaeufe):
        for b in verkaeufe[a_i + 1:]:
            gleich_wahr = wahr[a.zeile]["fahrzeug"] == wahr[b.zeile]["fahrzeug"]
            gleich_ist = a.fahrzeug == b.fahrzeug
            if gleich_wahr and gleich_ist:
                paare_ok += 1
            elif gleich_ist:
                paare_falsch += 1
            elif gleich_wahr:
                paare_verpasst += 1
    return {
        "duplikate_erkannt": len(erkannt & echte_dup), "duplikate_echt": len(echte_dup),
        "duplikate_fehlalarm": len(erkannt - echte_dup),
        "wiederverkauf_paare_richtig": paare_ok, "wiederverkauf_paare_falsch": paare_falsch,
        "wiederverkauf_paare_verpasst": paare_verpasst,
    }
