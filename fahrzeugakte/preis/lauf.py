"""Teil 2 von Anfang bis Ende: bereinigen, backtesten, versionieren, bewerten, überwachen."""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

from .backtest import alles
from .bereinigen import bereinigen, bereinigung_messen, lesen
from .betrieb import modellkarte, monitoring, version_id
from .bewerten import bewerten
from .modell import trainieren, vorverkaeufe

AUFTRAEGE = {
    # Zustandsnote und matching numbers kommen aus Besichtigung bzw. Gutachten, nicht aus Belegen.
    "9112100456": {"zustand": 2, "matching_numbers": None, "stichtag": "2026-11-15",
                   "quelle": "Besichtigung 10.11.2026 (fiktiv)"},
    "11304412004567": {"zustand": 2, "matching_numbers": True, "stichtag": "2026-11-15",
                       "quelle": "Besichtigung 10.11.2026; matching numbers laut Zertifikat B1_zertifikat_2015"},
    "1E10123": {"zustand": 1, "matching_numbers": True, "stichtag": "2026-11-15",
                "quelle": "Besichtigung 10.11.2026 (fiktiv), Concours-Zustand nach Restaurierung"},
    "WBSAK0309J2195472": {"zustand": 2, "matching_numbers": None, "stichtag": "2026-11-15",
                          "quelle": "Besichtigung 10.11.2026 (fiktiv)"},
}


def auftraege_schreiben(ordner: Path) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    pfad = ordner / "bewertungsauftraege.json"
    pfad.write_text(json.dumps({"hinweis": "Fiktive Bewertungsaufträge, Schlüssel = Fahrgestellnummer der Akte",
                                "auftraege": AUFTRAEGE}, ensure_ascii=False, indent=2), encoding="utf-8")
    return pfad


def _p(x, nachkomma=0):
    return "–" if x is None else f"{x * 100:.{nachkomma}f} %"


def _chf(x):
    return "–" if x is None else f"CHF {x:,.0f}".replace(",", "'")


