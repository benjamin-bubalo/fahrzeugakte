# HICON-PRICE im Kleinen: Bewertung mit Evidenz

Fiktive Marktdaten. Die Zahlen zeigen die Methode, nicht die Genauigkeit am echten Markt.

Modellversion `20261030-7cd11b240d` · Fahrzeugakten aus `ergebnisse/entwicklung/ollama`

## 1. Datenbereinigung

| Schritt | Anzahl |
|---|---|
| Roh-Einträge | 903 |
| unverkaufte Lose (entfernt) | 103 |
| Händler-Angebote (kein Transaktionspreis, getrennt) | 195 |
| doppelt erfasste Lose (entfernt) | 38 |
| **Verkäufe für das Modell** | **567** |
| verschiedene Fahrzeuge / davon Wiederverkäufe | 426 / 141 |

Gegen die verborgene Wahrheit gemessen: Duplikate 38/38 erkannt (Fehlalarme: 0); Wiederverkaufs-Paare 158 richtig, 0 falsch zusammengelegt, 0 verpasst.

## 2. Backtest

Monat für Monat ab 2023: trainiert nur mit Verkäufen *vor* dem jeweiligen Monat, dann jeder Verkauf des Monats bewertet. Abweichung = |Bewertung / tatsächlicher Preis − 1|.

| Variante | Median-Abweichung | mittlere Abw. | innerhalb ±10 % | Verzerrung |
|---|---|---|---|---|
| Basislinie: Median desselben Modells, letzte 12 Monate | 27.2 % | – | – | – |
| **Hauptmodell** (zeitlich sauber, mit Vorverkauf) | 14.2 % | 16.3 % | 40 % | +0.5 % |
| ohne Vorverkaufs-Merkmal | 15.1 % | 16.9 % | 41 % | -0.2 % |
| ⚠ Leck: Vorverkauf aus der Zukunft | 13.4 % | 16.7 % | 40 % | +1.4 % |
| ⚠ Leck: zufällige statt zeitliche Aufteilung | 11.8 % | 14.5 % | 42 % | +0.2 % |

Bewertete Verkäufe: 209. Die beiden Leck-Varianten sehen besser aus als das Hauptmodell – genau deshalb sind sie gefährlich: Diese Genauigkeit gibt es im Betrieb nicht.

### Kalibrierung der Unsicherheit

Ziel: Der tatsächliche Preis liegt in 80 % der Fälle im intern ausgewiesenen Bereich. Der Bereich wird nur aus Fehlern der vorangegangenen 12 Monate bestimmt.

| Jahr | Verkäufe | Median-Abw. | Verzerrung | Abdeckung (Ziel 80 %) |
|---|---|---|---|---|
| 2023 | 58 | 17.1 % | +3.9 % | 88 % |
| 2024 | 61 | 15.6 % | -0.2 % | 80 % |
| 2025 | 44 | 11.9 % | +2.1 % | 89 % |
| 2026 | 46 | 8.6 % | -0.8 % | 74 % |
| **gesamt** | 209 | 14.2 % | +0.5 % | 83 % (mittlere Breite ±31 %) |

### Je Modell

| Modell | Verkäufe | Median-Abw. | Basislinie |
|---|---|---|---|
| alfa_giulia | 38 | 12.3 % | 21.7 % |
| bmw_m3e30 | 36 | 12.6 % | 27.3 % |
| ferrari_308gtb | 29 | 12.8 % | 37.4 % |
| jaguar_etype | 22 | 17.5 % | 31.6 % |
| mb_280sl | 32 | 12.9 % | 28.2 % |
| porsche_911t | 30 | 15.7 % | 24.3 % |
| vw_kaefer | 22 | 14.7 % | 24.3 % |

## 3. Was das Modell gelernt hat

| Merkmal | Effekt auf den Preis |
|---|---|
| Zustandsnote 1 statt 2 | +35 % |
| Zustandsnote 3 statt 2 | -29 % |
| Zustandsnote 4 statt 2 | -57 % |
| matching numbers | +10 % |
| Dokumentation 1.0 statt 0.0 | +18 % |
| doppelte Laufleistung | -5 % |
| Vorverkauf 10 % über Segment | +1.7 % |

Vollständige Modellkarte: `ergebnisse/preis/modelle/20261030-7cd11b240d/modellkarte.json`

## 4. Bewertungen der Fahrzeuge aus den Akten

### Porsche 911 T 2.4 Coupé, Baujahr 1972

Fahrgestellnummer `9112100456` · Stichtag 2026-11-15

**HICON-PRICE: CHF 149'103**

Marktniveau Referenzfahrzeug (Zustand 2, typische Laufleistung): CHF 153'458  
Interne Unsicherheit (80 %): CHF 115'233 – CHF 192'929

