# Auswertung: regel

Modell: `regex`  
Geprüfte Felder: 132

## Kernzahlen

| Kennzahl | Wert |
|---|---|
| Trefferquote gesamt | 88 % |
| Automatisch übernommen | 100 Felder |
| davon falsch (stille Fehler) | 5 (5 %) |
| In der Prüfschleife | 32 Felder (24 %) |
| Fehler insgesamt / davon von der Prüfschleife abgefangen | 16 / 11 |
| Zuordnung Dokument → Fahrzeug | 10/12 |
| Duplikate erkannt | 1/1 (Fehlalarme: 0) |
| Kilometer-Konflikte erkannt | 1/1 (Fehlalarme: 0) |

## Trefferquote je Feld

| Feld | Trefferquote |
|---|---|
| dokumenttyp | 100 % |
| fahrgestellnummer | 83 % |
| marke | 100 % |
| modell | 83 % |
| baujahr | 83 % |
| datum | 100 % |
| kilometerstand | 100 % |
| einheit | 100 % |
| betrag | 75 % |
| waehrung | 75 % |
| aussteller | 67 % |

## Kalibrierung der Konfidenz

Eine gut kalibrierte Konfidenz von 0.9 sollte in rund 90 % der Fälle richtig liegen.

| Konfidenz | Anzahl | Trefferquote |
|---|---|---|
| 0.00–0.50 | 3 | 33 % |
| 0.50–0.75 | 21 | 95 % |
| 0.75–0.90 | 108 | 88 % |
| 0.90–1.00 | 0 | – |

## Alle Fehler

| Dokument | Feld | Ergebnis | Referenz | in Prüfschleife |
|---|---|---|---|---|
| A1_rechnung_1998 | betrag | None | 3480.5 | ja |
| A1_rechnung_1998 | waehrung | None | CHF | ja |
| A4_rechnung_1998_kopie | baujahr | None | 1972 | **nein** |
| A4_rechnung_1998_kopie | aussteller | KOPIE | Garage Lindenhof AG | **nein** |
| B1_zertifikat_2015 | modell | None | 280 SL | ja |
| B1_zertifikat_2015 | aussteller | Klassik | Klassik-Expertise Huber GmbH | **nein** |
| B3_rechnung_2016 | aussteller | Oldtimer | Oldtimer-Werkstatt Ammann AG | **nein** |
| C1_invoice_2011 | baujahr | None | 1965 | **nein** |
| C1_invoice_2011 | betrag | None | 18450.0 | ja |
| C1_invoice_2011 | waehrung | None | GBP | ja |
| C2_kaufvertrag_2018 | fahrgestellnummer | NUMMER | 1E10123 | ja |
| C3_zertifikat_2012 | fahrgestellnummer | NUMBER | 1E10123 | ja |
| C3_zertifikat_2012 | modell | None | E-Type Series 1 4.2 Roadster | ja |
| D1_serviceheft_2001 | aussteller | None | Garage Seefeld AG | ja |
| D2_rechnung_2022 | betrag | None | 6920.0 | ja |
| D2_rechnung_2022 | waehrung | None | CHF | ja |
