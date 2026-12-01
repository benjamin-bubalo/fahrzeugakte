"""Extraktion der Felder. Mehrere austauschbare Backends mit identischem Ausgabeformat:

  regel      – Regex-Baseline ohne Modell (Vergleichsmassstab)
  ollama     – lokales Sprachmodell, Daten verlassen den Rechner nicht
  anthropic  – Claude per API
  openai     – OpenAI per API
  wiedergabe – spielt gespeicherte Modellantworten ab (reproduzierbar, ohne Modell)

Jede Live-Antwort wird unter cache/<backend>/<dokument>.json gespeichert. So lässt sich
jeder Lauf exakt wiederholen und die Auswertung ohne Modell erneut rechnen.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Optional

from . import normalisieren as N
from .schema import FELDER, Dokument

PROMPT = """Du extrahierst Daten aus einem Dokument zu einem Sammlerfahrzeug.
Der Text ist zeilenweise nummeriert: [nr] Text.

Gib ausschliesslich JSON zurück, exakt in dieser Form:
{{"felder": {{"<feldname>": {{"wert": ..., "zeile": <nr>, "zitat": "<wörtlicher Ausschnitt>", "konfidenz": <0..1>}}}}}}

Felder:
{felder}

Regeln:
- "zitat" ist ein wörtlicher, unveränderter Ausschnitt aus genau der angegebenen Zeile, der den Wert belegt.
- Steht eine Angabe nicht im Dokument, setze "wert": null, "zeile": null, "zitat": "" und erfinde nichts.
- Fahrgestellnummer genau so übernehmen, wie sie dasteht (keine Korrektur von Tippfehlern).
- kilometerstand nur als Zahl, die Einheit gehört in "einheit" (km oder mi).
- betrag ist der Gesamtbetrag (inkl. Steuern) bzw. der Kaufpreis.
- aussteller: bei Rechnung/Serviceheft die Werkstatt, beim Kaufvertrag der Verkäufer,
  beim Zertifikat die ausstellende Stelle.
- konfidenz: wie sicher du bist, dass der Wert korrekt und eindeutig ist.

