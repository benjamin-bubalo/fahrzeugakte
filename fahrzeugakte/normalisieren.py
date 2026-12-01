"""Normalisierung und Plausibilitätsprüfung einzelner Werte.

Alles hier ist deterministisch und ohne Modell testbar.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any, Optional

# ---------------------------------------------------------------- Text

_STRICHE = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
_APOSTROPHE = dict.fromkeys(map(ord, "’‘´`ʼ"), "'")


def text_norm(s: str) -> str:
    """Für den Vergleich von Zitaten: Kleinbuchstaben, Striche/Apostrophe vereinheitlicht,
    Leerraum zusammengefasst."""
    s = unicodedata.normalize("NFKC", s or "")
    s = s.translate(_STRICHE).translate(_APOSTROPHE)
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


# ---------------------------------------------------------------- Zahlen


def zahl(roh: Any) -> Optional[float]:
    """Liest Zahlen in Schweizer (1'234.50), deutscher (1.234,50) und englischer (1,234.50)
    Schreibweise. Gibt None zurück, wenn nichts Sinnvolles erkennbar ist."""
    if roh is None:
        return None
    if isinstance(roh, (int, float)):
        return float(roh)
    s = str(roh).translate(_APOSTROPHE).replace(" ", " ")
    s = s.replace(".–", "").replace(".-", "").replace(",–", "").replace(",-", "")
    m = re.search(r"-?\d[\d' .,]*", s)
    if not m:
        return None
    t = m.group(0).strip().rstrip(".,").replace(" ", "").replace("'", "")
    if "," in t and "." in t:
        # das zuletzt stehende Zeichen ist das Dezimaltrennzeichen
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        teile = t.split(",")
        t = t.replace(",", ".") if len(teile) == 2 and len(teile[1]) in (1, 2) else t.replace(",", "")
    elif t.count(".") > 1 or (t.count(".") == 1 and len(t.split(".")[1]) == 3):
        t = t.replace(".", "")  # 1.234 oder 1.234.567 als Tausendertrennung
    try:
        return float(t)
    except ValueError:
        return None


def ganzzahl(roh: Any) -> Optional[int]:
    z = zahl(roh)
    return int(round(z)) if z is not None else None


# ---------------------------------------------------------------- Datum

_MONATE = {
    "jan": 1, "januar": 1, "january": 1, "jänner": 1,
    "feb": 2, "februar": 2, "february": 2,
    "mär": 3, "märz": 3, "mar": 3, "march": 3, "maerz": 3,
    "apr": 4, "april": 4,
    "mai": 5, "may": 5,
    "jun": 6, "juni": 6, "june": 6,
    "jul": 7, "juli": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oktober": 10, "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dez": 12, "dezember": 12, "dec": 12, "december": 12,
}


def datum(roh: Any) -> Optional[str]:
    """Gibt ein ISO-Datum (JJJJ-MM-TT) zurück oder None."""
    if roh is None:
        return None
    s = str(roh).strip().lower()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        j, mo, t = map(int, m.groups())
        return _iso(j, mo, t)
    m = re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{2,4})", s)
    if m:
        t, mo, j = map(int, m.groups())
        if j < 100:
            j += 1900 if j > 30 else 2000
        return _iso(j, mo, t)
    m = re.search(r"(\d{1,2})\.?\s+([a-zäöü]+)\.?\s+(\d{4})", s)
    if m and m.group(2) in _MONATE:
        return _iso(int(m.group(3)), _MONATE[m.group(2)], int(m.group(1)))
    m = re.search(r"([a-zäöü]+)\.?\s+(\d{1,2}),?\s+(\d{4})", s)
    if m and m.group(1) in _MONATE:
        return _iso(int(m.group(3)), _MONATE[m.group(1)], int(m.group(2)))
    return None


def _iso(j: int, mo: int, t: int) -> Optional[str]:
    try:
        return date(j, mo, t).isoformat()
    except ValueError:
        return None


# ---------------------------------------------------------------- Fahrgestellnummer

# Bei OCR und Abschreiben häufig verwechselt. In 17-stelligen VINs sind I, O, Q verboten.
_VERWECHSLUNG = str.maketrans({"O": "0", "Q": "0", "I": "1"})


def fgnr(roh: Any) -> Optional[str]:
    """Grossbuchstaben, ohne Leerzeichen, Punkte und Bindestriche."""
    if not roh:
        return None
    s = re.sub(r"[\s.\-/]", "", str(roh).upper())
    return s or None


def fgnr_vergleich(s: Optional[str]) -> Optional[str]:
    """Schlüssel für den Abgleich: typische Verwechslungen O/0, I/1 aufgelöst."""
    return s.translate(_VERWECHSLUNG) if s else None


def fgnr_probleme(s: Optional[str], baujahr: Optional[int]) -> list[str]:
    """Plausibilitätsregeln. Vor 1981 gab es keine einheitliche 17-stellige VIN,
    deshalb werden ältere Nummern nur grob geprüft."""
    if not s:
        return []
    p = []
    if not re.search(r"\d", s):
        p.append("Fahrgestellnummer enthält keine Ziffer (vermutlich falsch erkannt)")
    if not re.fullmatch(r"[A-Z0-9]+", s):
        p.append("Fahrgestellnummer enthält unzulässige Zeichen")
    if len(s) == 17:
        if re.search(r"[IOQ]", s):
            p.append("17-stellige VIN enthält I, O oder Q (vermutlich Verwechslung mit 1/0)")
    elif baujahr and baujahr >= 1981:
        p.append(f"Baujahr {baujahr}, aber Fahrgestellnummer hat {len(s)} statt 17 Stellen")
    elif len(s) < 5:
        p.append("Fahrgestellnummer auffällig kurz")
    elif re.search(r"[A-Z]", s[2:]) and "O" in s:
        p.append("Buchstabe O in Fahrgestellnummer, möglicherweise Ziffer 0")
    return p


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    vorher = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        jetzt = [i]
        for j, cb in enumerate(b, 1):
            jetzt.append(min(vorher[j] + 1, jetzt[j - 1] + 1, vorher[j - 1] + (ca != cb)))
        vorher = jetzt
    return vorher[-1]


# ---------------------------------------------------------------- Währung, Einheit, Typ

_WAEHRUNG = {
    "chf": "CHF", "fr": "CHF", "sfr": "CHF", "fr.": "CHF",
    "eur": "EUR", "€": "EUR", "euro": "EUR",
    "dm": "DM", "deutsche mark": "DM",
    "gbp": "GBP", "£": "GBP", "pfund": "GBP",
    "usd": "USD", "$": "USD",
}


def waehrung(roh: Any) -> Optional[str]:
    if not roh:
        return None
    s = str(roh).strip().lower()
    if s in _WAEHRUNG:
        return _WAEHRUNG[s]
    for k, v in _WAEHRUNG.items():
        if len(k) > 1 and re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", s):
            return v
    for k in ("€", "£", "$"):
        if k in s:
            return _WAEHRUNG[k]
    return None


def einheit(roh: Any) -> Optional[str]:
    if not roh:
        return None
    s = str(roh).strip().lower()
    if s in ("mi", "mls", "meilen", "miles", "mile", "meile") or "meil" in s or "mile" in s:
        return "mi"
    if s.startswith("km") or "kilometer" in s:
        return "km"
    return None


def in_km(stand: Optional[int], einh: Optional[str]) -> Optional[int]:
    if stand is None:
        return None
    return int(round(stand * 1.609344)) if einh == "mi" else stand


def dokumenttyp(roh: Any) -> Optional[str]:
    if not roh:
        return None
    s = str(roh).strip().lower()
    for typ, schluessel in (
        ("zertifikat", ("zertifikat", "certificate", "expertise", "gutachten")),
        ("kaufvertrag", ("kaufvertrag", "vertrag", "contract", "kauf")),
        ("serviceheft", ("serviceheft", "service", "wartungsnachweis", "inspektion")),
        ("rechnung", ("rechnung", "invoice", "faktura", "quittung")),
    ):
        if any(k in s for k in schluessel):
            return typ
    return None


_MARKEN_ALIAS = {"vw": "Volkswagen", "mercedes": "Mercedes-Benz", "benz": "Mercedes-Benz",
                 "alfa": "Alfa Romeo", "chevy": "Chevrolet"}


def marke(roh: Any) -> Optional[str]:
    """Kanonischer Herstellername (VW -> Volkswagen). Unbekannte Namen bleiben unverändert.
    (Eingeführt nach dem ersten Lauf auf dem Testsatz.)"""
    if roh is None or not str(roh).strip():
        return None
    s = str(roh).strip()
    return _MARKEN_ALIAS.get(s.lower(), s)


def jahr(roh: Any) -> Optional[int]:
    z = ganzzahl(roh)
    if z is None:
        return None
    return z if 1886 <= z <= date.today().year else None
