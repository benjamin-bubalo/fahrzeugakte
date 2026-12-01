# Auswertung: wiedergabe:ollama

Modell: `qwen2.5:7b`  
Geprüfte Felder: 132

## Kernzahlen

| Kennzahl | Wert |
|---|---|
| Trefferquote gesamt | 98 % |
| Automatisch übernommen | 119 Felder |
| davon falsch (stille Fehler) | 0 (0 %) |
| In der Prüfschleife | 13 Felder (10 %) |
| Fehler insgesamt / davon von der Prüfschleife abgefangen | 2 / 2 |
| Zuordnung Dokument → Fahrzeug | 12/12 |
| Duplikate erkannt | 1/1 (Fehlalarme: 0) |
| Kilometer-Konflikte erkannt | 1/1 (Fehlalarme: 0) |

## Trefferquote je Feld

| Feld | Trefferquote |
|---|---|
| dokumenttyp | 100 % |
| fahrgestellnummer | 100 % |
| marke | 100 % |
| modell | 100 % |
| baujahr | 100 % |
| datum | 100 % |
| kilometerstand | 100 % |
| einheit | 100 % |
| betrag | 100 % |
| waehrung | 100 % |
| aussteller | 83 % |

## Kalibrierung der Konfidenz

Eine gut kalibrierte Konfidenz von 0.9 sollte in rund 90 % der Fälle richtig liegen.

| Konfidenz | Anzahl | Trefferquote |
|---|---|---|
| 0.00–0.50 | 5 | 60 % |
| 0.50–0.75 | 8 | 100 % |
| 0.75–0.90 | 6 | 100 % |
| 0.90–1.00 | 113 | 100 % |

## Alle Fehler

| Dokument | Feld | Ergebnis | Referenz | in Prüfschleife |
|---|---|---|---|---|
| A3_kaufvertrag_2019 | aussteller | None | Thomas Keller | ja |
| C2_kaufvertrag_2018 | aussteller | None | Classic Cars Lüthi GmbH | ja |
