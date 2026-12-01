"""Dokumente einlesen: PDF mit Textebene direkt, Bilder und PDFs ohne Text per OCR.

Ergebnis ist immer eine Liste von Zeilen mit Seite, Zeilennummer und Koordinaten,
damit jede extrahierte Angabe auf ihre Stelle im Dokument verweisen kann.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from .schema import Dokument, Zeile

BILDFORMATE = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def einlesen(pfad: Path, ocr_cache: Path | None = None) -> Dokument:
    daten = pfad.read_bytes()
    dok = Dokument(id=pfad.stem, pfad=str(pfad), zeilen=[], sha256=hashlib.sha256(daten).hexdigest())
    if pfad.suffix.lower() == ".pdf":
        dok.zeilen = _pdf_zeilen(pfad)
        if not dok.zeilen:  # gescanntes PDF ohne Textebene
            dok.ocr = True
            dok.zeilen, dok.ocr_hinweis = _mit_cache(dok.sha256, ocr_cache, lambda: _pdf_ocr(pfad))
    elif pfad.suffix.lower() in BILDFORMATE:
        dok.ocr = True
        dok.zeilen, dok.ocr_hinweis = _mit_cache(dok.sha256, ocr_cache, lambda: _ocr_bild(pfad, seite=1))
    else:
        raise ValueError(f"Nicht unterstütztes Format: {pfad.name}")
    for i, z in enumerate(dok.zeilen, 1):
        z.nr = i
    return dok


def ordner_einlesen(ordner: Path, ocr_cache: Path | None = None) -> list[Dokument]:
    dateien = sorted(p for p in ordner.iterdir() if p.suffix.lower() in BILDFORMATE | {".pdf"})
    return [einlesen(p, ocr_cache) for p in dateien]


def _mit_cache(sha: str, ordner: Path | None, ocr) -> tuple[list[Zeile], str]:
    """OCR-Ergebnisse werden unter cache/ocr/<sha256>.json abgelegt. Ist Tesseract nicht
    installiert, wird das gespeicherte Ergebnis für genau diese Datei (gleiche Prüfsumme)
    verwendet. So laufen Scans auch auf Rechnern ohne Tesseract reproduzierbar."""
    datei = ordner / f"{sha}.json" if ordner else None
    if tesseract_verfuegbar():
        zeilen, hinweis = ocr()
        if datei and zeilen:
            datei.parent.mkdir(parents=True, exist_ok=True)
            datei.write_text(json.dumps({"hinweis": hinweis, "zeilen": [
                {"seite": z.seite, "text": z.text, "bbox": z.bbox} for z in zeilen]}, ensure_ascii=False, indent=1),
                encoding="utf-8")
        return zeilen, hinweis
    if datei and datei.exists():
        d = json.loads(datei.read_text(encoding="utf-8"))
        zeilen = [Zeile(z["seite"], 0, z["text"], tuple(z["bbox"])) for z in d["zeilen"]]
        return zeilen, d["hinweis"] + " (gespeichertes OCR-Ergebnis, Tesseract hier nicht installiert)"
    return ocr()


# ----------------------------------------------------------------- PDF


def _pdf_zeilen(pfad: Path) -> list[Zeile]:
    import fitz  # PyMuPDF

    zeilen: list[Zeile] = []
    with fitz.open(pfad) as pdf:
        for snr, seite in enumerate(pdf, 1):
            for block in seite.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(s["text"] for s in line["spans"]).rstrip()
                    if text.strip() and not text.startswith("MUSTER"):
                        zeilen.append(Zeile(snr, 0, text, tuple(round(v, 1) for v in line["bbox"])))
    return zeilen


def _pdf_ocr(pfad: Path) -> tuple[list[Zeile], str]:
    import fitz

    zeilen: list[Zeile] = []
    hinweis = ""
    tmp = pfad.with_suffix(".ocr_tmp.png")
    with fitz.open(pfad) as pdf:
        for snr, seite in enumerate(pdf, 1):
            seite.get_pixmap(dpi=250).save(tmp)
            z, hinweis = _ocr_bild(tmp, snr)
            zeilen += z
    tmp.unlink(missing_ok=True)
    return zeilen, hinweis


# ----------------------------------------------------------------- OCR (Tesseract)


def tesseract_verfuegbar() -> bool:
    # FAHRZEUGAKTE_OCR_CACHE=1 erzwingt die gespeicherten OCR-Ergebnisse (exakt reproduzierbar)
    if os.environ.get("FAHRZEUGAKTE_OCR_CACHE") == "1":
        return False
    return shutil.which("tesseract") is not None


def _ocr_bild(pfad: Path, seite: int) -> tuple[list[Zeile], str]:
    """Tesseract liefert Wörter mit Koordinaten (TSV). Wir fassen sie zu Zeilen zusammen
    und merken uns die mittlere Erkennungssicherheit."""
    if not tesseract_verfuegbar():
        return [], "OCR nicht verfügbar (Tesseract nicht installiert) – Dokument muss manuell geprüft werden"
    tsv = subprocess.run(
        ["tesseract", str(pfad), "stdout", "-l", "deu+eng", "--psm", "4", "tsv"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout
    gruppen: dict[tuple, list] = {}
    konf: list[float] = []
    for row in tsv.splitlines()[1:]:
        f = row.split("\t")
        if len(f) < 12 or not f[11].strip():
            continue
        c = float(f[10])
        if c < 0:
            continue
        konf.append(c)
        key = (int(f[2]), int(f[3]), int(f[4]))  # block, absatz, zeile
        x, y, w, h = map(int, f[6:10])
        gruppen.setdefault(key, []).append((x, y, x + w, y + h, f[11]))
    zeilen = []
    for woerter in gruppen.values():
        text = " ".join(w[4] for w in woerter)
        if text.startswith("MUSTER"):
            continue
        bbox = (min(w[0] for w in woerter), min(w[1] for w in woerter),
                max(w[2] for w in woerter), max(w[3] for w in woerter))
        zeilen.append(Zeile(seite, 0, text, tuple(float(v) for v in bbox)))
    zeilen.sort(key=lambda z: (z.bbox[1], z.bbox[0]))
    mittel = sum(konf) / len(konf) if konf else 0
    return zeilen, f"OCR, mittlere Erkennungssicherheit {mittel:.0f} %"
