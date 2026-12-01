"""Kommandozeile.

  python -m fahrzeugakte muster                               Testdokumente + Referenzwerte erzeugen
  python -m fahrzeugakte lauf --backend regel                 Pipeline laufen lassen und auswerten
  python -m fahrzeugakte lauf --backend ollama --satz test    auf dem zurückgehaltenen Testsatz
  python -m fahrzeugakte lauf --backend wiedergabe:ollama     gespeicherte Antworten erneut auswerten
  python -m fahrzeugakte preis                                Teil 2: Marktdaten, Backtest, Bewertung, Monitoring
  python -m fahrzeugakte demo                                 Demo-Seite docs/index.html (ohne Installation ansehbar)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from .akte import akten_bilden
from .auswerten import auswerten, bericht_md
from .einlesen import ordner_einlesen
from .extrahieren import backend_waehlen
from .muster import erzeugen
from .pruefen import pruefen

WURZEL = Path(__file__).resolve().parent.parent


def lauf(backend_name: str, daten: Path, cache: Path, ausgabe: Path) -> dict:
    backend = backend_waehlen(backend_name, cache)
    dokumente = ordner_einlesen(daten / "dokumente", ocr_cache=cache.parent / "ocr")
    ergebnisse, modell = [], "?"
    t0 = time.time()
    for dok in dokumente:
        try:
            antwort = backend.extrahieren(dok)
        except Exception as fehler:  # ein kaputtes Dokument darf den Lauf nicht abbrechen
            print(f"  {dok.id}: FEHLER {fehler}", file=sys.stderr)
            antwort = {"modell": "?", "felder": {}}
        modell = antwort.get("modell", modell)
        e = pruefen(dok, antwort, backend.name)
        ergebnisse.append(e)
        offen = sum(f.pruefen for f in e.felder.values())
        print(f"  {dok.id:<28} {'OCR ' if dok.ocr else '    '}{offen:>2} Felder zur Prüfung")
    dauer = time.time() - t0

    akten = akten_bilden(ergebnisse)
    ziel = ausgabe / daten.name / backend.name.replace(":", "_")
    ziel.mkdir(parents=True, exist_ok=True)
    (ziel / "felder.json").write_text(json.dumps([e.als_dict() for e in ergebnisse], ensure_ascii=False, indent=2), encoding="utf-8")
    (ziel / "akten.json").write_text(json.dumps(akten, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(ziel / "pruefliste.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["dokument", "feld", "wert", "konfidenz", "seite", "zeile", "zitat", "grund"])
        for e in ergebnisse:
            for f in e.felder.values():
                if f.pruefen:
                    w.writerow([e.dokument, f.name, f.wert, f.konfidenz, f.evidenz.seite, f.evidenz.zeile,
                                f.evidenz.zitat, "; ".join(f.probleme) or "Konfidenz unter Schwelle"])
        for a in akten["akten"]:
            for p in a["pruefpunkte"] + a["konflikte"]:
                w.writerow([", ".join(p.get("dokumente", [p.get("dokument", "")])), p["typ"], "", "", "", "", "", p["text"]])
        for p in akten["nicht_zugeordnet"]:
            w.writerow([p["dokument"], p["typ"], "", "", "", "", "", p["text"]])

    referenz = daten / "referenz.json"
    if referenz.exists():
        m = auswerten(ergebnisse, akten, json.loads(referenz.read_text(encoding="utf-8")))
        m["laufzeit_s"] = round(dauer, 1)
        (ziel / "kennzahlen.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        (ziel / "bericht.md").write_text(bericht_md(m, backend.name, modell), encoding="utf-8")
        print(f"\nTrefferquote {m['trefferquote']:.0%} | stille Fehler {m['stille_fehler']} von "
              f"{m['auto_uebernommen']} automatisch übernommenen Feldern | Prüfschleife {m['pruefschleife']} | "
              f"Duplikate {m['duplikate']['treffer']}/{len(m['duplikate']['erwartet'])} | "
              f"km-Konflikte {m['km_konflikte']['treffer']}/{len(m['km_konflikte']['erwartet'])}")
        print(f"Bericht: {ziel / 'bericht.md'}")
        return m
    return {}


def vergleich(ausgabe: Path) -> Path:
    """Stellt die Kennzahlen aller bisherigen Läufe nebeneinander (ERGEBNISSE.md)."""
    zeilen = ["# Ergebnisse aller Läufe", "",
              "Automatisch erzeugt mit `python -m fahrzeugakte vergleich` aus `ergebnisse/*/*/kennzahlen.json`.", "",
              "| Satz | Backend | Trefferquote | Auto übernommen | stille Fehler | Prüfschleife | Zuordnung | Duplikate | km-Konflikte |",
              "|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(ausgabe.glob("*/*/kennzahlen.json")):
        m = json.loads(k.read_text(encoding="utf-8"))
        satz, backend = k.parent.parent.name, k.parent.name
        fq = f"{m['stille_fehler']} ({m['fehlerquote_auto']:.0%})" if m["fehlerquote_auto"] is not None else "–"
        zeilen.append(f"| {satz} | {backend} | {m['trefferquote']:.0%} | {m['auto_uebernommen']} | {fq} | "
                      f"{m['pruefschleife']} | {m['zuordnung']} | {m['duplikate']['treffer']}/{len(m['duplikate']['erwartet'])} | "
                      f"{m['km_konflikte']['treffer']}/{len(m['km_konflikte']['erwartet'])} |")
    ziel = ausgabe.parent / "ERGEBNISSE.md"
    ziel.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return ziel


def main(argv=None) -> None:
    for strom in (sys.stdout, sys.stderr):  # Windows-Konsole: Sonderzeichen nie zum Absturz führen lassen
        try:
            strom.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="fahrzeugakte", description="Dokumente zu geprüften Fahrzeugdaten")
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("muster", help="fiktive Testdokumente erzeugen")
    lp = sub.add_parser("lauf", help="Pipeline laufen lassen")
    lp.add_argument("--backend", default="regel")
    lp.add_argument("--satz", choices=["entwicklung", "test"], default="entwicklung")
    lp.add_argument("--cache", type=Path, default=WURZEL / "cache")
    lp.add_argument("--ausgabe", type=Path, default=WURZEL / "ergebnisse")
    sub.add_parser("vergleich", help="Kennzahlen aller Läufe in ERGEBNISSE.md zusammenfassen")
    pp = sub.add_parser("preis", help="Teil 2: Bewertung mit Evidenz (HICON-PRICE im Kleinen)")
    pp.add_argument("--akte", default="regel", help="Backend, dessen Fahrzeugakten bewertet werden (Entwicklungssatz)")
    dp = sub.add_parser("demo", help="eigenständige Demo-Seite docs/index.html erzeugen")
    dp.add_argument("--backend", default=None, help="Backend für Teil 1 (Standard: ollama falls vorhanden, sonst regel)")
    a = p.parse_args(argv)
    if a.befehl == "muster":
        from .preis import markt
        from .preis.lauf import auftraege_schreiben
        for satz in ("entwicklung", "test"):
            print(f"Referenzwerte: {erzeugen(WURZEL / 'daten' / satz, satz)}")
        print(f"Marktdaten: {markt.erzeugen(WURZEL / 'daten' / 'markt')}")
        print(f"Bewertungsaufträge: {auftraege_schreiben(WURZEL / 'daten' / 'preis')}")
    elif a.befehl == "preis":
        from .preis.lauf import lauf as preis_lauf
        akte = WURZEL / "ergebnisse" / "entwicklung" / a.akte.replace(":", "_")
        if not (akte / "akten.json").exists():
            raise SystemExit(f"Keine Fahrzeugakten in {akte}. Zuerst: python -m fahrzeugakte lauf --backend {a.akte}")
        preis_lauf(WURZEL, akte)
    elif a.befehl == "demo":
        from .demo import erzeugen as demo_erzeugen
        backend = a.backend or ("ollama" if (WURZEL / "ergebnisse" / "entwicklung" / "ollama").exists() else "regel")
        print(f"Demo-Seite: {demo_erzeugen(WURZEL, backend.replace(':', '_'))}")
    elif a.befehl == "vergleich":
        print(f"Geschrieben: {vergleich(WURZEL / 'ergebnisse')}")
    else:
        lauf(a.backend, WURZEL / "daten" / a.satz, a.cache / a.satz, a.ausgabe)


if __name__ == "__main__":
    main()
