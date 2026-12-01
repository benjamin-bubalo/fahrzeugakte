"""Zusammenführung zur Fahrzeugakte (Digital Twin im Kleinen).

- Dokumente werden über die Fahrgestellnummer einem Fahrzeug zugeordnet. Typische
  Verwechslungen (O/0, I/1) werden aufgelöst, kleine Abweichungen (Zahlendreher) werden
  zugeordnet, aber als Prüfpunkt markiert.
- Doppelt eingereichte Belege werden erkannt und nur einmal gezählt.
- Die Kilometer-Historie wird chronologisch geprüft: ein sinkender Stand ist ein Konflikt.
- Stammdaten (Marke, Modell, Baujahr) werden mit Quellenangabe übernommen, Widersprüche
  werden gemeldet statt still entschieden.
"""
from __future__ import annotations

from collections import Counter
from typing import Optional

from . import normalisieren as N
from .schema import EVIDENZ, Ergebnis

MAX_ABWEICHUNG = 2  # Levenshtein-Distanz, bis zu der eine Nummer als Tippfehler gilt
RANG = {"A": 0, "B": 1, "C": 2, "D": 3}


def _schluessel(e: Ergebnis) -> Optional[str]:
    """Nur Nummern mit mindestens einer Ziffer taugen zur Zuordnung."""
    k = N.fgnr_vergleich(e.wert("fahrgestellnummer"))
    return k if k and any(c.isdigit() for c in k) else None


def zuordnen(ergebnisse: list[Ergebnis]) -> tuple[dict[str, list[Ergebnis]], list[dict]]:
    gruppen: dict[str, list[Ergebnis]] = {}
    pruefpunkte: list[dict] = []
    ohne = []
    # zuerst die Dokumente mit dem stärksten Evidenzgrad, damit diese die Nummer „setzen“
    for e in sorted(ergebnisse, key=lambda e: RANG[e.felder["fahrgestellnummer"].evidenzgrad]):
        k = _schluessel(e)
        if not k:
            ohne.append(e)
            continue
        if k in gruppen:
            gruppen[k].append(e)
            roh = e.wert("fahrgestellnummer")
            if roh != k and roh != gruppen[k][0].wert("fahrgestellnummer"):
                pruefpunkte.append({"typ": "fgnr_schreibweise", "dokument": e.dokument, "fahrzeug": k,
                                    "text": f"Fahrgestellnummer '{roh}' nur nach Korrektur O/0 bzw. I/1 identisch"})
            continue
        naechste = min(gruppen, key=lambda g: N.levenshtein(g, k), default=None)
        if naechste and len(naechste) == len(k) and N.levenshtein(naechste, k) <= MAX_ABWEICHUNG \
                and _gleiche_marke(gruppen[naechste], e):
            gruppen[naechste].append(e)
            pruefpunkte.append({"typ": "fgnr_abweichung", "dokument": e.dokument, "fahrzeug": naechste,
                                "text": f"Fahrgestellnummer '{e.wert('fahrgestellnummer')}' weicht um "
                                        f"{N.levenshtein(naechste, k)} Zeichen von '{naechste}' ab "
                                        "(Tippfehler oder anderes Fahrzeug?)"})
        else:
            gruppen[k] = [e]
    for e in ohne:
        pruefpunkte.append({"typ": "ohne_fgnr", "dokument": e.dokument, "fahrzeug": None,
                            "text": "Keine Fahrgestellnummer erkannt – Zuordnung manuell nötig"})
    return gruppen, pruefpunkte


def _gleiche_marke(gruppe: list[Ergebnis], e: Ergebnis) -> bool:
    marken = {N.text_norm(x.wert("marke") or "") for x in gruppe} - {""}
    m = N.text_norm(e.wert("marke") or "")
    return not m or not marken or any(m in x or x in m for x in marken)


