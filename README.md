# Fahrzeugakte – von Belegen zu einer belegten Bewertung

Arbeitsprobe in zwei Teilen zu einer konkreten Frage: **Wie wird aus den Unterlagen eines
Sammlerfahrzeugs und den Marktdaten eine exakte, mit Evidenz hinterlegte Zahl?**

| | Teil 1: Dokumente zu Daten | Teil 2: Bewertung mit Evidenz |
|---|---|---|
| Eingabe | Rechnungen, Servicehefte, Kaufverträge, Zertifikate (PDF und Scans) | Auktionsergebnisse und Händlerangebote 2016–2026 |
| Kern | Sprachmodell extrahiert, Prüflogik verlangt für jeden Wert einen Beleg im Dokument | Bereinigung, zeitlich sauberer Backtest, Kalibrierung, Versionierung, Monitoring |
| Ergebnis | Fahrzeugakte mit Herkunft jeder Angabe, Prüfliste, Konflikten | eine Zahl je Fahrzeug, mit Beiträgen, Vergleichsverkäufen und Vorbehalten |

Die beiden Teile greifen ineinander: Teil 2 bewertet die Fahrzeugakten aus Teil 1. Belegte
Laufleistung, Evidenzgrade, Konflikte und frühere Kaufpreise aus Kaufverträgen fliessen in die
Bewertung ein.

Alle Dokumente und Marktdaten sind **fiktiv**. Firmen, Personen, Nummern und Preise sind erfunden.

```
Teil 1   PDF/Scan ─► Einlesen ─► Extraktion ─► Prüfung ─► Fahrzeugakte
                     (Text/OCR)  (Modell oder  (Beleg?     (Zuordnung, Duplikate,
                                  Regex)        plausibel?) km-Historie, Konflikte)
                                                                 │
Teil 2   Marktdaten ─► Bereinigung ─► Modell ─► Backtest ─► Bewertung der Akte ─► Monitoring
                       (CHF, Aufgeld,  (log-     (Monat für  (Zahl + Beiträge +
                        Duplikate,      linear)   Monat,      Vergleichsverkäufe +
                        Wiederverkäufe)           Kalibrierung) Vorbehalte)
```

## Ansehen ohne Installation

**Demo:** `docs/index.html` – eine einzige Datei, öffnet in jedem Browser, ohne Python und ohne
Sprachmodell. Darin: jedes Dokument mit markierten Belegstellen und Abgleich gegen die Referenz,
die Fahrzeugakten mit Kilometer-Historie, die Bewertungen mit Beiträgen und Vergleichsverkäufen,
Backtest, Kalibrierung und Monitoring. Über GitHub Pages ist sie als Link erreichbar
(Repository → Settings → Pages → „Deploy from a branch“, Branch `main`, Ordner `/docs`).

Auch der Code lässt sich ohne Modell nachvollziehen: Die Antworten des Sprachmodells liegen unter
`cache/` und werden mit `--backend wiedergabe:ollama` exakt wieder abgespielt.

## Schnellstart