| Faktor | Effekt |
|---|---|
| Dokumentation 0.44 (Referenz 0.50) | -1.0 % |
| Laufleistung 112'000 km (typisch 110'000) | -0.1 % |
| früherer Verkauf dieses Fahrzeugs | -1.7 % |

Früherer Verkauf: 2019-09-03, CHF 128'000 (Kaufvertrag A3_kaufvertrag_2019 (Evidenz C)), +3.4 % gegenüber dem damaligen Segment-Median.

Dokumentation: 3 Beleg(e) (1.75 Punkte), 0 Konflikt(e) → 0.44  
Zustand/matching: Besichtigung 10.11.2026 (fiktiv)

Vergleichsverkäufe (Preis auf den Stichtag fortgeschrieben):

| Datum | Quelle | Preis | auf Stichtag | Zustand | km | matching |
|---|---|---|---|---|---|---|
| 2025-11-12 | Auktionshaus Seeblick (Zürich) | CHF 147'700 | CHF 151'108 | 2 | 91'708 | ja |
| 2026-05-18 | Auktionshaus Seeblick (Zürich) | CHF 113'600 | CHF 114'882 | 3 | 122'642 | nein |
| 2025-08-01 | Marston Auctions (Coventry) | CHF 163'226 | CHF 168'062 | 1 | 79'880 | nein |
| 2025-08-08 | Auktionshaus Seeblick (Zürich) | CHF 100'800 | CHF 103'741 | 3 | 170'598 | nein |
| 2024-11-26 | Rheinland Classic Auktionen (Köln) | CHF 105'259 | CHF 110'148 | 3 | 115'313 | nein |

Vorbehalte:

- Laufleistung 112'000 km nur mit Evidenzgrad C belegt (A3_kaufvertrag_2019)
- matching numbers nicht belegt – ohne Aufschlag bewertet

### Mercedes-Benz 280 SL (Baureihe W113), Baujahr 1969

Fahrgestellnummer `11304412004567` · Stichtag 2026-11-15

**HICON-PRICE: CHF 120'386**

Marktniveau Referenzfahrzeug (Zustand 2, typische Laufleistung): CHF 109'151  
Interne Unsicherheit (80 %): CHF 93'039 – CHF 155'770

| Faktor | Effekt |
|---|---|
| matching numbers belegt | +9.8 % |
| Dokumentation 0.38 (Referenz 0.50) | -2.0 % |
| Laufleistung 141'900 km (typisch 120'000) | -1.3 % |
| früherer Verkauf dieses Fahrzeugs | +3.8 % |

Früherer Verkauf: 2017-05-20, CHF 130'300 (Marktdaten: Auktionshaus Seeblick (Zürich)), +42.1 % gegenüber dem damaligen Segment-Median.

Dokumentation: 3 Beleg(e) (2.50 Punkte), 1 Konflikt(e) → 0.38  
Zustand/matching: Besichtigung 10.11.2026; matching numbers laut Zertifikat B1_zertifikat_2015

Vergleichsverkäufe (Preis auf den Stichtag fortgeschrieben):

| Datum | Quelle | Preis | auf Stichtag | Zustand | km | matching |
|---|---|---|---|---|---|---|
| 2026-01-06 | Rheinland Classic Auktionen (Köln) | CHF 124'261 | CHF 120'237 | 2 | 152'283 | nein |
| 2026-02-16 | Auktionshaus Seeblick (Zürich) | CHF 154'100 | CHF 149'754 | 2 | 69'307 | ja |
| 2025-04-22 | Marston Auctions (Coventry) | CHF 94'050 | CHF 88'558 | 2 | 223'056 | ja |
| 2025-10-07 | Auktionshaus Seeblick (Zürich) | CHF 128'000 | CHF 122'675 | 2 | 78'032 | ja |
| 2025-06-23 | Alpen Classic Auctions (Gstaad) | CHF 126'224 | CHF 119'631 | 2 | 139'590 | nein |

Vorbehalte:

- Konflikt in der Akte: Kilometerstand sinkt von 143'500 km (2015-06-11) auf 141'900 km (2016-04-07): Tachotausch, Ablesefehler oder Manipulation? Beleg prüfen.

### Jaguar E-Type Series 1 4.2 Roadster, Baujahr 1965

Fahrgestellnummer `1E10123` · Stichtag 2026-11-15

**HICON-PRICE: CHF 207'979**

Marktniveau Referenzfahrzeug (Zustand 2, typische Laufleistung): CHF 141'195  
Interne Unsicherheit (80 %): CHF 160'735 – CHF 269'109

