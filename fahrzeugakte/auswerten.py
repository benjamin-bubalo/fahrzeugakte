"""Messen statt behaupten: Vergleich mit den von Hand geprüften Referenzwerten.

Kennzahlen:
- Trefferquote je Feld und gesamt
- Fehlerquote der automatisch übernommenen Felder („stille Fehler“, die wichtigste Zahl)
- Anteil der Felder in der Prüfschleife und wie viele echte Fehler sie abfängt
- Kalibrierung: stimmt die Konfidenz mit der tatsächlichen Trefferquote überein?
- Zusammenführung: Zuordnung, Duplikate, Kilometer-Konflikte
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from . import normalisieren as N
from .schema import FELDER, Ergebnis

TEXTFELDER = {"marke", "modell", "aussteller"}
BINS = [(0.0, 0.5), (0.5, 0.75), (0.75, 0.9), (0.9, 1.01)]


def gleich(name: str, ist: Any, soll: Any) -> bool:
    if soll is None or ist is None:
        return soll is None and ist is None
    if name == "fahrgestellnummer":
        return N.fgnr(ist) == N.fgnr(soll)
    if name in TEXTFELDER:
        a, b = N.text_norm(str(ist)), N.text_norm(str(soll))
        # Alle Wörter der Referenz kommen vor ("M3 (E30)" enthält "M3") oder sehr ähnliche Schreibweise
        woerter = lambda t: set(re.findall(r"[0-9a-zäöüéèàç]+", t))
        return a == b or woerter(b) <= woerter(a) or SequenceMatcher(None, a, b).ratio() >= 0.8
    if isinstance(soll, (int, float)):
        return abs(float(ist) - float(soll)) < 0.01
    return ist == soll


def auswerten(ergebnisse: list[Ergebnis], akten: dict, referenz: dict) -> dict:
    soll_docs = referenz["dokumente"]
    zeilen = []  # (dokument, feld, korrekt, pruefen, konfidenz, ist, soll)
    for e in ergebnisse:
        soll = soll_docs.get(e.dokument)
        if soll is None:
            continue
        for name in FELDER:
            f = e.felder[name]
            zeilen.append((e.dokument, name, gleich(name, f.wert, soll.get(name)), f.pruefen,
                           f.konfidenz, f.wert, soll.get(name)))

    def quote(teil):
        return sum(1 for z in teil if z[2]) / len(teil) if teil else None

    je_feld = {n: quote([z for z in zeilen if z[1] == n]) for n in FELDER}
    auto = [z for z in zeilen if not z[3]]
    pruef = [z for z in zeilen if z[3]]
    falsch = [z for z in zeilen if not z[2]]
    kalibrierung = []
    for lo, hi in BINS:
        teil = [z for z in zeilen if lo <= z[4] < hi]
        kalibrierung.append({"bereich": f"{lo:.2f}–{min(hi, 1):.2f}", "anzahl": len(teil), "trefferquote": quote(teil)})

    # Zusammenführung
    erwartet = referenz["akten"]
    fz = referenz["fahrzeuge"]
    schluessel_zu_fz = {N.fgnr_vergleich(v["fgnr"]): k for k, v in fz.items()}
    zugeordnet = {}
    for a in akten["akten"]:
        for d in a["dokumente"]:
            zugeordnet[d] = schluessel_zu_fz.get(a["fahrgestellnummer"])
    # erwartet None heisst: darf nicht automatisch zugeordnet werden (manuelle Prüfung)
    zuordnung_ok = sum(1 for d, f in erwartet["zuordnung"].items() if zugeordnet.get(d) == f)
    gefundene_dup = {tuple(sorted(p)) for a in akten["akten"] for p in a["duplikate"]}
    gefundene_km = {tuple(sorted(k["dokumente"])) for a in akten["akten"] for k in a["konflikte"] if k["typ"] == "km_rueckgang"}
    erw_dup = {tuple(sorted(p)) for p in erwartet["duplikate"]}
    erw_km = {tuple(sorted(p)) for p in erwartet["km_konflikte"]}

    return {
        "felder_gesamt": len(zeilen),
        "trefferquote": quote(zeilen),
        "je_feld": je_feld,
        "auto_uebernommen": len(auto),
        "stille_fehler": len([z for z in auto if not z[2]]),
        "fehlerquote_auto": (len([z for z in auto if not z[2]]) / len(auto)) if auto else None,
        "pruefschleife": len(pruef),
        "anteil_pruefschleife": len(pruef) / len(zeilen) if zeilen else None,
        "fehler_gesamt": len(falsch),
        "fehler_abgefangen": len([z for z in falsch if z[3]]),
        "kalibrierung": kalibrierung,
        "fehlerliste": [{"dokument": z[0], "feld": z[1], "ist": z[5], "soll": z[6], "pruefen": z[3],
                         "konfidenz": z[4]} for z in falsch],
        "zuordnung": f"{zuordnung_ok}/{len(erwartet['zuordnung'])}",
        "duplikate": {"gefunden": sorted(map(list, gefundene_dup)), "erwartet": sorted(map(list, erw_dup)),
                      "treffer": len(gefundene_dup & erw_dup), "fehlalarme": len(gefundene_dup - erw_dup)},
        "km_konflikte": {"gefunden": sorted(map(list, gefundene_km)), "erwartet": sorted(map(list, erw_km)),
                         "treffer": len(gefundene_km & erw_km), "fehlalarme": len(gefundene_km - erw_km)},
    }


def _p(x):
    return "–" if x is None else f"{x * 100:.0f} %"


def bericht_md(m: dict, backend: str, modell: str) -> str:
    z = [f"# Auswertung: {backend}", "", f"Modell: `{modell}`  ", f"Geprüfte Felder: {m['felder_gesamt']}", "",
         "## Kernzahlen", "",
         "| Kennzahl | Wert |", "|---|---|",
         f"| Trefferquote gesamt | {_p(m['trefferquote'])} |",
         f"| Automatisch übernommen | {m['auto_uebernommen']} Felder |",
         f"| davon falsch (stille Fehler) | {m['stille_fehler']} ({_p(m['fehlerquote_auto'])}) |",
         f"| In der Prüfschleife | {m['pruefschleife']} Felder ({_p(m['anteil_pruefschleife'])}) |",
         f"| Fehler insgesamt / davon von der Prüfschleife abgefangen | {m['fehler_gesamt']} / {m['fehler_abgefangen']} |",
         f"| Zuordnung Dokument → Fahrzeug | {m['zuordnung']} |",
         f"| Duplikate erkannt | {m['duplikate']['treffer']}/{len(m['duplikate']['erwartet'])} (Fehlalarme: {m['duplikate']['fehlalarme']}) |",
         f"| Kilometer-Konflikte erkannt | {m['km_konflikte']['treffer']}/{len(m['km_konflikte']['erwartet'])} (Fehlalarme: {m['km_konflikte']['fehlalarme']}) |",
         "", "## Trefferquote je Feld", "", "| Feld | Trefferquote |", "|---|---|"]
    z += [f"| {k} | {_p(v)} |" for k, v in m["je_feld"].items()]
    z += ["", "## Kalibrierung der Konfidenz", "",
          "Eine gut kalibrierte Konfidenz von 0.9 sollte in rund 90 % der Fälle richtig liegen.", "",
          "| Konfidenz | Anzahl | Trefferquote |", "|---|---|---|"]
    z += [f"| {k['bereich']} | {k['anzahl']} | {_p(k['trefferquote'])} |" for k in m["kalibrierung"]]
    z += ["", "## Alle Fehler", "", "| Dokument | Feld | Ergebnis | Referenz | in Prüfschleife |", "|---|---|---|---|---|"]
    z += [f"| {f['dokument']} | {f['feld']} | {f['ist']} | {f['soll']} | {'ja' if f['pruefen'] else '**nein**'} |"
          for f in m["fehlerliste"]]
    return "\n".join(z) + "\n"