def duplikate(docs: list[Ergebnis]) -> list[list[str]]:
    """Gleicher Dokumenttyp und gleiches Datum, dazu gleicher Betrag oder gleicher
    Kilometerstand (jeweils nur verglichen, wenn auf beiden Belegen vorhanden).
    Der Aussteller fliesst bewusst nicht ein: er wird auf Kopien oft anders geschrieben."""
    paare = []
    for i, a in enumerate(docs):
        for b in docs[i + 1:]:
            if a.wert("datum") is None or a.wert("datum") != b.wert("datum"):
                continue
            if a.wert("dokumenttyp") != b.wert("dokumenttyp"):
                continue
            gleich = [a.wert(f) == b.wert(f) for f in ("betrag", "kilometerstand")
                      if a.wert(f) is not None and b.wert(f) is not None]
            if gleich and all(gleich):
                paare.append(sorted([a.dokument, b.dokument]))
    return paare


def _tsd(n: int) -> str:
    return f"{n:,}".replace(",", "'")


def km_historie(docs: list[Ergebnis], doppelt: set[str]) -> tuple[list[dict], list[dict]]:
    punkte = []
    for e in docs:
        km = N.in_km(e.wert("kilometerstand"), e.wert("einheit"))
        if km is None or e.wert("datum") is None or e.dokument in doppelt:
            continue
        punkte.append({"datum": e.wert("datum"), "km": km, "dokument": e.dokument,
                       "evidenzgrad": e.felder["kilometerstand"].evidenzgrad,
                       "original": f"{e.wert('kilometerstand')} {e.wert('einheit') or ''}".strip()})
    punkte.sort(key=lambda p: p["datum"])
    konflikte = []
    hoechster = None
    for p in punkte:
        if hoechster and p["km"] < hoechster["km"]:
            konflikte.append({"typ": "km_rueckgang", "dokumente": [hoechster["dokument"], p["dokument"]],
                              "text": f"Kilometerstand sinkt von {_tsd(hoechster['km'])} km ({hoechster['datum']}) "
                                      f"auf {_tsd(p['km'])} km ({p['datum']}): Tachotausch, Ablesefehler oder "
                                      "Manipulation? Beleg prüfen."})
        if not hoechster or p["km"] >= hoechster["km"]:
            hoechster = p
    return punkte, konflikte


def stammdaten(docs: list[Ergebnis]) -> tuple[dict, list[dict]]:
    """Wert mit dem besten Evidenzgrad gewinnt, Abweichungen werden gemeldet."""
    daten, konflikte = {}, []
    for feld in ("marke", "modell", "baujahr"):
        kandidaten = [(RANG[e.felder[feld].evidenzgrad], e.wert(feld), e.dokument)
                      for e in docs if e.wert(feld) is not None]
        if not kandidaten:
            daten[feld] = None
            continue
        kandidaten.sort(key=lambda k: k[0])
        bester = kandidaten[0]
        daten[feld] = {"wert": bester[1], "quelle": bester[2], "evidenz": EVIDENZ["ABCD"[bester[0]]],
                       "belegt_durch": len(kandidaten)}
        if feld == "baujahr":
            werte = Counter(k[1] for k in kandidaten)
            if len(werte) > 1:
                konflikte.append({"typ": "stammdaten", "feld": feld,
                                  "text": f"Unterschiedliche Baujahre: {dict(werte)}"})
    return daten, konflikte


def akten_bilden(ergebnisse: list[Ergebnis]) -> dict:
    gruppen, pruefpunkte = zuordnen(ergebnisse)
    akten = []
    for fgnr, docs in gruppen.items():
        doppelt_paare = duplikate(docs)
        doppelt = {b for _, b in doppelt_paare}  # jeweils das spätere Dokument
        historie, km_konflikte = km_historie(docs, doppelt)
        daten, sd_konflikte = stammdaten(docs)
        akten.append({
            "fahrgestellnummer": fgnr,
            "stammdaten": daten,
            "dokumente": sorted(e.dokument for e in docs),
            "duplikate": doppelt_paare,
            "km_historie": historie,
            "konflikte": km_konflikte + sd_konflikte,
            "pruefpunkte": [p for p in pruefpunkte if p["fahrzeug"] == fgnr],
        })
    akten.sort(key=lambda a: a["dokumente"][0])
    return {"akten": akten, "nicht_zugeordnet": [p for p in pruefpunkte if p["fahrzeug"] is None]}