Dokument:
{text}
"""


def prompt_fuer(dok: Dokument) -> str:
    felder = "\n".join(f"- {k}: {v}" for k, v in FELDER.items())
    return PROMPT.format(felder=felder, text=dok.nummeriert())


def json_aus_antwort(text: str) -> dict:
    """Modelle umrahmen JSON manchmal mit Text oder ```-Blöcken. Wir nehmen das äusserste
    {...}-Objekt."""
    start, ende = text.find("{"), text.rfind("}")
    if start < 0 or ende < 0:
        raise ValueError("Keine JSON-Antwort erhalten")
    daten = json.loads(text[start : ende + 1])
    return daten.get("felder", daten)


def _post(url: str, kopf: dict, nutzlast: dict, timeout: int = 300) -> dict:
    req = urllib.request.Request(url, data=json.dumps(nutzlast).encode(), headers=kopf, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


class Backend:
    name = "basis"

    def __init__(self, cache: Optional[Path] = None):
        self.cache = cache

    def roh(self, dok: Dokument, versuch: int = 0) -> dict:
        raise NotImplementedError

    def extrahieren(self, dok: Dokument) -> dict:
        if not dok.zeilen:
            # Ein leeres Dokument nie ans Modell schicken: es erfindet sonst Werte
            # (im ersten echten Lauf: „Meine Werkstatt AG“ auf einem Scan ohne erkannten Text).
            return {"modell": "-", "felder": {}, "hinweis": "kein Text erkannt, Modell nicht aufgerufen"}
        antwort = self.roh(dok)
        antwort.pop("unvollstaendig", None)  # bei der Wiedergabe neu beurteilen
        if not vollstaendig(antwort) and not isinstance(self, (Wiedergabe, Regel)):
            # Kleine Modelle liefern gelegentlich verstümmeltes JSON: einmal neu fragen
            antwort = self.roh(dok, versuch=1)
            antwort["wiederholt"] = True
        if not vollstaendig(antwort):
            antwort["unvollstaendig"] = True
        if self.cache:
            ziel = self.cache / self.name
            ziel.mkdir(parents=True, exist_ok=True)
            (ziel / f"{dok.id}.json").write_text(json.dumps(antwort, ensure_ascii=False, indent=2), encoding="utf-8")
        return antwort


def vollstaendig(antwort: dict, mindestens: int = 4) -> bool:
    """Ist die Antwort brauchbar? Sie muss mindestens einige der erwarteten Felder enthalten.
    Fehlende Felder gelten als „nicht genannt“ – ob das in Ordnung ist, entscheiden danach die
    Pflichtfelder je Dokumenttyp. (Die erste Fassung verlangte 8 von 11 Feldern und verwarf
    damit eine völlig korrekte Antwort zum Jaguar-Zertifikat, auf dem es schlicht keinen
    Kilometerstand und keinen Betrag gibt.)"""
    felder = antwort.get("felder") or {}
    return isinstance(felder, dict) and sum(k in felder and (felder[k] is None or isinstance(felder[k], dict))
                                            for k in FELDER) >= mindestens


class Ollama(Backend):
    name = "ollama"

    def __init__(self, cache=None):
        super().__init__(cache)
        self.modell = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
        self.url = os.environ.get("OLLAMA_URL", "http://localhost:11434")

    def roh(self, dok, versuch=0):
        r = _post(f"{self.url}/api/chat", {"Content-Type": "application/json"}, {
            "model": self.modell, "format": "json", "stream": False,
            "options": {"temperature": 0 if versuch == 0 else 0.3, "seed": versuch},
            "messages": [{"role": "user", "content": prompt_fuer(dok)}],
        })
        return {"modell": self.modell, "felder": json_aus_antwort(r["message"]["content"])}


class Anthropic(Backend):
    name = "anthropic"

    def __init__(self, cache=None):
        super().__init__(cache)
        self.schluessel = os.environ.get("ANTHROPIC_API_KEY")
        self.modell = os.environ.get("ANTHROPIC_MODEL")
        if not self.schluessel or not self.modell:
            raise SystemExit("Bitte ANTHROPIC_API_KEY und ANTHROPIC_MODEL setzen.")

    def roh(self, dok, versuch=0):
        r = _post("https://api.anthropic.com/v1/messages", {
            "Content-Type": "application/json", "x-api-key": self.schluessel,
            "anthropic-version": "2023-06-01",
        }, {
            "model": self.modell, "max_tokens": 2000, "temperature": 0,
            "messages": [{"role": "user", "content": prompt_fuer(dok)}],
        })
        text = "".join(b.get("text", "") for b in r["content"])
        return {"modell": self.modell, "felder": json_aus_antwort(text)}


class OpenAI(Backend):
    name = "openai"

    def __init__(self, cache=None):
        super().__init__(cache)
        self.schluessel = os.environ.get("OPENAI_API_KEY")
        self.modell = os.environ.get("OPENAI_MODEL")
        if not self.schluessel or not self.modell:
            raise SystemExit("Bitte OPENAI_API_KEY und OPENAI_MODEL setzen.")

    def roh(self, dok, versuch=0):
        r = _post("https://api.openai.com/v1/chat/completions", {
            "Content-Type": "application/json", "Authorization": f"Bearer {self.schluessel}",
        }, {
            "model": self.modell, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt_fuer(dok)}],
        })
        return {"modell": self.modell, "felder": json_aus_antwort(r["choices"][0]["message"]["content"])}


class Wiedergabe(Backend):
    """Spielt gespeicherte Antworten eines früheren Laufs ab: wiedergabe:<backend>."""

    def __init__(self, quelle: str, cache: Path):
        super().__init__(None)
        self.name = f"wiedergabe:{quelle}"
        self.ordner = cache / quelle

    def roh(self, dok, versuch=0):
        pfad = self.ordner / f"{dok.id}.json"
        if not pfad.exists():
            raise SystemExit(f"Keine gespeicherte Antwort für {dok.id} in {self.ordner}")
        return json.loads(pfad.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ Regex-Baseline

MARKEN = ["Mercedes-Benz", "Mercedes", "Porsche", "Jaguar", "BMW", "Ferrari", "Lamborghini",
          "Aston Martin", "Alfa Romeo", "Maserati", "Lancia", "Fiat", "Volkswagen", "VW", "Audi"]

_MUSTER = {
    "fahrgestellnummer": r"(?:fahrgestell[\w\-.]*|chassis[\w\-. ]*?|fin|vin)\s*[:.]?\s*([A-Z0-9][A-Z0-9 \-]{4,22}[A-Z0-9])",
    "baujahr": r"(?:jahrgang|baujahr|bj\.|erstzulassung|erste inverkehrsetzung|year of manufacture)\s*:?\s*((?:19|20)\d\d)",
    "kilometerstand": r"(?:km[\- ]stand|kilometerstand|tachostand|odometer)[^\d]{0,25}(\d[\d'.,]*)\s*(km|miles|meilen|mi)?",
    "betrag": r"(?:total|gesamtbetrag|rechnungsbetrag|rechnungstotal|kaufpreis|total due)[^\d]{0,40}?(chf|dm|eur|gbp|usd|fr\.)?\s*(\d[\d'.,]*)",
}


class Regel(Backend):
    """Einfache Muster, bewusst ohne Modell. Dient als ehrlicher Vergleichsmassstab."""

    name = "regel"

    def roh(self, dok, versuch=0):
        z = dok.zeilen
        felder: dict[str, dict] = {k: {"wert": None, "zeile": None, "zitat": ""} for k in FELDER}

        def setze(feld, wert, zeile, zitat):
            if felder[feld]["wert"] is None and wert not in (None, ""):
                felder[feld] = {"wert": wert, "zeile": zeile.nr, "zitat": zitat.strip()}

        for zl in z[:4]:
            typ = N.dokumenttyp(zl.text)
            if typ:
                setze("dokumenttyp", typ, zl, zl.text)
        for zl in z:
            t = zl.text
            for feld in ("fahrgestellnummer", "baujahr"):
                m = re.search(_MUSTER[feld], t, re.I)
                if m:
                    setze(feld, m.group(1).strip(), zl, m.group(0))
            m = re.search(_MUSTER["kilometerstand"], t, re.I)
            if m:
                setze("kilometerstand", m.group(1), zl, m.group(0))
                setze("einheit", N.einheit(m.group(2)) or "km", zl, m.group(0))
            m = re.search(_MUSTER["betrag"], t, re.I)
            if m:
                setze("betrag", m.group(2), zl, m.group(0))
                if m.group(1):
                    setze("waehrung", N.waehrung(m.group(1)), zl, m.group(1))
            for marke in MARKEN:
                if re.search(rf"\b{re.escape(marke)}\b", t):
                    setze("marke", marke, zl, marke)
                    rest = re.split(rf"\b{re.escape(marke)}\b", t, maxsplit=1)[1]
                    modell = re.split(r"[,(]| Jahrgang| Fahrgestell", rest)[0].strip(" :-")
                    if modell:
                        setze("modell", modell, zl, modell)
                    break
            if N.datum(t):
                setze("datum", N.datum(t), zl, t)
        if felder["dokumenttyp"]["wert"] is None:
            typ = N.dokumenttyp(dok.text[:300])
            if typ:
                felder["dokumenttyp"] = {"wert": typ, "zeile": None, "zitat": ""}
        # Aussteller: Verkäufer- oder Stempelzeile, sonst erste Zeile
        for zl in z:
            m = re.match(r"(?:verkäufer|stempel)\s*:\s*([^,(]+)", zl.text, re.I)
            if m:
                setze("aussteller", m.group(1).strip(), zl, m.group(0))
        if z:
            kopf = re.split(r"[,\-–]", z[0].text)[0].strip()
            if not N.dokumenttyp(kopf):
                setze("aussteller", kopf, z[0], z[0].text)
        return {"modell": "regex", "felder": felder}


def backend_waehlen(name: str, cache: Path) -> Backend:
    if name.startswith("wiedergabe:"):
        return Wiedergabe(name.split(":", 1)[1], cache)
    klassen = {"regel": Regel, "ollama": Ollama, "anthropic": Anthropic, "openai": OpenAI}
    if name not in klassen:
        raise SystemExit(f"Unbekanntes Backend '{name}'. Möglich: {', '.join(klassen)}, wiedergabe:<name>")
    return klassen[name](cache)
