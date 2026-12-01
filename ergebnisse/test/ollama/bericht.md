# Auswertung: wiedergabe:ollama

Modell: `qwen2.5:7b`  
Geprüfte Felder: 66

## Kernzahlen

| Kennzahl | Wert |
|---|---|
| Trefferquote gesamt | 94 % |
| Automatisch übernommen | 49 Felder |
| davon falsch (stille Fehler) | 0 (0 %) |
| In der Prüfschleife | 17 Felder (26 %) |
| Fehler insgesamt / davon von der Prüfschleife abgefangen | 4 / 4 |
| Zuordnung Dokument → Fahrzeug | 6/6 |
| Duplikate erkannt | 0/0 (Fehlalarme: 0) |
| Kilometer-Konflikte erkannt | 0/0 (Fehlalarme: 0) |

## Trefferquote je Feld

| Feld | Trefferquote |
|---|---|
| dokumenttyp | 83 % |
| fahrgestellnummer | 100 % |
| marke | 100 % |
| modell | 100 % |
| baujahr | 100 % |
| datum | 100 % |
| kilometerstand | 100 % |
| einheit | 100 % |
| betrag | 100 % |
| waehrung | 100 % |
| aussteller | 50 % |

## Kalibrierung der Konfidenz

Eine gut kalibrierte Konfidenz von 0.9 sollte in rund 90 % der Fälle richtig liegen.

| Konfidenz | Anzahl | Trefferquote |
|---|---|---|
| 0.00–0.50 | 7 | 57 % |
| 0.50–0.75 | 9 | 100 % |
| 0.75–0.90 | 3 | 67 % |
| 0.90–1.00 | 47 | 100 % |

## Alle Fehler

| Dokument | Feld | Ergebnis | Referenz | in Prüfschleife |
|---|---|---|---|---|
| E2_certificat_2010 | aussteller | None | Expertises Automobiles Romandes Sàrl | ja |
| F1_kaufvertrag_2021 | aussteller | None | Sandra Frei | ja |
| G2_quittung_1985 | dokumenttyp | None | rechnung | ja |
| G2_quittung_1985 | aussteller | None | Reifen Hug | ja |