Python 3.10 oder neuer (getestet unter Linux und Windows mit Python 3.15). Für Scans wird [Tesseract](https://tesseract-ocr.github.io/) mit den
Sprachpaketen `deu` und `eng` genutzt (optional – ohne Tesseract landen Scans in der Prüfschleife).

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m fahrzeugakte muster                 # fiktive Dokumente, Marktdaten, Bewertungsaufträge
python -m fahrzeugakte lauf --backend regel   # Teil 1 mit Regex-Baseline (ohne Modell)
python -m fahrzeugakte preis --akte regel     # Teil 2 auf den Akten aus Teil 1
python -m pytest -q                           # 33 Tests
```

Teil 1 mit einem lokalen Sprachmodell (die Daten verlassen den Rechner nicht):

```bash
ollama pull qwen2.5:7b
python -m fahrzeugakte lauf --backend ollama                 # Entwicklungssatz
python -m fahrzeugakte lauf --backend ollama --satz test     # zurückgehaltener Testsatz
python -m fahrzeugakte preis --akte ollama                   # Bewertung auf den Modell-Akten
python -m fahrzeugakte vergleich                             # schreibt ERGEBNISSE.md
python -m fahrzeugakte demo                                  # Demo-Seite mit den Modell-Ergebnissen neu erzeugen
```

Oder per API: `ANTHROPIC_API_KEY` und `ANTHROPIC_MODEL` bzw. `OPENAI_API_KEY` und `OPENAI_MODEL`
setzen und `--backend anthropic` / `--backend openai` wählen. Jede Modellantwort wird unter
`cache/` gespeichert; `--backend wiedergabe:ollama` wiederholt einen Lauf exakt ohne Modell.

---

## Teil 1: Dokumente zu Daten

Die Pipeline liest PDFs und Scans, lässt ein Sprachmodell die Felder herausziehen und glaubt dem
Modell nichts, was sich nicht im Dokument wiederfindet. Jedes Feld bekommt Seite, Zeile und
Koordinaten, eine Konfidenz und einen Evidenzgrad. Unsichere Fälle landen in einer Prüfschleife.

**Ausgaben** unter `ergebnisse/<satz>/<backend>/`: `felder.json` (jedes Feld mit Beleg),
`akten.json` (Fahrzeugakten), `pruefliste.csv` (öffnet direkt in Excel), `bericht.md`
(Auswertung gegen Referenzwerte). Alle Läufe nebeneinander: [ERGEBNISSE.md](ERGEBNISSE.md).

**Ergebnisse** (lokales Modell `qwen2.5:7b` über Ollama, gemessen gegen von Hand geprüfte Referenzwerte):

| | Regex-Baseline | Sprachmodell |
|---|---|---|
| Entwicklungssatz (12 Dokumente): Trefferquote | 88 % | **98 %** |
| Entwicklungssatz: falsch und trotzdem automatisch übernommen | 5 von 100 | **0 von 119** |
| Testsatz (6 unbekannte Dokumente): Trefferquote | 52 % | **94 %** |
| Testsatz: falsch und trotzdem automatisch übernommen | 14 von 40 | **0 von 49** |
| Dokumente richtig dem Fahrzeug zugeordnet | 15 von 18 | **18 von 18** |

Die verbleibenden Fehler des Modells landen alle in der Prüfschleife, kein einziger rutscht still
durch. Die Konfidenz ist brauchbar kalibriert: Felder mit Konfidenz über 0.9 waren in beiden Sätzen
zu 100 % richtig. Typischer Restfehler: Beim Kaufvertrag nennt das 7B-Modell den Verkäufer nicht als
Aussteller, obwohl der Prompt es verlangt – die Pflichtfeld-Regel fängt das ab. Die Modellantworten
liegen unter `cache/`; nach Änderungen an der Prüflogik wurden sie mit `--backend wiedergabe:ollama`
neu ausgewertet, ohne das Modell erneut zu befragen.

**Designentscheide**

- *Kein Wert ohne Beleg.* Das Modell liefert zu jedem Wert Zeile und wörtliches Zitat. Die Prüfung
  sucht das Zitat im Dokument (exakt, sonst unscharf für OCR-Fehler) und prüft, ob der Wert wirklich
  in dieser Zeile steht. Erfundenes Zitat oder richtiges Zitat mit falschem Wert → Prüfschleife.
- *Evidenzgrad statt nur Konfidenz.* A = Zertifikat/Herstellerbeleg, B = Originalbeleg Werkstatt
  oder Händler, C = Angabe Dritter („ca. 112'000 km laut Verkäufer“), D = nicht belegt.
- *Kombinierte Konfidenz.* Modell-Selbsteinschätzung × Belegqualität × Plausibilität × OCR.
  Ob das reicht, zeigt die Kalibrierungstabelle.
- *Pflichtfelder je Dokumenttyp.* Eine Rechnung ohne Betrag ist ein Prüffall, kein „nicht vorhanden“.
- *Fahrgestellnummern tolerant zuordnen, aber nie still.* O/0 und I/1 werden aufgelöst,
  Zahlendreher zugeordnet – beides erscheint als Prüfpunkt.
- *Entwicklungs- und Testsatz getrennt.* Der Testsatz (andere Fahrzeuge, Layouts, Französisch,
  Italienisch, ein Beleg ohne Fahrgestellnummer) wurde erst geschrieben, als die Logik stand.

---

## Teil 2: Bewertung mit Evidenz

**Bereinigung.** Aus 903 Roh-Einträgen werden 567 vergleichbare Transaktionspreise: unverkaufte
Lose raus, Händler-Angebote getrennt (Angebot ist nicht Transaktion), alles in CHF inklusive
Aufgeld, doppelt erfasste Lose entfernt, Wiederverkäufe über normalisierte Fahrgestellnummern
zusammengeführt. Gegen die verborgene Wahrheit der Simulation gemessen: 38/38 Duplikate erkannt,
keine Fehlalarme, 158/158 Wiederverkaufs-Paare richtig.

**Modell.** Hedonische Ridge-Regression auf den logarithmierten Preis: Modell mit eigenem,
stückweise linearem Zeittrend, Zustandsnote, matching numbers, Dokumentation, Laufleistung und
der Vorverkauf desselben Fahrzeugs (nur aus der Vergangenheit). Bewusst kein Black-Box-Modell:
Jeder Effekt ist ablesbar, jede Bewertung lässt sich in Beiträge zerlegen. Strafterm und
Knoten wurden vorab festgelegt und nicht auf dem Backtest optimiert.

**Backtest.** Monat für Monat ab 2023: trainiert nur mit Verkäufen vor dem Monat, dann jeder
Verkauf des Monats bewertet – so, wie das Modell im Betrieb arbeitet.

| Variante (209 bewertete Verkäufe) | Median-Abweichung |
|---|---|
| Basislinie: Median desselben Modells, letzte 12 Monate | 27.2 % |
| **Hauptmodell** | **14.2 %** |
| ohne Vorverkaufs-Merkmal | 15.1 % |
| ⚠ Leck: Vorverkauf aus der Zukunft | 13.4 % |
| ⚠ Leck: zufällige statt zeitliche Aufteilung | 11.8 % |

Die beiden Leck-Varianten sehen besser aus – genau das macht sie gefährlich. Ein Test stellt
sicher, dass der Backtest nie mit Daten aus dem bewerteten Monat oder später trainiert.

**Kalibrierung.** Intern wird zu jeder Zahl ein Bereich geführt, in dem der Preis in 80 % der
Fälle liegen soll (Split-Conformal aus den echten Fehlern der vorangegangenen 12 Monate).
Erreicht: 83 %. Nach aussen bleibt es eine Zahl, die Unsicherheit steuert intern, wann eine
Bewertung manuell geprüft wird.

**Bewertung der Akten.** Pro Fahrzeug: die Zahl, das Marktniveau eines Referenzfahrzeugs, die
Beiträge der Merkmale in Prozent, ein früherer Verkauf (aus Marktdaten oder aus einem Kaufvertrag
der Akte), die fünf ähnlichsten Vergleichsverkäufe mit auf den Stichtag fortgeschriebenem Preis und
die Vorbehalte – etwa „Laufleistung nur mit Evidenzgrad C belegt“ oder „Konflikt in der Akte:
Kilometerstand sinkt“. Was kein Beleg hergibt (Zustandsnote, matching numbers), kommt aus dem
Bewertungsauftrag; fehlt es, wird konservativ bewertet und das steht als Vorbehalt dabei.

**Versionierung und Monitoring.** Jede Modellversion bekommt eine ID aus Datum und Prüfsumme über
Trainingsdaten und Parameter; die Modellkarte hält Daten, Koeffizienten und Backtest fest, jede
Bewertung nennt ihre Version. Das Monitoring vergleicht die letzten sechs Monate mit den zwei
Jahren davor (Population Stability Index für Zustand, Modellmix und Laufleistung, dazu Fehler und
Verzerrung) – und meldet die in die Simulation eingebaute Verschiebung hin zu Restaurierungsobjekten.

**Ausgaben** unter `ergebnisse/preis/`: `bericht.md` (alles auf einen Blick), `bewertungen.json`,
`backtest.json`, `monitoring.json`, `modelle/<version>/modellkarte.json`.

---

## Was schiefging und wie ich es gelöst habe

**Teil 1**

1. *Regex hält „NUMMER“ für eine Fahrgestellnummer.* Aus „Chassisnummer: 1E10123“ wurde „NUMMER“,
   zwei Dokumente landeten in einem Phantom-Fahrzeug. Lösung: Eine Nummer ohne Ziffer ist
   unplausibel, geht in die Prüfschleife und wird nicht zur Zuordnung verwendet.
2. *Doppelte Rechnung nicht erkannt.* Auf der Kopie wurde „KOPIE“ als Aussteller gelesen, und auf
   einem Beleg fehlte der Betrag. Lösung: Aussteller raus aus der Signatur, paarweiser Vergleich von
   Typ und Datum plus Betrag oder Kilometerstand, jeweils nur wenn auf beiden Belegen vorhanden.
3. *Der Testsatz hat einen Designfehler aufgedeckt.* Regex-Baseline: 87 % auf dem Entwicklungssatz,
   48 % auf dem Testsatz – und 31 von 55 automatisch übernommenen Feldern waren falsch. Ein fehlender
   Wert galt als legitimes „steht nicht drin“ und wurde still übernommen. Lösung: Pflichtfelder je
   Dokumenttyp. Danach 52 % Treffer und 14 statt 31 stille Fehler. Einschränkung: Weil die Korrektur
   durch den Testsatz ausgelöst wurde, ist er nicht mehr unberührt; die nächste Iteration braucht
   einen frischen.
4. *Die Regex-Baseline ist überangepasst* (88 % gegenüber 52 %). Genau dafür ist das Sprachmodell da –
   und die Prüflogik dafür, dass seine Fehler nicht still durchrutschen.

**Teil 1 – aus dem ersten echten Lauf mit dem Sprachmodell** (Trefferquote zunächst 86 % bzw. 74 %,
je 2 stille Fehler)

5. *Das Modell erfindet, wenn es nichts zu lesen gibt.* Auf dem Windows-Rechner fehlte Tesseract, die
   drei Scans kamen als leere Dokumente beim Modell an. Es lieferte trotzdem Aussteller wie
   „Meine Werkstatt AG“ und „Auto Service AG“ – mit erfundenem Zitat. Die Belegprüfung hat das
   abgefangen, nichts davon wurde übernommen. Lösung: Leere Dokumente gehen nicht mehr ans Modell.
   Zudem werden OCR-Ergebnisse unter `cache/ocr/` gespeichert (Schlüssel: Prüfsumme der Datei),
   sodass Scans auch auf Rechnern ohne Tesseract reproduzierbar gelesen werden.
6. *Verstümmelte Antworten.* Bei einer Quittung kam statt der Felder nur `{"konfidenz": 1}` zurück. Zwei
   Felder rutschten dadurch als „nicht vorhanden“ still durch. Lösung: Unbrauchbare Antworten werden
   einmal neu angefragt (mit leicht erhöhter Temperatur); bleibt die Antwort unbrauchbar, gehen alle
   Felder des Dokuments in die Prüfung.
7. *Die neue Regel war erst zu streng.* Die erste Fassung verlangte 8 von 11 Feldern und verwarf damit
   eine völlig korrekte Antwort zum Jaguar-Zertifikat, auf dem es schlicht keinen Kilometerstand und
   keinen Betrag gibt. Lösung: Eine Antwort ist brauchbar, sobald sie einige Felder enthält; ob fehlende
   Felder in Ordnung sind, entscheiden die Pflichtfelder je Dokumenttyp.
8. *Die eigene Messung war zu streng.* „M3 (E30)“ wurde gegen die Referenz „M3“ als falsch gezählt,
   obwohl es genauer ist. Lösung: Ein Textfeld gilt als richtig, wenn alle Wörter der Referenz
   vorkommen.

Nach diesen Korrekturen: 98 % bzw. 94 %, null stille Fehler.

**Teil 2**

9. *Die eigene Messung war falsch.* Die erste Auswertung meldete bei den Duplikaten 11 Fehlalarme.
   Tatsächlich war die Bereinigung richtig: Welche der beiden Zeilen eines Duplikats entfernt wird,
   hängt von der Reihenfolge ab, die Messung erwartete aber eine bestimmte. Lösung: Duplikate als
   Paare messen. Seither 38/38 ohne Fehlalarm.
10. *Der Vorverkaufseffekt war zunächst kaum messbar.* In der ersten Version der Simulation war der
   fahrzeugindividuelle Wertfaktor (Farbe, Historie) so klein, dass ein früherer Verkauf kaum etwas
   über den nächsten verriet – unrealistisch für Sammlerfahrzeuge. Ich habe die *Simulation*
   angepasst, nicht das Modell: Strafterm, Knoten und Merkmale blieben unverändert.
11. *Trendwenden kommen verzögert an.* Nach dem Boom 2021/22 überschätzt das Modell 2023 im Median um
   rund 4 %, weil der Zeittrend erst mit neuen Verkäufen umschwenkt. Genau dafür überwacht das
   Monitoring die Verzerrung der letzten Monate.
12. *PSI auf kleinen Stichproben.* Mit 25 Verkäufen im aktuellen Fenster schlägt der PSI auch beim
   Modellmix an, was teilweise Zufall sein dürfte. Das Monitoring weist nun ausdrücklich darauf hin.

## Grenzen und nächste Schritte

- Alles ist simuliert. Die Kennzahlen zeigen die Methode, nicht die Genauigkeit am echten Markt.
  Nächster Schritt: echte, anonymisierte Belege und echte Auktionsdaten.
- 18 Testdokumente sind wenig; 94 % auf sechs Dokumenten ist ein Hinweis, kein Beleg. Der Testsatz ist
  durch die Korrekturen oben zudem nicht mehr unberührt. Die nächste Iteration braucht einen frischen,
  grösseren Testsatz.
- Scans laufen über Tesseract. Ein Vision-Modell direkt auf dem Bild wäre bei Handschrift und
  Stempeln deutlich besser; die Prüflogik bliebe gleich (Koordinaten statt Zeilen).
- Ein Serviceheft mit vielen Einträgen wird als ein Beleg behandelt; sinnvoll wäre ein Datensatz
  pro Eintrag. Der Datumsparser kennt keine französischen und italienischen Monatsnamen.
- Der Dokumentations-Score aus der Akte ist eine einfache, offengelegte Heuristik. Mit echten Daten
  sollte er aus Verkäufen gelernt werden.
- Zustand ist eine einzige Note. Echte Bewertungen brauchen Teilnoten (Karosserie, Technik,
  Interieur) und Originalität im Detail.
- Kein Betrieb im engeren Sinn: keine Datenbank, keine API, kein geplanter Neuaufbau. Die Bausteine
  dafür (Versions-ID, Modellkarte, Monitoring-Signale) sind vorbereitet.

## Aufbau

```
fahrzeugakte/
  einlesen.py        PDF-Text bzw. OCR, Zeilen mit Koordinaten
  extrahieren.py     Backends: regel, ollama, anthropic, openai, wiedergabe
  pruefen.py         Zitat-Abgleich, Normalisierung, Plausibilität, Evidenzgrad, Prüfschleife
  normalisieren.py   Zahlen (CH/DE/EN), Datum, Fahrgestellnummer, Währung, Einheit
  akte.py            Zuordnung, Duplikate, km-Historie, Stammdaten mit Quelle
  auswerten.py       Kennzahlen und Bericht Teil 1
  muster.py          fiktive Testdokumente und Referenzwerte
  preis/
    markt.py         fiktive Marktdaten mit verborgenem Preismodell
    bereinigen.py    CHF, Aufgeld, Duplikate, Wiederverkäufe, Modellzuordnung
    modell.py        Merkmale, Ridge-Regression, Vorverkauf, Basislinie, Conformal-Intervall
    backtest.py      rollierender Backtest und die beiden Leck-Varianten
    bewerten.py      Bewertung der Fahrzeugakten mit Beiträgen und Vergleichsverkäufen
    betrieb.py       Versions-ID, Modellkarte, Monitoring (PSI, Fehler, Verzerrung)
    lauf.py          Teil 2 von Anfang bis Ende
  demo.py            erzeugt die eigenständige Demo-Seite docs/index.html
tests/               33 Tests, u. a. Modell-Backend gegen Fake-Server, Backtest ohne Zukunftsdaten
```

Entwickelt mit Unterstützung von KI-Coding-Werkzeugen; Ergebnisse, Messungen und Code von mir geprüft.
