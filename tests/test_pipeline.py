import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from fahrzeugakte import normalisieren as N
from fahrzeugakte.akte import akten_bilden
from fahrzeugakte.extrahieren import Ollama, json_aus_antwort
from fahrzeugakte.pruefen import pruefen
from fahrzeugakte.schema import Dokument, Zeile


def dok(*zeilen, ocr=False):
    return Dokument("t", "t.pdf", [Zeile(1, i, z, (0, 0, 0, 0)) for i, z in enumerate(zeilen, 1)], ocr=ocr)


# ------------------------------------------------------------ Normalisierung

@pytest.mark.parametrize("roh,soll", [
    ("CHF 3'480.50", 3480.50), ("DM 4.215,80", 4215.80), ("GBP 18,450.00", 18450.0),
    ("128'000.–", 128000.0), ("98.300", 98300.0), ("61,240 miles", 61240.0), ("ca. 112'000 km", 112000.0),
])
def test_zahlen(roh, soll):
    assert N.zahl(roh) == soll


@pytest.mark.parametrize("roh,soll", [
    ("14.03.1998", "1998-03-14"), ("3. September 2019", "2019-09-03"),
    ("18 August 2011", "2011-08-18"), ("March 5, 2012", "2012-03-05"), ("31.02.2020", None),
])
def test_datum(roh, soll):
    assert N.datum(roh) == soll


def test_fgnr_normalisierung_und_verwechslung():
    assert N.fgnr("113044-12-004567") == "11304412004567"
    assert N.fgnr_vergleich("113O4412004567") == N.fgnr_vergleich("11304412004567")
    assert any("I, O oder Q" in p for p in N.fgnr_probleme("WBSAK03O9J2195472", 1988))
    assert any("keine Ziffer" in p for p in N.fgnr_probleme("NUMMER", None))


def test_einheit_und_umrechnung():
    assert N.einheit("Meilen") == "mi" and N.einheit("km") == "km"
    assert N.in_km(61240, "mi") == 98556


# ------------------------------------------------------------ Prüfung einzelner Felder

def test_zitat_exakt_unscharf_und_erfunden():
    d = dok("Rechnung Nr. 1", "Fahrgestell-Nr.: 9112100456", "Total CHF 3'480.50")
    antwort = {"felder": {
        "fahrgestellnummer": {"wert": "9112100456", "zeile": 2, "zitat": "Fahrgestell-Nr.: 9112100456", "konfidenz": 0.95},
        "betrag": {"wert": 3480.5, "zeile": 3, "zitat": "Total CHF 3480.50", "konfidenz": 0.9},  # leicht abweichend
        "kilometerstand": {"wert": 84200, "zeile": 2, "zitat": "Km-Stand: 84'200", "konfidenz": 0.9},  # erfunden
    }}
    e = pruefen(d, antwort, "test")
    assert e.felder["fahrgestellnummer"].evidenz.beleg == "exakt" and not e.felder["fahrgestellnummer"].pruefen
    assert e.felder["betrag"].evidenz.beleg == "unscharf"
    km = e.felder["kilometerstand"]
    assert km.evidenz.beleg == "nein" and km.pruefen and km.evidenzgrad == "D"


def test_korrektes_zitat_aber_falscher_wert():
    d = dok("Kilometerstand: 97'650 km")
    e = pruefen(d, {"felder": {"kilometerstand": {"wert": 96750, "zeile": 1, "zitat": "Kilometerstand: 97'650 km", "konfidenz": 0.99}}}, "t")
    assert "Wert steht nicht in der belegten Zeile" in e.felder["kilometerstand"].probleme


def test_drittangabe_bekommt_evidenzgrad_c():
    d = dok("Kaufvertrag", "Kilometerstand: ca. 112'000 km laut Verkäufer")
    e = pruefen(d, {"felder": {
        "dokumenttyp": {"wert": "kaufvertrag", "zeile": 1, "zitat": "Kaufvertrag", "konfidenz": 0.9},
        "kilometerstand": {"wert": 112000, "zeile": 2, "zitat": "ca. 112'000 km laut Verkäufer", "konfidenz": 0.9}}}, "t")
    assert e.felder["kilometerstand"].evidenzgrad == "C"


# ------------------------------------------------------------ Zusammenführung

def _erg(id_, typ, fgnr, datum, km=None, betrag=None, marke="Mercedes-Benz"):
    zeilen = [typ, f"Fahrgestell {fgnr}", f"Datum {datum}", f"Kilometerstand {km} km", f"Total CHF {betrag}", marke]
    d = dok(*zeilen)
    d.id = id_
    f = {"dokumenttyp": {"wert": typ, "zeile": 1, "zitat": typ, "konfidenz": 0.9},
         "fahrgestellnummer": {"wert": fgnr, "zeile": 2, "zitat": fgnr, "konfidenz": 0.9},
         "datum": {"wert": datum, "zeile": 3, "zitat": datum, "konfidenz": 0.9},
         "marke": {"wert": marke, "zeile": 6, "zitat": marke, "konfidenz": 0.9}}
    if km:
        f["kilometerstand"] = {"wert": km, "zeile": 4, "zitat": f"Kilometerstand {km} km", "konfidenz": 0.9}
        f["einheit"] = {"wert": "km", "zeile": 4, "zitat": "km", "konfidenz": 0.9}
    if betrag:
        f["betrag"] = {"wert": betrag, "zeile": 5, "zitat": f"Total CHF {betrag}", "konfidenz": 0.9}
    return pruefen(d, {"felder": f}, "t")