| Faktor | Effekt |
|---|---|
| Zustandsnote 1 | +34.6 % |
| matching numbers belegt | +9.8 % |
| Dokumentation 0.50 (Referenz 0.50) | +0.0 % |
| Laufleistung 99'103 km (typisch 95'000) | -0.3 % |

Dokumentation: 3 Beleg(e) (2.00 Punkte), 0 Konflikt(e) → 0.50  
Zustand/matching: Besichtigung 10.11.2026 (fiktiv), Concours-Zustand nach Restaurierung

Vergleichsverkäufe (Preis auf den Stichtag fortgeschrieben):

| Datum | Quelle | Preis | auf Stichtag | Zustand | km | matching |
|---|---|---|---|---|---|---|
| 2026-07-03 | Auktionshaus Seeblick (Zürich) | CHF 243'100 | CHF 237'625 | 1 | 100'418 | nein |
| 2026-02-17 | Auktionshaus Seeblick (Zürich) | CHF 164'500 | CHF 157'148 | 2 | 88'288 | ja |
| 2026-04-17 | Auktionshaus Seeblick (Zürich) | CHF 150'000 | CHF 144'729 | 2 | 128'304 | ja |
| 2025-01-22 | Marston Auctions (Coventry) | CHF 138'476 | CHF 123'841 | 2 | 79'015 | nein |
| 2025-03-03 | Alpen Classic Auctions (Gstaad) | CHF 127'792 | CHF 115'060 | 2 | 111'255 | nein |

Vorbehalte:

- Laufleistung 99'103 km nur mit Evidenzgrad C belegt (C2_kaufvertrag_2018)

### BMW M3 (E30), Baujahr 1988

Fahrgestellnummer `WBSAK0309J2195472` · Stichtag 2026-11-15

**HICON-PRICE: CHF 115'008**

Marktniveau Referenzfahrzeug (Zustand 2, typische Laufleistung): CHF 118'182  
Interne Unsicherheit (80 %): CHF 88'883 – CHF 148'812

| Faktor | Effekt |
|---|---|
| Dokumentation 0.38 (Referenz 0.50) | -2.0 % |
| Laufleistung 187'450 km (typisch 150'000) | -1.7 % |
| früherer Verkauf dieses Fahrzeugs | +1.0 % |

Früherer Verkauf: 2023-09-16, CHF 120'512 (Marktdaten: Alpen Classic Auctions (Gstaad)), +21.1 % gegenüber dem damaligen Segment-Median.

Dokumentation: 2 Beleg(e) (1.50 Punkte), 0 Konflikt(e) → 0.38  
Zustand/matching: Besichtigung 10.11.2026 (fiktiv)

Vergleichsverkäufe (Preis auf den Stichtag fortgeschrieben):

| Datum | Quelle | Preis | auf Stichtag | Zustand | km | matching |
|---|---|---|---|---|---|---|
| 2025-09-27 | Auktionshaus Seeblick (Zürich) | CHF 92'300 | CHF 95'300 | 2 | 185'021 | nein |
| 2025-06-16 | Marston Auctions (Coventry) | CHF 116'449 | CHF 121'195 | 2 | 118'946 | nein |
| 2025-12-24 | Marston Auctions (Coventry) | CHF 112'984 | CHF 115'866 | 2 | 253'904 | ja |
| 2026-01-17 | Alpen Classic Auctions (Gstaad) | CHF 185'696 | CHF 190'080 | 2 | 142'853 | ja |
| 2026-01-10 | Marston Auctions (Coventry) | CHF 130'127 | CHF 133'271 | 2 | 156'199 | ja |

Vorbehalte:

- matching numbers nicht belegt – ohne Aufschlag bewertet

## 5. Monitoring

Referenz: 2024-05-03 bis 2026-05-02 (99 Verkäufe)  
Aktuell: 2026-05-03 bis 2026-10-30 (25 Verkäufe)

| Signal | Wert |
|---|---|
| PSI Zustand | 1.259 |
| PSI Modellmix | 0.265 |
| PSI Laufleistung | 0.05 |
| Zustandsanteile Referenz → aktuell | {1: 0.18, 2: 0.44, 3: 0.27, 4: 0.1} → {1: 0.12, 2: 0.12, 3: 0.2, 4: 0.56} |
| Quote unverkaufter Lose | 16 % → 16 % |
| Median-Abweichung Referenz → aktuell | 12.6 % → 7.8 % |
| Verzerrung aktuell | +0.5 % |

Meldungen:

- ALARM: deutliche Verschiebung bei zustand (PSI 1.26)
- ALARM: deutliche Verschiebung bei segmentmix (PSI 0.26)
- Hinweis: nur 25 Verkäufe im aktuellen Fenster – der PSI ist bei kleinen Stichproben unsicher, einzelne Signale können Zufall sein
