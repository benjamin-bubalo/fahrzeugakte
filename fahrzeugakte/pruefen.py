"""Vom Modellvorschlag zum geprüften Feld.

Grundsatz: Dem Modell wird nichts geglaubt, was sich nicht im Dokument wiederfindet.
Für jedes Feld wird geprüft, ob das Zitat tatsächlich an der angegebenen Stelle steht,
der Wert wird normalisiert und auf Plausibilität geprüft. Daraus entstehen eine
kombinierte Konfidenz, ein Evidenzgrad und die Entscheidung „automatisch übernehmen“
oder „in die Prüfschleife“.
"""
from __future__ import annotations

import re
from datetime import date
from difflib import SequenceMatcher
from typing import Any, Optional

from . import normalisieren as N
from .schema import FELDER, Dokument, Ergebnis, Evidenz, Feld

SCHWELLE = 0.75  # unterhalb dieser kombinierten Konfidenz geht ein Feld in die Prüfschleife
STANDARD_KONFIDENZ = 0.8  # wenn das Backend keine eigene Konfidenz liefert (Regex)
FAKTOR_BELEG = {"exakt": 1.0, "unscharf": 0.8, "nein": 0.3}
DRITTANGABE = re.compile(r"laut verkäufer|lt\. verkäufer|ca\.|circa|nicht überprüft|ungeprüft|approx", re.I)

# Was auf einem Beleg dieses Typs stehen muss. Fehlt ein Pflichtfeld, ist das kein
# legitimes "nicht vorhanden", sondern ein Fall für die Prüfschleife.
# (Eingeführt nach dem ersten Lauf auf dem Testsatz, siehe README „Was schiefging“.)
PFLICHT = {
    "rechnung": {"datum", "betrag", "waehrung", "aussteller"},
    "serviceheft": {"datum", "kilometerstand", "aussteller"},
    "kaufvertrag": {"datum", "betrag", "waehrung", "aussteller", "fahrgestellnummer"},
    "zertifikat": {"datum", "aussteller", "fahrgestellnummer", "marke", "modell"},
    None: set(FELDER) - {"baujahr", "betrag", "waehrung", "kilometerstand", "einheit"},
}
IMMER_PFLICHT = {"dokumenttyp", "marke"}

NORMALISIERER = {
    "marke": N.marke,
    "dokumenttyp": N.dokumenttyp,
    "fahrgestellnummer": N.fgnr,
    "baujahr": N.jahr,
    "datum": N.datum,
    "kilometerstand": N.ganzzahl,
    "einheit": N.einheit,
    "betrag": N.zahl,
    "waehrung": N.waehrung,
}


