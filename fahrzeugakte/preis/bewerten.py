"""Bewertung der Fahrzeuge aus den Fahrzeugakten (Teil 1): eine Zahl mit Evidenz.

Die Akte liefert, was belegt ist: Modell, Laufleistung mit Evidenzgrad, Konflikte, frühere
Kaufpreise aus Kaufverträgen. Was kein Beleg hergibt (Zustandsnote aus einer Besichtigung,
matching numbers aus einem Gutachten), kommt aus dem Bewertungsauftrag. Fehlt etwas, wird
konservativ bewertet und es steht als Vorbehalt in der Bewertung.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Optional

from .. import normalisieren as N
from .bereinigen import Verkauf, modell_schluessel
from .markt import MODELLE, WECHSELKURS
from .modell import (Merkmale, Ridge, SegmentMedian, Vorverkauf, conformal_q)

GEWICHT_EVIDENZ = {"A": 1.0, "B": 0.75, "C": 0.25, "D": 0.0}


def dokumentation_aus_akte(akte: dict, grade: dict[str, str]) -> tuple[float, str]:
    """Dokumentations-Score 0..1: belegte Dokumente nach Evidenzgrad, Abzug je Konflikt.
    Die Gewichte sind eine bewusst einfache, offengelegte Heuristik."""
    doppelt = {b for _, b in akte["duplikate"]}
    docs = [d for d in akte["dokumente"] if d not in doppelt]
    punkte = sum(GEWICHT_EVIDENZ.get(grade.get(d, "D"), 0) for d in docs)
    abzug = 0.25 * len(akte["konflikte"])
    score = max(0.0, min(1.0, punkte / 4 - abzug))
    return score, f"{len(docs)} Beleg(e) ({punkte:.2f} Punkte), {len(akte['konflikte'])} Konflikt(e) → {score:.2f}"


def _chf(betrag: float, waehrung: Optional[str], jahr: int) -> Optional[float]:
    kurse = WECHSELKURS.get(waehrung or "")
    return betrag * kurse[jahr] if kurse and jahr in kurse else None


def vorverkauf_finden(fz: str, segment: str, stichtag: date, verkaeufe: list[Verkauf], sm: SegmentMedian,
                      kaufvertraege: list[dict]) -> Vorverkauf:
    kandidaten = []
    for v in verkaeufe:
        if v.fahrzeug == fz and v.datum < stichtag:
            kandidaten.append((v.datum, v.preis_chf, f"Marktdaten: {v.quelle}"))
    for k in kaufvertraege:
        d = date.fromisoformat(k["datum"])
        chf = _chf(k["betrag"], k["waehrung"], d.year)
        if chf and d < stichtag:
            kandidaten.append((d, chf, f"Kaufvertrag {k['dokument']} (Evidenz {k['evidenz']})"))
    if not kandidaten:
        return Vorverkauf()
    d, preis, quelle = max(kandidaten)
    ref = sm(segment, d)
    if not ref:
        return Vorverkauf()
    return Vorverkauf(math.log(preis / ref), True, d, preis, quelle)


def beitraege(modell: Ridge, m: Merkmale) -> list[dict]:
    """Effekte gegenüber einem Referenzfahrzeug desselben Modells zum selben Stichtag
    (Zustand 2, ohne matching numbers, Dokumentation 0.5, typische Laufleistung)."""
    ref_km = MODELLE[m.segment]["km"]
    teile = []
    z = {1: "zustand_1", 3: "zustand_3", 4: "zustand_4"}.get(m.zustand)
    if z:
        teile.append((f"Zustandsnote {m.zustand}", modell.koeffizient(z)))
    if m.matching:
        teile.append(("matching numbers belegt", modell.koeffizient("matching")))
    teile.append((f"Dokumentation {m.dok:.2f} (Referenz 0.50)", modell.koeffizient("dokumentation") * (m.dok - 0.5)))
    teile.append((f"Laufleistung {m.km:,} km (typisch {ref_km:,})".replace(",", "'"),
                  modell.koeffizient("laufleistung_log2") * math.log2(max(m.km, 5_000) / ref_km)))
    if m.vorverkauf.vorhanden:
        teile.append(("früherer Verkauf dieses Fahrzeugs",
                      modell.koeffizient("vorverkauf_rel") * m.vorverkauf.rel + modell.koeffizient("vorverkauf_vorhanden")))
    return [{"faktor": n, "effekt_prozent": round((math.exp(b) - 1) * 100, 1)} for n, b in teile]


def vergleichsverkaeufe(modell: Ridge, m: Merkmale, verkaeufe: list[Verkauf], n: int = 5) -> list[dict]:
    """Die ähnlichsten Verkäufe desselben Modells der letzten 24 Monate, mit dem Preis auf den
    Stichtag fortgeschrieben (nur die Marktentwicklung, nicht die Fahrzeugunterschiede)."""
    kandidaten = [v for v in verkaeufe if v.modell == m.segment and m.datum - timedelta(days=730) <= v.datum < m.datum]

    def abstand(v):
        return (abs(v.zustand - m.zustand) + 0.5 * abs(math.log2(max(v.km, 5_000) / max(m.km, 5_000)))
                + abs(v.dok - m.dok) + 0.5 * (v.matching != m.matching) + 0.5 * (m.datum - v.datum).days / 730)

    liste = []
    for v in sorted(kandidaten, key=abstand)[:n]:
        damals = Merkmale(v.modell, v.datum, v.zustand, v.matching, v.dok, v.km)
        heute = Merkmale(v.modell, m.datum, v.zustand, v.matching, v.dok, v.km)
        fortgeschrieben = v.preis_chf * math.exp(modell.log_preis(heute) - modell.log_preis(damals))
        liste.append({"datum": v.datum.isoformat(), "quelle": v.quelle, "preis_chf": round(v.preis_chf),
                      "auf_stichtag_chf": round(fortgeschrieben), "zustand": v.zustand, "km": v.km,
                      "matching": v.matching, "dokumentation": v.dok})
    return liste


def bewerten(akten: dict, felder: list[dict], auftraege: dict, modell: Ridge, verkaeufe: list[Verkauf],
             residuen: list[float], version: str) -> list[dict]:
    grade = {e["dokument"]: e["felder"]["fahrgestellnummer"]["evidenzgrad"] for e in felder}
    nach_dok = {e["dokument"]: e["felder"] for e in felder}
    sm = SegmentMedian(verkaeufe)
    q = conformal_q(residuen)
    ergebnisse = []
    for akte in akten["akten"]:
        fz = akte["fahrgestellnummer"]
        sd = akte["stammdaten"]
        segment = modell_schluessel((sd.get("marke") or {}).get("wert"), (sd.get("modell") or {}).get("wert"))
        auftrag = auftraege.get(fz, {})
        vorbehalte = []
        if segment is None:
            ergebnisse.append({"fahrgestellnummer": fz, "bewertung_chf": None,
                               "vorbehalte": ["Modell keinem Marktsegment zuordenbar – keine Bewertung"]})
            continue
        stichtag = date.fromisoformat(auftrag.get("stichtag", date.today().isoformat()))
        km_punkte = akte["km_historie"]
        if km_punkte:
            letzter = km_punkte[-1]
            km = letzter["km"]
            if letzter["evidenzgrad"] in ("C", "D"):
                vorbehalte.append(f"Laufleistung {km:,} km nur mit Evidenzgrad {letzter['evidenzgrad']} belegt "
                                  f"({letzter['dokument']})".replace(",", "'"))
        else:
            km = MODELLE[segment]["km"]
            vorbehalte.append("Keine belegte Laufleistung – typischer Wert angenommen")
        for k in akte["konflikte"]:
            vorbehalte.append(f"Konflikt in der Akte: {k['text']}")
        zustand = auftrag.get("zustand")
        if zustand is None:
            zustand = 3
            vorbehalte.append("Keine Zustandsnote aus Besichtigung – konservativ mit Note 3 bewertet")
        matching = auftrag.get("matching_numbers")
        if matching is None:
            matching = False
            vorbehalte.append("matching numbers nicht belegt – ohne Aufschlag bewertet")
        dok, dok_herleitung = dokumentation_aus_akte(akte, grade)
        kaufvertraege = []
        for d in akte["dokumente"]:
            f = nach_dok.get(d, {})
            if f.get("dokumenttyp", {}).get("wert") == "kaufvertrag" and f.get("betrag", {}).get("wert") and f.get("datum", {}).get("wert"):
                kaufvertraege.append({"dokument": d, "datum": f["datum"]["wert"], "betrag": f["betrag"]["wert"],
                                      "waehrung": f.get("waehrung", {}).get("wert"), "evidenz": f["betrag"]["evidenzgrad"]})
        vv = vorverkauf_finden(fz, segment, stichtag, verkaeufe, sm, kaufvertraege)
        m = Merkmale(segment, stichtag, zustand, matching, dok, km, vv)
        log_p = modell.log_preis(m)
        preis = math.exp(log_p)
        ref = math.exp(modell.log_preis(Merkmale(segment, stichtag, 2, False, 0.5, MODELLE[segment]["km"])))
        vergleich = vergleichsverkaeufe(modell, m, verkaeufe)
        if len(vergleich) < 3:
            vorbehalte.append("Weniger als 3 Vergleichsverkäufe in den letzten 24 Monaten")
        ergebnisse.append({
            "fahrgestellnummer": fz,
            "fahrzeug": f"{MODELLE[segment]['marke']} {(sd.get('modell') or {}).get('wert')}, "
                        f"Baujahr {(sd.get('baujahr') or {}).get('wert') or 'unbekannt'}",
            "stichtag": stichtag.isoformat(),
            "bewertung_chf": int(round(preis)),
            "modellversion": version,
            "interne_unsicherheit": None if q is None else {
                "abdeckung_ziel": 0.8, "von_chf": int(round(preis * math.exp(-q))), "bis_chf": int(round(preis * math.exp(q)))},
            "marktniveau_referenzfahrzeug_chf": int(round(ref)),
            "beitraege": beitraege(modell, m),
            "vorverkauf": None if not vv.vorhanden else {"datum": vv.datum.isoformat(), "preis_chf": round(vv.preis),
                                                         "quelle": vv.quelle,
                                                         "relativ_zum_segment_prozent": round((math.exp(vv.rel) - 1) * 100, 1)},
            "dokumentation": dok_herleitung,
            "eingaben": {"zustand": zustand, "matching_numbers": matching, "km": km,
                         "zustand_quelle": auftrag.get("quelle", "–")},
            "vergleichsverkaeufe": vergleich,
            "vorbehalte": vorbehalte,
        })
    return ergebnisse