def lauf(wurzel: Path, akte_ordner: Path) -> Path:
    markt = wurzel / "daten" / "markt"
    roh = lesen(markt / "marktdaten_roh.csv")
    verkaeufe, stat = bereinigen(roh)
    messung = bereinigung_messen(verkaeufe, stat, markt / "referenz_markt.json")
    bereinigung = {k: v for k, v in stat.items() if not k.startswith("_")} | {"messung": messung}

    backtest, prognosen = alles(verkaeufe)
    stichtag = max(v.datum for v in verkaeufe)
    vv = vorverkaeufe(verkaeufe)
    modell = trainieren(verkaeufe, vv)
    version = version_id(verkaeufe, stichtag)
    karte = modellkarte(modell, verkaeufe, version, backtest, bereinigung)

    residuen = [math.log(p.ist / p.modell) for p in prognosen if (stichtag - p.datum).days <= 365]
    akten = json.loads((akte_ordner / "akten.json").read_text(encoding="utf-8"))
    felder = json.loads((akte_ordner / "felder.json").read_text(encoding="utf-8"))
    auftraege = json.loads((wurzel / "daten" / "preis" / "bewertungsauftraege.json").read_text(encoding="utf-8"))["auftraege"]
    bewertungen = bewerten(akten, felder, auftraege, modell, verkaeufe, residuen, version)
    mon = monitoring(verkaeufe, prognosen, roh)

    ziel = wurzel / "ergebnisse" / "preis"
    (ziel / "modelle" / version).mkdir(parents=True, exist_ok=True)
    (ziel / "modelle" / version / "modellkarte.json").write_text(json.dumps(karte, ensure_ascii=False, indent=2), encoding="utf-8")
    (ziel / "backtest.json").write_text(json.dumps(backtest, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (ziel / "bewertungen.json").write_text(json.dumps(bewertungen, ensure_ascii=False, indent=2), encoding="utf-8")
    (ziel / "monitoring.json").write_text(json.dumps(mon, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    bericht = ziel / "bericht.md"
    bericht.write_text(_bericht(bereinigung, backtest, karte, bewertungen, mon, akte_ordner, wurzel), encoding="utf-8")

    h = backtest["hauptmodell"]
    print(f"Bereinigung: {stat['roh']} Roh-Einträge → {stat['verkaeufe']} Verkäufe von {stat['fahrzeuge']} Fahrzeugen")
    print(f"Backtest: Median-Abweichung {h['median_abweichung']:.1%} (Basislinie {h['basislinie_median_abweichung']:.1%}), "
          f"Intervall-Abdeckung {h['intervall_abdeckung']:.0%} (Ziel 80 %)")
    for b in bewertungen:
        print(f"  {b['fahrgestellnummer']:<20} {_chf(b['bewertung_chf'])}  ({len(b['vorbehalte'])} Vorbehalt(e))")
    print(f"Monitoring: {'; '.join(mon['meldungen'])}")
    print(f"Modellversion {version} | Bericht: {bericht}")
    return bericht


def _bericht(ber, bt, karte, bewertungen, mon, akte_ordner, wurzel) -> str:
    m = ber["messung"]
    h = bt["hauptmodell"]
    z = ["# HICON-PRICE im Kleinen: Bewertung mit Evidenz", "",
         "Fiktive Marktdaten. Die Zahlen zeigen die Methode, nicht die Genauigkeit am echten Markt.", "",
         f"Modellversion `{karte['version']}` · Fahrzeugakten aus `{akte_ordner.relative_to(wurzel)}`", "",
         "## 1. Datenbereinigung", "",
         "| Schritt | Anzahl |", "|---|---|",
         f"| Roh-Einträge | {ber['roh']} |",
         f"| unverkaufte Lose (entfernt) | {ber['nicht_verkauft']} |",
         f"| Händler-Angebote (kein Transaktionspreis, getrennt) | {ber['angebote']} |",
         f"| doppelt erfasste Lose (entfernt) | {ber['duplikate']} |",
         f"| **Verkäufe für das Modell** | **{ber['verkaeufe']}** |",
         f"| verschiedene Fahrzeuge / davon Wiederverkäufe | {ber['fahrzeuge']} / {ber['wiederverkaeufe']} |", "",
         f"Gegen die verborgene Wahrheit gemessen: Duplikate {m['duplikate_erkannt']}/{m['duplikate_echt']} erkannt "
         f"(Fehlalarme: {m['duplikate_fehlalarm']}); Wiederverkaufs-Paare {m['wiederverkauf_paare_richtig']} richtig, "
         f"{m['wiederverkauf_paare_falsch']} falsch zusammengelegt, {m['wiederverkauf_paare_verpasst']} verpasst.", "",
         "## 2. Backtest", "",
         "Monat für Monat ab 2023: trainiert nur mit Verkäufen *vor* dem jeweiligen Monat, dann jeder Verkauf des "
         "Monats bewertet. Abweichung = |Bewertung / tatsächlicher Preis − 1|.", "",
         "| Variante | Median-Abweichung | mittlere Abw. | innerhalb ±10 % | Verzerrung |", "|---|---|---|---|---|"]
    zeilen = [("Basislinie: Median desselben Modells, letzte 12 Monate", None),
              ("**Hauptmodell** (zeitlich sauber, mit Vorverkauf)", bt["hauptmodell"]),
              ("ohne Vorverkaufs-Merkmal", bt["ohne_vorverkauf"]),
              ("⚠ Leck: Vorverkauf aus der Zukunft", bt["leck_vorverkauf_aus_zukunft"]),
              ("⚠ Leck: zufällige statt zeitliche Aufteilung", bt["leck_zufallssplit"])]
    for name, k in zeilen:
        if k is None:
            z.append(f"| {name} | {_p(h['basislinie_median_abweichung'], 1)} | – | – | – |")
        else:
            z.append(f"| {name} | {_p(k['median_abweichung'], 1)} | {_p(k['mittlere_abweichung'], 1)} | "
                     f"{_p(k['anteil_innerhalb_10'])} | {k['verzerrung'] * 100:+.1f} % |")
    z += ["", f"Bewertete Verkäufe: {h['anzahl']}. Die beiden Leck-Varianten sehen besser aus als das Hauptmodell – "
          "genau deshalb sind sie gefährlich: Diese Genauigkeit gibt es im Betrieb nicht.", "",
          "### Kalibrierung der Unsicherheit", "",
          "Ziel: Der tatsächliche Preis liegt in 80 % der Fälle im intern ausgewiesenen Bereich. Der Bereich wird "
          "nur aus Fehlern der vorangegangenen 12 Monate bestimmt.", "",
          "| Jahr | Verkäufe | Median-Abw. | Verzerrung | Abdeckung (Ziel 80 %) |", "|---|---|---|---|---|"]
    for j, k in bt["je_jahr"].items():
        z.append(f"| {j} | {k['anzahl']} | {_p(k['median_abweichung'], 1)} | {k['verzerrung'] * 100:+.1f} % | {_p(k['intervall_abdeckung'])} |")
    z.append(f"| **gesamt** | {h['anzahl']} | {_p(h['median_abweichung'], 1)} | {h['verzerrung'] * 100:+.1f} % | "
             f"{_p(h['intervall_abdeckung'])} (mittlere Breite ±{h['intervall_mittlere_breite'] * 50:.0f} %) |")
    z += ["", "### Je Modell", "", "| Modell | Verkäufe | Median-Abw. | Basislinie |", "|---|---|---|---|"]
    for s, k in bt["je_segment"].items():
        z.append(f"| {s} | {k['anzahl']} | {_p(k['median_abweichung'], 1)} | {_p(k['basislinie_median_abweichung'], 1)} |")
    koef = karte["koeffizienten"]
    z += ["", "## 3. Was das Modell gelernt hat", "",
          "| Merkmal | Effekt auf den Preis |", "|---|---|",
          f"| Zustandsnote 1 statt 2 | {(math.exp(koef['zustand_1']) - 1) * 100:+.0f} % |",
          f"| Zustandsnote 3 statt 2 | {(math.exp(koef['zustand_3']) - 1) * 100:+.0f} % |",
          f"| Zustandsnote 4 statt 2 | {(math.exp(koef['zustand_4']) - 1) * 100:+.0f} % |",
          f"| matching numbers | {(math.exp(koef['matching']) - 1) * 100:+.0f} % |",
          f"| Dokumentation 1.0 statt 0.0 | {(math.exp(koef['dokumentation']) - 1) * 100:+.0f} % |",
          f"| doppelte Laufleistung | {(math.exp(koef['laufleistung_log2']) - 1) * 100:+.0f} % |",
          f"| Vorverkauf 10 % über Segment | {(math.exp(koef['vorverkauf_rel'] * math.log(1.1)) - 1) * 100:+.1f} % |",
          "", f"Vollständige Modellkarte: `ergebnisse/preis/modelle/{karte['version']}/modellkarte.json`", "",
          "## 4. Bewertungen der Fahrzeuge aus den Akten", ""]
    for b in bewertungen:
        z += [f"### {b.get('fahrzeug', b['fahrgestellnummer'])}", "",
              f"Fahrgestellnummer `{b['fahrgestellnummer']}` · Stichtag {b.get('stichtag', '–')}", ""]
        if b["bewertung_chf"] is None:
            z += ["Keine Bewertung: " + "; ".join(b["vorbehalte"]), ""]
            continue
        u = b["interne_unsicherheit"]
        z += [f"**HICON-PRICE: {_chf(b['bewertung_chf'])}**", "",
              f"Marktniveau Referenzfahrzeug (Zustand 2, typische Laufleistung): {_chf(b['marktniveau_referenzfahrzeug_chf'])}  ",
              f"Interne Unsicherheit (80 %): {_chf(u['von_chf'])} – {_chf(u['bis_chf'])}" if u else "", "",
              "| Faktor | Effekt |", "|---|---|"]
        z += [f"| {t['faktor']} | {t['effekt_prozent']:+.1f} % |" for t in b["beitraege"]]
        if b["vorverkauf"]:
            v = b["vorverkauf"]
            z += ["", f"Früherer Verkauf: {v['datum']}, {_chf(v['preis_chf'])} ({v['quelle']}), "
                  f"{v['relativ_zum_segment_prozent']:+.1f} % gegenüber dem damaligen Segment-Median."]
        z += ["", f"Dokumentation: {b['dokumentation']}  ", f"Zustand/matching: {b['eingaben']['zustand_quelle']}", "",
              "Vergleichsverkäufe (Preis auf den Stichtag fortgeschrieben):", "",
              "| Datum | Quelle | Preis | auf Stichtag | Zustand | km | matching |", "|---|---|---|---|---|---|---|"]
        z += [f"| {c['datum']} | {c['quelle']} | {_chf(c['preis_chf'])} | {_chf(c['auf_stichtag_chf'])} | {c['zustand']} | "
              f"{c['km']:,} | {'ja' if c['matching'] else 'nein'} |".replace(",", "'") for c in b["vergleichsverkaeufe"]]
        if b["vorbehalte"]:
            z += ["", "Vorbehalte:", ""] + [f"- {t}" for t in b["vorbehalte"]]
        z.append("")
    f = mon["fehler"]
    verz = "–" if f["verzerrung_aktuell"] is None else f"{f['verzerrung_aktuell'] * 100:+.1f} %"
    z += ["## 5. Monitoring", "", f"Referenz: {mon['referenz']}  ", f"Aktuell: {mon['aktuell']}", "",
          "| Signal | Wert |", "|---|---|",
          f"| PSI Zustand | {mon['psi']['zustand']} |", f"| PSI Modellmix | {mon['psi']['segmentmix']} |",
          f"| PSI Laufleistung | {mon['psi']['laufleistung']} |",
          f"| Zustandsanteile Referenz → aktuell | {mon['zustand_anteile']['referenz']} → {mon['zustand_anteile']['aktuell']} |",
          f"| Quote unverkaufter Lose | {_p(mon['quote_unverkauft']['referenz'])} → {_p(mon['quote_unverkauft']['aktuell'])} |",
          f"| Median-Abweichung Referenz → aktuell | {_p(f['median_abweichung_referenz'], 1)} → {_p(f['median_abweichung_aktuell'], 1)} |",
          f"| Verzerrung aktuell | {verz} |",
          "", "Meldungen:", ""] + [f"- {t}" for t in mon["meldungen"]]
    return "\n".join(z) + "\n"