def beleg_finden(dok: Dokument, zitat: str, zeile: Optional[int]) -> Evidenz:
    """Sucht das Zitat zuerst in der angegebenen Zeile, dann im ganzen Dokument,
    zuletzt unscharf (für OCR-Fehler und leicht abweichende Wiedergabe)."""
    ev = Evidenz(zitat=zitat or "")
    q = N.text_norm(zitat)
    if not q:
        return ev
    kandidaten = sorted(dok.zeilen, key=lambda z: z.nr != zeile)  # angegebene Zeile zuerst
    for z in kandidaten:
        if q in N.text_norm(z.text):
            return Evidenz(z.seite, z.nr, zitat, z.bbox, "exakt")
    bester, quote = None, 0.0
    for z in dok.zeilen:
        t = N.text_norm(z.text)
        # bestes Teilstück der Zeile in Zitatlänge vergleichen
        for start in range(0, max(1, len(t) - len(q) + 1), max(1, len(q) // 4)):
            r = SequenceMatcher(None, q, t[start : start + len(q)]).ratio()
            if r > quote:
                bester, quote = z, r
    if bester and quote >= 0.85:
        return Evidenz(bester.seite, bester.nr, zitat, bester.bbox, "unscharf")
    return ev


def wert_im_beleg(name: str, wert: Any, ev: Evidenz, dok: Dokument) -> bool:
    """Steht der normalisierte Wert auch in der belegten Zeile? Verhindert, dass ein
    korrektes Zitat einen falschen Wert „deckt“."""
    if ev.zeile is None or wert is None:
        return False
    zeile = N.text_norm(dok.zeilen[ev.zeile - 1].text)
    if name == "fahrgestellnummer":
        return N.fgnr_vergleich(wert) in N.fgnr_vergleich(N.fgnr(zeile) or "")
    if name in ("kilometerstand", "betrag", "baujahr"):
        zahlen = [N.zahl(m) for m in re.findall(r"\d[\d'.,]*\d|\d", zeile)]
        return any(z is not None and abs(z - float(wert)) < 0.01 for z in zahlen)
    if name == "datum":
        return N.datum(zeile) == wert
    return True  # Text- und Kategoriefelder: Zitatprüfung genügt


def plausibel(name: str, wert: Any, felder: dict[str, Feld]) -> list[str]:
    p = []
    heute = date.today()
    if name == "fahrgestellnummer":
        bj = felder.get("baujahr").wert if felder.get("baujahr") else None
        p += N.fgnr_probleme(wert, bj)
    elif name == "datum" and wert and wert > heute.isoformat():
        p.append("Datum liegt in der Zukunft")
    elif name == "kilometerstand" and wert is not None and not (0 <= wert <= 2_000_000):
        p.append("Kilometerstand unplausibel")
    elif name == "betrag" and wert is not None and wert <= 0:
        p.append("Betrag nicht positiv")
    elif name == "dokumenttyp" and wert is None:
        p.append("Dokumenttyp nicht erkannt")
    return p


def evidenzgrad(dokumenttyp: Optional[str], feld: Feld, dok: Dokument) -> str:
    if feld.evidenz.beleg == "nein" or feld.wert is None:
        return "D"
    zeile = dok.zeilen[feld.evidenz.zeile - 1].text if feld.evidenz.zeile else ""
    if DRITTANGABE.search(zeile):
        return "C"
    if dokumenttyp == "zertifikat":
        return "A"
    if dokumenttyp in ("rechnung", "serviceheft"):
        return "B"
    return "C"  # Kaufvertrag: Angaben der Vertragsparteien


def pruefen(dok: Dokument, antwort: dict, backend: str) -> Ergebnis:
    roh = antwort.get("felder", {})
    felder: dict[str, Feld] = {}
    for name in FELDER:
        r = roh.get(name) or {}
        if not isinstance(r, dict):
            r = {"wert": r}
        wert_roh = r.get("wert")
        norm = NORMALISIERER.get(name, lambda v: (str(v).strip() or None) if v is not None else None)
        f = Feld(name=name, roh=wert_roh, wert=norm(wert_roh))
        km = r.get("konfidenz")
        f.konfidenz_modell = float(km) if isinstance(km, (int, float)) else None
        if wert_roh not in (None, "") and f.wert is None:
            f.probleme.append(f"Wert '{wert_roh}' nicht interpretierbar")
        f.evidenz = beleg_finden(dok, r.get("zitat", ""), r.get("zeile"))
        felder[name] = f

    pflicht = PFLICHT.get(felder["dokumenttyp"].wert, PFLICHT[None]) | IMMER_PFLICHT
    if felder["kilometerstand"].wert is not None:
        pflicht = pflicht | {"einheit"}
    for name, f in felder.items():
        if f.wert is None:
            # Kein Wert ist nur bei optionalen Feldern ein legitimes Ergebnis
            f.konfidenz = f.konfidenz_modell if f.konfidenz_modell is not None else STANDARD_KONFIDENZ
            if name in pflicht:
                f.probleme.append("Pflichtfeld für diesen Dokumenttyp fehlt")
            f.probleme += plausibel(name, None, felder)
        else:
            if f.evidenz.beleg == "nein":
                f.probleme.append("Zitat nicht im Dokument gefunden")
            elif not wert_im_beleg(name, f.wert, f.evidenz, dok):
                f.probleme.append("Wert steht nicht in der belegten Zeile")
            f.probleme += plausibel(name, f.wert, felder)
            basis = f.konfidenz_modell if f.konfidenz_modell is not None else STANDARD_KONFIDENZ
            f.konfidenz = basis * FAKTOR_BELEG[f.evidenz.beleg] * (0.5 if f.probleme else 1.0)
        if dok.ocr:
            f.konfidenz *= 0.9  # OCR kann Zeichen verfälschen, auch wenn das Zitat passt
        f.konfidenz = round(min(f.konfidenz, 1.0), 3)
        f.evidenzgrad = evidenzgrad(felder["dokumenttyp"].wert, f, dok)
        f.pruefen = bool(f.probleme) or f.konfidenz < SCHWELLE

    hinweise = [dok.ocr_hinweis] if dok.ocr_hinweis else []
    if antwort.get("wiederholt"):
        hinweise.append("Modellantwort war unvollständig, einmal neu angefragt")
    if antwort.get("unvollstaendig"):
        hinweise.append("Modellantwort unvollständig – alle Felder zur Prüfung")
        for f in felder.values():
            f.pruefen = True
    if dok.ocr and not dok.zeilen:
        hinweise.append("Kein Text erkannt")
        for f in felder.values():
            f.pruefen = True
    return Ergebnis(dokument=dok.id, felder=felder, backend=backend, hinweise=hinweise)
