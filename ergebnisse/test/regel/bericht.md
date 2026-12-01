# Auswertung: regel

Modell: `regex`  
Geprüfte Felder: 66

## Kernzahlen

| Kennzahl | Wert |
|---|---|
| Trefferquote gesamt | 52 % |
| Automatisch übernommen | 40 Felder |
| davon falsch (stille Fehler) | 14 (35 %) |
| In der Prüfschleife | 26 Felder (39 %) |
| Fehler insgesamt / davon von der Prüfschleife abgefangen | 32 / 18 |
| Zuordnung Dokument → Fahrzeug | 5/6 |
| Duplikate erkannt | 0/0 (Fehlalarme: 0) |
| Kilometer-Konflikte erkannt | 0/0 (Fehlalarme: 0) |

## Trefferquote je Feld

| Feld | Trefferquote |
|---|---|
| dokumenttyp | 83 % |
| fahrgestellnummer | 83 % |
| marke | 100 % |
| modell | 83 % |
| baujahr | 50 % |
| datum | 67 % |
| kilometerstand | 17 % |
| einheit | 17 % |
| betrag | 33 % |
| waehrung | 33 % |
| aussteller | 0 % |

## Kalibrierung der Konfidenz

Eine gut kalibrierte Konfidenz von 0.9 sollte in rund 90 % der Fälle richtig liegen.

| Konfidenz | Anzahl | Trefferquote |
|---|---|---|
| 0.00–0.50 | 0 | – |
| 0.50–0.75 | 11 | 73 % |
| 0.75–0.90 | 55 | 47 % |
| 0.90–1.00 | 0 | – |

## Alle Fehler

| Dokument | Feld | Ergebnis | Referenz | in Prüfschleife |
|---|---|---|---|---|
| E1_fattura_2009 | dokumenttyp | serviceheft | rechnung | **nein** |
| E1_fattura_2009 | baujahr | None | 1978 | **nein** |
| E1_fattura_2009 | datum | None | 2009-03-12 | ja |
| E1_fattura_2009 | kilometerstand | None | 38900 | ja |
| E1_fattura_2009 | einheit | None | km | **nein** |
| E1_fattura_2009 | betrag | None | 12480.0 | **nein** |
| E1_fattura_2009 | waehrung | None | CHF | **nein** |
| E1_fattura_2009 | aussteller | None | Rosso Corsa Service SA | ja |
| E2_certificat_2010 | fahrgestellnummer | None | F106AB24567 | ja |
| E2_certificat_2010 | modell | None | 308 GTB Vetroresina | ja |
| E2_certificat_2010 | baujahr | None | 1978 | **nein** |
| E2_certificat_2010 | datum | None | 2010-11-04 | ja |
| E2_certificat_2010 | kilometerstand | None | 41200 | **nein** |
| E2_certificat_2010 | einheit | None | km | **nein** |
| E2_certificat_2010 | aussteller | None | Expertises Automobiles Romandes Sàrl | ja |
| F1_kaufvertrag_2021 | baujahr | None | 1965 | **nein** |
| F1_kaufvertrag_2021 | kilometerstand | None | 74000 | **nein** |
| F1_kaufvertrag_2021 | einheit | None | km | **nein** |
| F1_kaufvertrag_2021 | betrag | None | 58500.0 | ja |
| F1_kaufvertrag_2021 | waehrung | None | CHF | ja |
| F1_kaufvertrag_2021 | aussteller | None | Sandra Frei | ja |
| F2_serviceheft_2023 | kilometerstand | None | 76120 | ja |
| F2_serviceheft_2023 | einheit | None | km | ja |
| F2_serviceheft_2023 | aussteller | None | Garage Bellavista GmbH | ja |
| G1_rechnung_1979 | kilometerstand | None | 121450 | **nein** |
| G1_rechnung_1979 | einheit | None | km | **nein** |
| G1_rechnung_1979 | betrag | None | 300.16 | ja |
| G1_rechnung_1979 | waehrung | None | DM | ja |
| G1_rechnung_1979 | aussteller | Kfz | Kfz-Meisterbetrieb Hans Brenner | **nein** |
| G2_quittung_1985 | betrag | None | 412.0 | ja |
| G2_quittung_1985 | waehrung | None | DM | ja |
| G2_quittung_1985 | aussteller | None | Reifen Hug | ja |
