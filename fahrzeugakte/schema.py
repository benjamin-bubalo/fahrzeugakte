"""Datenmodell: Dokumente, Zeilen, extrahierte Felder mit Evidenz."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

# Felder, die pro Dokument extrahiert werden. Reihenfolge = Reihenfolge im Bericht.
FELDER: dict[str, str] = {
    "dokumenttyp": "rechnung | serviceheft | kaufvertrag | zertifikat",
    "fahrgestellnummer": "Fahrgestell-/Chassisnummer bzw. VIN, genau wie im Dokument",
    "marke": "Hersteller, z. B. Porsche",
    "modell": "Modellbezeichnung, z. B. 911 T 2.4",
    "baujahr": "Baujahr als Zahl",
    "datum": "Datum des Dokuments (Rechnungs-, Service-, Vertrags- oder Ausstellungsdatum)",
    "kilometerstand": "Kilometer- bzw. Meilenstand als Zahl",
    "einheit": "km oder mi",
    "betrag": "Gesamtbetrag als Zahl",
    "waehrung": "CHF, EUR, DM, GBP, USD",
    "aussteller": "Werkstatt, Händler, Verkäufer oder ausstellende Stelle",
}

DOKUMENTTYPEN = ("rechnung", "serviceheft", "kaufvertrag", "zertifikat")

# Evidenzgrade: wie stark ist eine Angabe belegt?
EVIDENZ = {
    "A": "Zertifikat / Herstellerbeleg",
    "B": "Originalbeleg Werkstatt oder Händler",
    "C": "Angabe Dritter (z. B. laut Verkäufer, ca.-Angabe)",
    "D": "nicht im Dokument belegt",
}


@dataclass
class Zeile:
    seite: int  # 1-basiert
    nr: int  # laufende Zeilennummer im Dokument, 1-basiert
    text: str
    bbox: tuple[float, float, float, float]  # x0, y0, x1, y1 in Punkt (PDF) bzw. Pixel (Bild)


@dataclass
class Dokument:
    id: str
    pfad: str
    zeilen: list[Zeile]
    ocr: bool = False
    ocr_hinweis: str = ""
    sha256: str = ""

    @property
    def text(self) -> str:
        return "\n".join(z.text for z in self.zeilen)

    def nummeriert(self) -> str:
        """Text mit Zeilennummern, so wie er dem Modell gezeigt wird."""
        return "\n".join(f"[{z.nr}] {z.text}" for z in self.zeilen)


@dataclass
class Evidenz:
    seite: Optional[int] = None
    zeile: Optional[int] = None
    zitat: str = ""
    bbox: Optional[tuple[float, float, float, float]] = None
    beleg: str = "nein"  # exakt | unscharf | nein


@dataclass
class Feld:
    name: str
    wert: Any = None
    roh: Any = None  # Wert, wie ihn das Modell geliefert hat
    konfidenz_modell: Optional[float] = None
    konfidenz: float = 0.0  # kombinierte Konfidenz nach Prüfung
    evidenzgrad: str = "D"
    evidenz: Evidenz = field(default_factory=Evidenz)
    probleme: list[str] = field(default_factory=list)
    pruefen: bool = False

    def als_dict(self) -> dict:
        return asdict(self)


@dataclass
class Ergebnis:
    """Alle Felder eines Dokuments."""

    dokument: str
    felder: dict[str, Feld]
    backend: str
    hinweise: list[str] = field(default_factory=list)

    def wert(self, name: str) -> Any:
        f = self.felder.get(name)
        return f.wert if f else None

    def als_dict(self) -> dict:
        return {
            "dokument": self.dokument,
            "backend": self.backend,
            "hinweise": self.hinweise,
            "felder": {k: v.als_dict() for k, v in self.felder.items()},
        }
