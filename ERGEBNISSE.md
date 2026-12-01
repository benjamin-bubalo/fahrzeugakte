# Ergebnisse aller Läufe

Automatisch erzeugt mit `python -m fahrzeugakte vergleich` aus `ergebnisse/*/*/kennzahlen.json`.

| Satz | Backend | Trefferquote | Auto übernommen | stille Fehler | Prüfschleife | Zuordnung | Duplikate | km-Konflikte |
|---|---|---|---|---|---|---|---|---|
| entwicklung | ollama | 98% | 119 | 0 (0%) | 13 | 12/12 | 1/1 | 1/1 |
| entwicklung | regel | 88% | 100 | 5 (5%) | 32 | 10/12 | 1/1 | 1/1 |
| test | ollama | 94% | 49 | 0 (0%) | 17 | 6/6 | 0/0 | 0/0 |
| test | regel | 52% | 40 | 14 (35%) | 26 | 5/6 | 0/0 | 0/0 |
