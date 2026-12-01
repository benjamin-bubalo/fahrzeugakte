import math
import random
from datetime import date

import pytest

from fahrzeugakte.preis import markt
from fahrzeugakte.preis.backtest import rollierend
from fahrzeugakte.preis.bereinigen import Verkauf, bereinigen, lesen, modell_schluessel
from fahrzeugakte.preis.betrieb import psi, version_id
from fahrzeugakte.preis.modell import conformal_q, merkmale_aus, trainieren, vorverkaeufe


def roh(**k):
    z = {"quelle": "Rheinland Classic Auktionen (Köln)", "datum": "2022-06-01", "los": "L1", "marke": "Porsche",
         "modell": "911 T 2.4 Coupé", "baujahr": "1972", "fahrgestellnummer": "9112001000", "kilometer": "100000",
         "zustand": "2", "matching_numbers": "ja", "dokumentation": "0.5", "ergebnis": "verkauft",
         "preis": "100000", "waehrung": "EUR"}
    z.update(k)
    return z


def test_bereinigung_waehrung_aufgeld_duplikat_und_filter():
    daten = [roh(), roh(fahrgestellnummer="911 200 1000"),  # Duplikat in anderer Schreibweise
             roh(ergebnis="nicht verkauft", preis=""), roh(quelle="Garage Klassik Huber (Händler)", ergebnis="angebot")]
    verkaeufe, stat = bereinigen(daten)
    assert len(verkaeufe) == 1 and stat["duplikate"] == 1 and stat["nicht_verkauft"] == 1 and stat["angebote"] == 1
    # 100'000 EUR Zuschlag, Kurs 2022 = 1.00, Aufgeld 17 % -> 117'000 CHF
    assert verkaeufe[0].preis_chf == pytest.approx(117_000)


def test_fgnr_mit_O_findet_wiederverkauf():
    verkaeufe, _ = bereinigen([roh(), roh(datum="2025-03-01", fahrgestellnummer="9112OO1000", preis="120000")])
    assert len({v.fahrzeug for v in verkaeufe}) == 1


def test_modellzuordnung_aus_freitext():
    assert modell_schluessel("Mercedes-Benz", "280 SL (Baureihe W113)") == "mb_280sl"
    assert modell_schluessel("VW", "Käfer") == "vw_kaefer"
    assert modell_schluessel("Lancia", "Fulvia") is None


def _v(i, fz, d, preis, modell="porsche_911t"):
    return Verkauf(i, d, modell, fz, preis, 2, True, 0.5, 100_000, 1972, "x")


def test_vorverkauf_nur_aus_der_vergangenheit():
    verkaeufe = [_v(i, f"F{i}", date(2018, 1, 1 + i), 100_000 + i * 1000) for i in range(5)]
    verkaeufe += [_v(20 + i, f"G{i}", date(2022, 1, 1 + i), 110_000 + i * 1000) for i in range(5)]
    verkaeufe += [_v(10, "X", date(2018, 6, 1), 150_000), _v(11, "X", date(2022, 6, 1), 160_000)]
    ok = vorverkaeufe(verkaeufe, leck=False)
    leck = vorverkaeufe(verkaeufe, leck=True)
    assert not ok[10].vorhanden and ok[11].vorhanden and ok[11].datum == date(2018, 6, 1)
    assert leck[10].vorhanden and leck[10].datum == date(2022, 6, 1)  # der Fehler: Information aus der Zukunft


def test_conformal_abdeckung_auf_zufallsdaten():
    rnd = random.Random(3)
    kal = [rnd.gauss(0, 0.15) for _ in range(400)]
    q = conformal_q(kal)
    neu = [rnd.gauss(0, 0.15) for _ in range(4000)]
    assert 0.77 < sum(abs(x) <= q for x in neu) / len(neu) < 0.83


def test_psi():
    assert psi([1, 2, 3] * 30, [1, 2, 3] * 30) == pytest.approx(0)
    assert psi([1, 2, 3] * 30, [3] * 60 + [1] * 10) > 0.25


def test_version_aendert_sich_mit_den_daten():
    a = [_v(1, "A", date(2020, 1, 1), 100_000)]
    b = [_v(1, "A", date(2020, 1, 1), 100_001)]
    assert version_id(a, date(2026, 1, 1)) == version_id(list(a), date(2026, 1, 1))
    assert version_id(a, date(2026, 1, 1)) != version_id(b, date(2026, 1, 1))


@pytest.fixture(scope="module")
def marktdaten(tmp_path_factory):
    pfad = markt.erzeugen(tmp_path_factory.mktemp("markt"))
    verkaeufe, _ = bereinigen(lesen(pfad))
    return verkaeufe


def test_backtest_trainiert_nie_mit_der_zukunft(marktdaten, monkeypatch):
    from fahrzeugakte.preis import backtest
    gesehen = []
    original = backtest.trainieren

    def spion(train, vv, mit_vorverkauf=True):
        gesehen.append(max(v.datum for v in train))
        return original(train, vv, mit_vorverkauf)

    monkeypatch.setattr(backtest, "trainieren", spion)
    rollierend(marktdaten, vorverkaeufe(marktdaten))
    # Monate mit Testverkäufen in derselben Reihenfolge wie im Backtest
    ende = max(v.datum for v in marktdaten)
    monate = [m for m in backtest.monate(backtest.AUFWAERMEN_AB, ende)
              if any(v.datum.year == m.year and v.datum.month == m.month for v in marktdaten)]
    assert len(monate) == len(gesehen) > 30
    for monat, juengstes_training in zip(monate, gesehen):
        assert juengstes_training < monat


def test_modell_schlaegt_basislinie(marktdaten):
    prognosen = rollierend(marktdaten, vorverkaeufe(marktdaten))
    modell = sorted(abs(p.fehler) for p in prognosen)[len(prognosen) // 2]
    basis = sorted(abs(p.basislinie / p.ist - 1) for p in prognosen if p.basislinie)
    assert modell < basis[len(basis) // 2]