def test_akte_verwechslung_duplikat_und_km_rueckgang():
    e = [
        _erg("z", "zertifikat", "11304412004567", "11.06.2015", km=143500),
        _erg("r1", "rechnung", "113O4412004567", "07.04.2016", km=141900, betrag=2494.8),
        _erg("r1_kopie", "rechnung", "11304412004567", "07.04.2016", km=141900, betrag=2494.8),
        _erg("tippfehler", "rechnung", "11304412004576", "01.01.2018", km=150000),
    ]
    akten = akten_bilden(e)
    assert len(akten["akten"]) == 1
    a = akten["akten"][0]
    assert a["duplikate"] == [["r1", "r1_kopie"]]
    assert any(k["typ"] == "km_rueckgang" for k in a["konflikte"])
    typen = {p["typ"] for p in a["pruefpunkte"]}
    assert {"fgnr_schreibweise", "fgnr_abweichung"} <= typen


# ------------------------------------------------------------ Modell-Backend (gegen einen Fake-Server)

def test_json_aus_antwort_mit_codeblock():
    assert json_aus_antwort('Hier:\n```json\n{"felder": {"marke": {"wert": "BMW"}}}\n```') == {"marke": {"wert": "BMW"}}


def test_ollama_backend_gegen_fake_server(monkeypatch, tmp_path):
    inhalt = json.dumps({"felder": {"marke": {"wert": "BMW", "zeile": 1, "zitat": "BMW M3", "konfidenz": 0.9}}})

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"message": {"content": inhalt}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("OLLAMA_URL", f"http://127.0.0.1:{srv.server_port}")
    b = Ollama(cache=tmp_path)
    antwort = b.extrahieren(dok("BMW M3 (E30)"))
    srv.shutdown()
    assert antwort["felder"]["marke"]["wert"] == "BMW"
    assert (tmp_path / "ollama" / "t.json").exists()  # Antwort für die Wiedergabe gespeichert


# ------------------------------------------------------------ Lehren aus dem ersten echten Modelllauf

class _Zaehler(Ollama):
    def __init__(self, antworten):
        self.cache, self.modell, self.antworten, self.aufrufe = None, "fake", list(antworten), 0

    def roh(self, dok, versuch=0):
        self.aufrufe += 1
        return self.antworten.pop(0)


def test_leeres_dokument_geht_nicht_ans_modell():
    b = _Zaehler([{"felder": {"aussteller": {"wert": "Meine Werkstatt AG"}}}])
    antwort = b.extrahieren(Dokument("leer", "leer.png", [], ocr=True))
    assert b.aufrufe == 0 and antwort["felder"] == {}


def test_unvollstaendige_antwort_wird_wiederholt_und_markiert():
    from fahrzeugakte.schema import FELDER
    voll = {"felder": {k: {"wert": None, "zeile": None, "zitat": "", "konfidenz": 0.5} for k in FELDER}}
    b = _Zaehler([{"felder": {"konfidenz": 1}}, voll])
    a = b.extrahieren(dok("Quittung"))
    assert b.aufrufe == 2 and a.get("wiederholt") and not a.get("unvollstaendig")
    b = _Zaehler([{"felder": {"konfidenz": 1}}, {"felder": {}}])
    a = b.extrahieren(dok("Quittung"))
    e = pruefen(dok("Quittung"), a, "t")
    assert a["unvollstaendig"] and all(f.pruefen for f in e.felder.values())


def test_ocr_cache_ohne_tesseract(tmp_path, monkeypatch):
    from fahrzeugakte import einlesen as E
    bild = tmp_path / "scan.png"
    bild.write_bytes(b"kein echtes bild")
    import hashlib
    sha = hashlib.sha256(bild.read_bytes()).hexdigest()
    (tmp_path / "ocr").mkdir()
    (tmp_path / "ocr" / f"{sha}.json").write_text(json.dumps(
        {"hinweis": "OCR", "zeilen": [{"seite": 1, "text": "Kilometerstand: 97'650 km", "bbox": [1, 2, 3, 4]}]}), encoding="utf-8")
    monkeypatch.setattr(E, "tesseract_verfuegbar", lambda: False)
    d = E.einlesen(bild, tmp_path / "ocr")
    assert d.zeilen[0].text.startswith("Kilometerstand") and "gespeichertes OCR" in d.ocr_hinweis


def test_null_felder_zaehlen_als_beantwortet():
    from fahrzeugakte.extrahieren import vollstaendig
    from fahrzeugakte.schema import FELDER
    antwort = {"felder": {k: ({"wert": "x"} if i < 3 else None) for i, k in enumerate(FELDER)}}
    assert vollstaendig(antwort)
    assert vollstaendig({"felder": {k: {"wert": "x"} for k in list(FELDER)[:7]}})  # Rest weggelassen
    assert not vollstaendig({"felder": {"konfidenz": 1}})
