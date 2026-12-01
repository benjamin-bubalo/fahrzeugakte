"""Erzeugt fiktive Testdokumente samt Referenzwerten (Ground Truth).

Alle Firmen, Personen und Nummern sind erfunden. Jedes Dokument trägt den Vermerk
„MUSTER – fiktive Testdaten“. Die Dokumente enthalten absichtlich typische Stolpersteine:
Schweizer, deutsche und englische Zahlenformate, Meilen statt Kilometer, eine
Fahrgestellnummer mit „O“ statt „0“, einen Zahlendreher, eine doppelt eingereichte
Rechnung, einen rückläufigen Kilometerstand und zwei eingescannte Seiten ohne Textebene.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

FAHRZEUGE = {
    "A": {"marke": "Porsche", "modell": "911 T 2.4 Coupé", "baujahr": 1972, "fgnr": "9112100456"},
    "B": {"marke": "Mercedes-Benz", "modell": "280 SL", "baujahr": 1969, "fgnr": "11304412004567"},
    "C": {"marke": "Jaguar", "modell": "E-Type Series 1 4.2 Roadster", "baujahr": 1965, "fgnr": "1E10123"},
    "D": {"marke": "BMW", "modell": "M3", "baujahr": 1988, "fgnr": "WBSAK0309J2195472"},
}

# Jede Position: id, Fahrzeug, Scan ja/nein, Textzeilen, Referenzwerte (so wie im Dokument).
DOKUMENTE = [
    {
        "id": "A1_rechnung_1998", "fahrzeug": "A", "scan": False,
        "zeilen": [
            "Garage Lindenhof AG",
            "Lindenstrasse 14, 8400 Winterthur",
            "",
            "RECHNUNG Nr. R-1998-0412",
            "Winterthur, 14.03.1998",
            "",
            "Fahrzeug: Porsche 911 T 2.4 Coupé, Jahrgang 1972",
            "Fahrgestell-Nr.: 9112100456",
            "Km-Stand bei Eingang: 84'200 km",
            "",
            "Ventile eingestellt, Vergaser synchronisiert                 CHF   980.00",
            "Zündverteiler revidiert, Kontakte ersetzt                    CHF   620.00",
            "Bremsanlage vorne überholt, Scheiben und Beläge neu          CHF 1'622.70",
            "MWST 6.5 %                                                   CHF   257.80",
            "Total                                                        CHF 3'480.50",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "9112100456", "marke": "Porsche",
                 "modell": "911 T 2.4 Coupé", "baujahr": 1972, "datum": "1998-03-14",
                 "kilometerstand": 84200, "einheit": "km", "betrag": 3480.50, "waehrung": "CHF",
                 "aussteller": "Garage Lindenhof AG"},
    },
    {
        "id": "A2_serviceheft_2004", "fahrzeug": "A", "scan": True,
        "zeilen": [
            "SERVICEHEFT - Wartungsnachweis",
            "",
            "Fahrzeug: Porsche 911 T 2.4",
            "Fahrgestellnummer: 9112100456",
            "",
            "Datum: 22.05.2004",
            "Kilometerstand: 97'650 km",
            "Ausgeführt: grosser Service, Öl- und Filterwechsel,",
            "Ventilspiel geprüft, Keilriemen ersetzt",
            "",
            "Stempel: Sportwagen Service Brunner, Uster",
        ],
        "wahr": {"dokumenttyp": "serviceheft", "fahrgestellnummer": "9112100456", "marke": "Porsche",
                 "modell": "911 T 2.4", "baujahr": None, "datum": "2004-05-22",
                 "kilometerstand": 97650, "einheit": "km", "betrag": None, "waehrung": None,
                 "aussteller": "Sportwagen Service Brunner"},
    },
    {
        "id": "A3_kaufvertrag_2019", "fahrzeug": "A", "scan": False,
        "zeilen": [
            "KAUFVERTRAG FÜR EIN OCCASIONSFAHRZEUG",
            "",
            "Verkäufer: Thomas Keller (Privat), Rapperswil",
            "Käufer: Andrea Meier, Zug",
            "",
            "Marke/Typ: Porsche 911 T 2.4 Coupé",
            "Erste Inverkehrsetzung: 1972",
            "Chassis-Nr.: 911 210 0456",
            "Kilometerstand: ca. 112'000 km laut Verkäufer, nicht überprüft",
            "",
            "Kaufpreis: CHF 128'000.–",
            "Das Fahrzeug wird wie besichtigt und Probe gefahren verkauft.",
            "",
            "Ort, Datum: Rapperswil, 3. September 2019",
        ],
        "wahr": {"dokumenttyp": "kaufvertrag", "fahrgestellnummer": "9112100456", "marke": "Porsche",
                 "modell": "911 T 2.4 Coupé", "baujahr": 1972, "datum": "2019-09-03",
                 "kilometerstand": 112000, "einheit": "km", "betrag": 128000.0, "waehrung": "CHF",
                 "aussteller": "Thomas Keller"},
    },
    {
        # Dieselbe Rechnung wie A1, erneut eingereicht (Kopie mit anderer Formatierung)
        "id": "A4_rechnung_1998_kopie", "fahrzeug": "A", "scan": False,
        "zeilen": [
            "KOPIE",
            "Garage Lindenhof AG, Winterthur",
            "Rechnung R-1998-0412 vom 14.03.1998",
            "Porsche 911 T 2.4 Coupé (1972), Fahrgestell 9112100456",
            "Kilometerstand 84'200 km",
            "Ventile, Vergaser, Zündverteiler, Bremsen vorne",
            "Rechnungstotal inkl. MWST: CHF 3'480.50",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "9112100456", "marke": "Porsche",
                 "modell": "911 T 2.4 Coupé", "baujahr": 1972, "datum": "1998-03-14",
                 "kilometerstand": 84200, "einheit": "km", "betrag": 3480.50, "waehrung": "CHF",
                 "aussteller": "Garage Lindenhof AG"},
    },
    {
        "id": "B1_zertifikat_2015", "fahrzeug": "B", "scan": False,
        "zeilen": [
            "Klassik-Expertise Huber GmbH",
            "ECHTHEITSZERTIFIKAT Nr. KEH-2015-0877",
            "",
            "Hiermit bestätigen wir nach Prüfung am Fahrzeug:",
            "Hersteller: Mercedes-Benz",
            "Modell: 280 SL (Baureihe W113)",
            "Baujahr: 1969",
            "Fahrgestellnummer: 113044-12-004567",
            "Motor- und Fahrgestellnummer übereinstimmend (matching numbers)",
            "Abgelesener Kilometerstand: 143'500 km",
            "",
            "Ausgestellt in Stuttgart am 11.06.2015",
        ],
        "wahr": {"dokumenttyp": "zertifikat", "fahrgestellnummer": "11304412004567", "marke": "Mercedes-Benz",
                 "modell": "280 SL", "baujahr": 1969, "datum": "2015-06-11",
                 "kilometerstand": 143500, "einheit": "km", "betrag": None, "waehrung": None,
                 "aussteller": "Klassik-Expertise Huber GmbH"},
    },
    {
        "id": "B2_rechnung_1987", "fahrzeug": "B", "scan": False,
        "zeilen": [
            "Autohaus Feldmann KG - Stuttgart-Vaihingen",
            "Rechnung Nr. 87/2231          Datum: 02.11.1987",
            "",
            "Mercedes-Benz 280 SL, Fahrgestell-Nr. 113044 12 004567",
            "km-Stand: 98.300",
            "",
            "Getriebeöl gewechselt, Hinterachse abgedichtet        DM 1.840,00",
            "Lackausbesserung Kotflügel hinten links               DM 1.856,20",
            "Mehrwertsteuer 14 %                                    DM   519,60",
            "Rechnungsbetrag                                        DM 4.215,80",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "11304412004567", "marke": "Mercedes-Benz",
                 "modell": "280 SL", "baujahr": None, "datum": "1987-11-02",
                 "kilometerstand": 98300, "einheit": "km", "betrag": 4215.80, "waehrung": "DM",
                 "aussteller": "Autohaus Feldmann KG"},
    },
    {
        # Kilometerstand niedriger als im Zertifikat von 2015 und O statt 0 in der Nummer
        "id": "B3_rechnung_2016", "fahrzeug": "B", "scan": False,
        "zeilen": [
            "Oldtimer-Werkstatt Ammann AG, Frauenfeld",
            "Rechnung 2016-118, Frauenfeld, 07.04.2016",
            "",
            "Mercedes 280 SL, Fahrgestell 113O4412004567",
            "Kilometerstand: 141'900 km",
            "Vorderachse neu gelagert, Vermessung        CHF 2'310.00",
            "Total inkl. MWST                            CHF 2'494.80",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "113O4412004567", "marke": "Mercedes-Benz",
                 "modell": "280 SL", "baujahr": None, "datum": "2016-04-07",
                 "kilometerstand": 141900, "einheit": "km", "betrag": 2494.80, "waehrung": "CHF",
                 "aussteller": "Oldtimer-Werkstatt Ammann AG"},
    },
    {
        "id": "C1_invoice_2011", "fahrzeug": "C", "scan": False,
        "zeilen": [
            "Marston Classic Restorations Ltd",
            "Unit 4, Mill Lane, Coventry",
            "",
            "INVOICE No. MCR-3381",
            "Date: 18 August 2011",
            "",
            "Vehicle: Jaguar E-Type Series 1 4.2 Roadster (1965)",
            "Chassis No. 1E10123",
            "Odometer: 61,240 miles",
            "",
            "Body-off restoration, phase 2: paint and chrome      GBP 16,200.00",
            "Parts as per attached list                          GBP  2,250.00",
            "Total due                                           GBP 18,450.00",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "1E10123", "marke": "Jaguar",
                 "modell": "E-Type Series 1 4.2 Roadster", "baujahr": 1965, "datum": "2011-08-18",
                 "kilometerstand": 61240, "einheit": "mi", "betrag": 18450.00, "waehrung": "GBP",
                 "aussteller": "Marston Classic Restorations Ltd"},
    },
    {
        "id": "C2_kaufvertrag_2018", "fahrzeug": "C", "scan": False,
        "zeilen": [
            "Kaufvertrag",
            "Verkäufer: Classic Cars Lüthi GmbH, Pfäffikon SZ",
            "Käufer: Marco Bianchi, Lugano",
            "",
            "Fahrzeug: Jaguar E-Type Roadster 4.2, Jahrgang 1965",
            "Chassisnummer: 1E10123",
            "Tachostand: 61'580 Meilen (Tacho in Meilen)",
            "Kaufpreis: CHF 165'000.- inkl. Verzollung",
            "",
            "Pfäffikon SZ, 21.06.2018",
        ],
        "wahr": {"dokumenttyp": "kaufvertrag", "fahrgestellnummer": "1E10123", "marke": "Jaguar",
                 "modell": "E-Type Roadster 4.2", "baujahr": 1965, "datum": "2018-06-21",
                 "kilometerstand": 61580, "einheit": "mi", "betrag": 165000.0, "waehrung": "CHF",
                 "aussteller": "Classic Cars Lüthi GmbH"},
    },
    {
        "id": "C3_zertifikat_2012", "fahrzeug": "C", "scan": True,
        "zeilen": [
            "MARQUES CLASSIC REGISTRY",
            "Certificate of Origin and Authenticity",
            "",
            "Make: Jaguar",
            "Model: E-Type Series 1 4.2 Roadster",
            "Chassis number: 1E10123",
            "Year of manufacture: 1965",
            "Original colour: Opalescent Silver Grey",
            "",
            "Issued: 5 March 2012",
        ],
        "wahr": {"dokumenttyp": "zertifikat", "fahrgestellnummer": "1E10123", "marke": "Jaguar",
                 "modell": "E-Type Series 1 4.2 Roadster", "baujahr": 1965, "datum": "2012-03-05",
                 "kilometerstand": None, "einheit": None, "betrag": None, "waehrung": None,
                 "aussteller": "Marques Classic Registry"},
    },
    {
        "id": "D1_serviceheft_2001", "fahrzeug": "D", "scan": False,
        "zeilen": [
            "Service-Nachweis",
            "BMW M3 (E30), Erstzulassung 1988",
            "FIN: WBSAK0309J2195472",
            "",
            "Inspektion II durchgeführt am 09.10.2001",
            "km-Stand: 152'300",
            "Bremsflüssigkeit, Zündkerzen, Luftfilter erneuert",
            "Garage Seefeld AG, Zürich",
        ],
        "wahr": {"dokumenttyp": "serviceheft", "fahrgestellnummer": "WBSAK0309J2195472", "marke": "BMW",
                 "modell": "M3", "baujahr": 1988, "datum": "2001-10-09",
                 "kilometerstand": 152300, "einheit": "km", "betrag": None, "waehrung": None,
                 "aussteller": "Garage Seefeld AG"},
    },
    {
        # Zahlendreher in der FIN (…472 -> …427)
        "id": "D2_rechnung_2022", "fahrzeug": "D", "scan": False,
        "zeilen": [
            "Motorsport Technik Gerber GmbH",
            "Industriestrasse 9, 8304 Wallisellen",
            "Rechnung Nr. 22-0517   Datum: 28.02.2022",
            "",
            "Fahrzeug: BMW M3 (E30), Baujahr 1988",
            "FIN: WBSAK0309J2195427",
            "Kilometerstand: 187'450 km",
            "Zahnriemen und Wasserpumpe ersetzt, Ventile eingestellt     CHF 4'380.00",
            "Fahrwerk überholt, neue Dämpfer                              CHF 2'540.00",
            "Gesamtbetrag                                                  CHF 6'920.00",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "WBSAK0309J2195427", "marke": "BMW",
                 "modell": "M3", "baujahr": 1988, "datum": "2022-02-28",
                 "kilometerstand": 187450, "einheit": "km", "betrag": 6920.00, "waehrung": "CHF",
                 "aussteller": "Motorsport Technik Gerber GmbH"},
    },
]

# Was die Zusammenführung erkennen soll
ERWARTET_AKTEN = {
    "zuordnung": {d["id"]: d["fahrzeug"] for d in DOKUMENTE},
    "duplikate": [["A1_rechnung_1998", "A4_rechnung_1998_kopie"]],
    "km_konflikte": [["B1_zertifikat_2015", "B3_rechnung_2016"]],
}

# ---------------------------------------------------------------------------------------
# Zurückgehaltener Testsatz: erst geschrieben, nachdem Regeln, Prompt und Prüflogik
# feststanden, und danach nicht mehr zum Nachjustieren verwendet. Andere Fahrzeuge,
# andere Layouts, Französisch und Italienisch, Leerzeichen als Tausendertrennung,
# ein Beleg ganz ohne Fahrgestellnummer.
# ---------------------------------------------------------------------------------------

TEST_FAHRZEUGE = {
    "E": {"marke": "Ferrari", "modell": "308 GTB", "baujahr": 1978, "fgnr": "F106AB24567"},
    "F": {"marke": "Alfa Romeo", "modell": "Giulia Sprint GT", "baujahr": 1965, "fgnr": "AR601234"},
    "G": {"marke": "Volkswagen", "modell": "Käfer 1200", "baujahr": 1963, "fgnr": "5712345"},
}

TESTDOKUMENTE = [
    {
        "id": "E1_fattura_2009", "fahrzeug": "E", "scan": False,
        "zeilen": [
            "Rosso Corsa Service SA",
            "Via Cantonale 22, 6900 Lugano",
            "FATTURA / RECHNUNG 2009-044",
            "Lugano, 12 marzo 2009",
            "Vettura: Ferrari 308 GTB (1978)",
            "Telaio / Fahrgestell: F106AB 24567",
            "Km: 38'900",
            "Revisione cinghie distribuzione, Zahnriemenwechsel     Fr. 6'950.00",
            "Carburatori Weber revisionati                          Fr. 4'720.00",
            "IVA 7.6 %                                              Fr.   810.00",
            "Totale / Total                                         Fr. 12'480.00",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "F106AB24567", "marke": "Ferrari",
                 "modell": "308 GTB", "baujahr": 1978, "datum": "2009-03-12",
                 "kilometerstand": 38900, "einheit": "km", "betrag": 12480.0, "waehrung": "CHF",
                 "aussteller": "Rosso Corsa Service SA"},
    },
    {
        "id": "E2_certificat_2010", "fahrzeug": "E", "scan": False,
        "zeilen": [
            "Expertises Automobiles Romandes Sàrl",
            "CERTIFICAT D'AUTHENTICITÉ",
            "",
            "Marque : Ferrari",
            "Modèle : 308 GTB Vetroresina",
            "Année de construction : 1978",
            "Numéro de châssis : F106AB24567",
            "Kilométrage relevé : 41 200 km",
            "",
            "Genève, le 4 novembre 2010",
        ],
        "wahr": {"dokumenttyp": "zertifikat", "fahrgestellnummer": "F106AB24567", "marke": "Ferrari",
                 "modell": "308 GTB Vetroresina", "baujahr": 1978, "datum": "2010-11-04",
                 "kilometerstand": 41200, "einheit": "km", "betrag": None, "waehrung": None,
                 "aussteller": "Expertises Automobiles Romandes Sàrl"},
    },
    {
        "id": "F1_kaufvertrag_2021", "fahrzeug": "F", "scan": False,
        "zeilen": [
            "Kaufvertrag zwischen Privatpersonen",
            "Verkäuferin: Sandra Frei, Wädenswil",
            "Käufer: Daniel Roth, Schaffhausen",
            "Fahrzeug: Alfa Romeo Giulia Sprint GT, Jg. 1965",
            "Fahrgestellnummer: AR 601234",
            "Laufleistung: ca. 74 000 km (Angabe der Verkäuferin)",
            "Preis: CHF 58 500.00, bar bezahlt",
            "Wädenswil, den 16.05.2021",
        ],
        "wahr": {"dokumenttyp": "kaufvertrag", "fahrgestellnummer": "AR601234", "marke": "Alfa Romeo",
                 "modell": "Giulia Sprint GT", "baujahr": 1965, "datum": "2021-05-16",
                 "kilometerstand": 74000, "einheit": "km", "betrag": 58500.0, "waehrung": "CHF",
                 "aussteller": "Sandra Frei"},
    },
    {
        "id": "F2_serviceheft_2023", "fahrzeug": "F", "scan": True,
        "zeilen": [
            "WARTUNGSNACHWEIS",
            "Alfa Romeo Giulia Sprint GT",
            "Fahrgestell AR601234",
            "Service am 02.06.2023 bei km 76.120",
            "Ölwechsel, Ventilspiel, Zündung eingestellt",
            "Garage Bellavista GmbH, Schaffhausen",
        ],
        "wahr": {"dokumenttyp": "serviceheft", "fahrgestellnummer": "AR601234", "marke": "Alfa Romeo",
                 "modell": "Giulia Sprint GT", "baujahr": None, "datum": "2023-06-02",
                 "kilometerstand": 76120, "einheit": "km", "betrag": None, "waehrung": None,
                 "aussteller": "Garage Bellavista GmbH"},
    },
    {
        "id": "G1_rechnung_1979", "fahrzeug": "G", "scan": False,
        "zeilen": [
            "Kfz-Meisterbetrieb Hans Brenner",
            "Reutlingen",
            "Rechnung vom 21.09.1979",
            "VW Käfer 1200, Baujahr 1963",
            "Fahrgestell-Nr. 5 712 345",
            "km 121 450",
            "Motor überholt, Kupplung erneuert      DM 268,00",
            "MwSt 12 %                             DM  32,16",
            "Endbetrag                             DM 300,16",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": "5712345", "marke": "Volkswagen",
                 "modell": "Käfer 1200", "baujahr": 1963, "datum": "1979-09-21",
                 "kilometerstand": 121450, "einheit": "km", "betrag": 300.16, "waehrung": "DM",
                 "aussteller": "Kfz-Meisterbetrieb Hans Brenner"},
    },
    {
        # keine Fahrgestellnummer, nur Kennzeichen: darf NICHT automatisch zugeordnet werden
        "id": "G2_quittung_1985", "fahrzeug": None, "scan": False,
        "zeilen": [
            "Quittung",
            "Reifen Hug, Esslingen",
            "Für: VW Käfer, Kennzeichen ES-K 123",
            "4 Reifen 155 SR 15 montiert und gewuchtet",
            "Betrag: DM 412,00 erhalten",
            "Esslingen, 30.04.1985",
        ],
        "wahr": {"dokumenttyp": "rechnung", "fahrgestellnummer": None, "marke": "Volkswagen",
                 "modell": "Käfer", "baujahr": None, "datum": "1985-04-30",
                 "kilometerstand": None, "einheit": None, "betrag": 412.0, "waehrung": "DM",
                 "aussteller": "Reifen Hug"},
    },
]

ERWARTET_TEST = {
    "zuordnung": {d["id"]: d["fahrzeug"] for d in TESTDOKUMENTE},
    "duplikate": [],
    "km_konflikte": [],
}

SAETZE = {
    "entwicklung": (DOKUMENTE, ERWARTET_AKTEN, FAHRZEUGE),
    "test": (TESTDOKUMENTE, ERWARTET_TEST, TEST_FAHRZEUGE),
}

VERMERK = "MUSTER - fiktive Testdaten"


def _pdf(pfad: Path, zeilen: list[str]) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(pfad), pagesize=A4)
    breite, hoehe = A4
    c.setFont("Helvetica", 7)
    c.setFillGray(0.45)
    c.drawRightString(breite - 40, hoehe - 30, VERMERK)
    c.setFillGray(0)
    y = hoehe - 70
    for i, z in enumerate(zeilen):
        erstes = z.split(" ")[0]
        fett = i == 0 or (erstes.isupper() and len(erstes) >= 6)
        c.setFont("Courier-Bold" if fett else "Courier", 10)
        c.drawString(50, y, z)
        y -= 15
    c.save()


def _scan(pdf: Path, ziel_png: Path, seed: int) -> None:
    """Rendert das PDF als leicht schiefes, verrauschtes Graustufenbild (wie ein Scan)."""
    import fitz
    from PIL import Image, ImageFilter

    rnd = random.Random(seed)
    seite = fitz.open(pdf)[0]
    pix = seite.get_pixmap(dpi=200, colorspace=fitz.csGRAY)
    bild = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    bild = bild.rotate(rnd.uniform(-1.2, 1.2), expand=False, fillcolor=255)
    px = bild.load()
    for _ in range(int(bild.width * bild.height * 0.002)):
        x, y = rnd.randrange(bild.width), rnd.randrange(bild.height)
        px[x, y] = rnd.choice((0, 90, 180))
    bild = bild.filter(ImageFilter.GaussianBlur(0.6))
    bild.save(ziel_png)


def erzeugen(ordner: Path, satz: str = "entwicklung") -> Path:
    """Schreibt die Dokumente eines Satzes nach <ordner>/dokumente und die Referenzwerte
    nach <ordner>/referenz.json."""
    dokumente, erwartet, fahrzeuge = SAETZE[satz]
    dok = ordner / "dokumente"
    dok.mkdir(parents=True, exist_ok=True)
    for alt in dok.glob("*"):
        alt.unlink()
    for i, d in enumerate(dokumente):
        pdf = dok / f"{d['id']}.pdf"
        _pdf(pdf, d["zeilen"])
        if d["scan"]:
            _scan(pdf, dok / f"{d['id']}.png", seed=i)
            pdf.unlink()  # nur das Bild behalten: keine Textebene vorhanden
    referenz = {
        "hinweis": "Fiktive Testdaten. Werte so, wie sie im jeweiligen Dokument stehen.",
        "satz": satz,
        "dokumente": {d["id"]: d["wahr"] for d in dokumente},
        "akten": erwartet,
        "fahrzeuge": fahrzeuge,
    }
    pfad = ordner / "referenz.json"
    pfad.write_text(json.dumps(referenz, ensure_ascii=False, indent=2), encoding="utf-8")
    return pfad
