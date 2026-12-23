# Laufzeitverträge – Stand 1

Die Oberfläche wählt die Laufzeit, die App nennt benötigte Fähigkeiten. Die Klassenstufe ist ein
Katalogfilter, kein technisches Kompatibilitätsmerkmal. Daher bleiben die veröffentlichten Bereiche,
Dateinamen, Pages-Adressen und `--engine grundschule|sek` erhalten. `sammlung.json` ordnet den
bisherigen Build-Zielen die Profile `grundschule` und `sekundarstufe` zu.

## Was der Container heute prüft

`python3 tools/sammlung.py pruefen` prüft alle zugeordneten Apps ohne Ausgabe oder Änderung der Links.
`--engine sek` beschränkt den Lauf auf ein Ziel. `--quelle PFAD` verwendet eine andere Arbeitskopie derselben
Engine (bei `bauen` und `pruefen` ohne Eingriff in die Verknüpfungen, bei `test` nur für die Dauer des Laufs). `bauen` und `test` prüfen vor der Ausgabe die ausgewählten
Apps. Ein fehlendes Pflichtmodul stoppt den Build, statt eine veröffentlichte App still zu entfernen.
Die angepassten Pages-Workflows rufen `bauen --pages <checkout> --web <url>` auf. Damit wird der
auszuliefernde Stand einschließlich `z0_demo` geprüft, nicht der möglicherweise ältere Engine-Pin.
Zuerst diese Container-Version veröffentlichen, danach die Workflows in beiden Engine-Repos.

Die Beschreibungen liegen **beim Code**, nicht im Container. Dadurch passen sie immer zur festgeschriebenen
Engine-Version (Pin), und der Container bleibt reiner Prüfer. Der Container besitzt nur das Schema
(`laufzeit/vertraege.schema.json`).

1. **Host:** `core/ext.js` deklariert in `LA.ext.hooks` die Haken, die der Host aufruft, mit Stufe. Ein
   Haken ohne Aufrufstelle in `shell.js` (Kommentare zählen nicht) gilt als nicht vorhanden. `tools/hooks.js`
   führt die Verteilung mit Testdaten aus und prüft Argumente und Rückgaben. Die vollständige Interaktion mit
   dem App-Rahmen prüfen die Browser-Tests. Die Originaloberfläche hat kein `ext.js` und damit keine Haken;
   ihr Kern bleibt unverändert synchronisierbar.
2. **Modul:** `core/{components,erweiterungen}/<name>.modul.json` mit `stufe`, `dateien` (relativ zu `core/`),
   `hooks` (benötigte Host-Haken) und optional `braucht` (andere Module, Stufen) sowie
   `platzKB` (so viel darf eine App mit diesem Modul größer werden, prüft `check_dist.py` der Engine). Alle Erweiterungsdateien müssen zu
   einem Modul gehören, sonst stoppt der Build. `braucht` heißt: vorhanden, sobald Haken laufen. Beim Laden einer
   Datei darf kein anderes Modul angesprochen werden, die Reihenfolge gibt die Engine vor (Komponenten, dann
   Erweiterungen alphabetisch). Der Einzelbuild der Engine (`build.py`) prüft Dateien und `braucht` selbst.
3. **Katalog:** `id`, `file`, `title` und `klassen` kommen aus dem App-Manifest, `laufzeit` ist optional. Komponenten
   in `components` sind Pflicht (fehlen sie, stoppt der Build). Wer `erklaerungen` führt, deklariert
   `laufzeit.nutzt.erklaerung`, sonst stoppt die Prüfung.
4. **Ergebnisse:** Das Schema beschreibt die vom bestehenden `report` erzeugten Ereignisse `session`,
   `task` und `round`, nicht alle vom Backend akzeptierten Typen. `v: 1`, stabile Ereignis-ID `id`,
   Unix-Sekunden `ts`, `type`, `data` und optional `set`/`stunde`. Der Adapter bündelt sie in
   `{"events": [...], "receipts": true}`. Bei angeforderten Einzelbestätigungen enthält die Antwort
   `receipts` in Eingabereihenfolge (`accepted`, `duplicate`, `rejected`). Der Zugangscode gehört zur Authentifizierung, nicht zum Ereignis. Der Server
   prüft zusätzlich Zeitfenster, Größen und Zuordnung und dedupliziert Wiederholungen anhand der ID.

Beispiel für ein App-Manifest (Ausschnitt):

```json
{"laufzeit": {"braucht": {"plot": 1}, "nutzt": {"erklaerung": 1}}}
```

`braucht` und `nutzt` nennen Mindeststufen. `nutzt` setzt einen funktionierenden Ersatz ohne das Modul
voraus und erzeugt bei Fehlen eine Warnung. Eine Stufe ist **keine Build-Version**. Abwärtskompatible
Erweiterungen erhöhen die Stufe, inkompatible Schnittstellen erhalten eine neue Kennung.
Die heutigen Implementierungen sind über die Git-Pins der Submodule festgelegt, nicht einzeln wählbar.

## Modulplan und Lockdatei

`braucht` im Modul beschreibt transitive Abhängigkeiten. Zyklen, unbekannte Pflichtmodule und
Abhängigkeiten gegen die Ladereihenfolge der Engine stoppen den Build. Komponenten werden im
temporären Build-Manifest ergänzt, ohne die Original-Apps umzuschreiben. Die Bestands-Engine lädt
danach weiterhin alle deklarierten Erweiterungen alphabetisch. Nach dem Build vergleicht der Container
JS und CSS mit den Quelldateien, einschließlich der JS-Reihenfolge und des Inhalts der SCORM-ZIPs.

Ein vollständiger Build erzeugt `laufzeit.lock.json` im Ausgabeordner. `--lock DATEI` prüft vor dem
Build die gleiche App-Auswahl, die Modulstufen, SHA-256 der Moduldateien und einen Gesamthash der
JS-, CSS-, HTML- und JSON-Dateien unter `core/`. Das ist ein Laufzeitnachweis, kein Hash der Apps,
Fonts oder sämtlicher Build-Werkzeuge. Einzel-Builds erzeugen keine neue Lockdatei. Für Releases
immer vollständig bauen und die Lockdatei zusammen mit dem Quellstand archivieren.

## Abnahme

Das gemeinsame Schema `laufzeit/vertraege.schema.json` enthält vier separat adressierbare Definitionen
unter `$defs`. Die CI prüft die Beschreibungen, alle App-Manifeste und echte Meldungen des Sek-Moduls
gegen einen simulierten Empfänger. Lokal mit Python-Paket `jsonschema>=4.18,<5` und Node.js:

```sh
python3 -m unittest discover -s tests -p 'test_vertraege.py'
python3 tools/sammlung.py pruefen
./test.sh --engine grundschule
./test.sh
```

## Nächste Schritte in Abhängigkeitsreihenfolge

1. **Erledigt:** Engine-PRs zuerst, dann der Container mit angehobenen Pins: (a) Transport, Report,
   `plot`-Beschreibung und die Haken-Tabelle in `ext.js` (asbl/mathe-apps-sek#1, gemerged), (b) Player mit
   `erklaerung.modul.json` und den Haken `home`/`feedback` (asbl/mathe-apps-sek#2, gemerged), (c) Erklärungen in
   12 Apps im Apps-Repo (asbl/mathe-apps-apps#4). Container-PR mit den Pins: asbl/mathe-apps-container#2.
   Feedback-Knopf „Erklärung ansehen“ rendert inline in der Blasen-Textzeile (`inline: true` in `feedback.js`),
   damit die Blase nicht höher wird und der Arbeitsbereich bei 1024×768 nicht überläuft. `test` überspringt
   Browser-Tests von Apps, deren `laufzeit.nutzt`-Module die jeweilige Engine nicht liefert.
2. Ereigniserfassung und Warteschlange aus dem Material-Adapter in eigene Module auslagern.
   SCORM separat auf dieselben Ereignisse abbilden. Die bestehenden Schülercodes bleiben beim Adapter.
3. Für separat veröffentlichte Module einzeln wählbare Versionen ergänzen.
   Mit dem bisherigen Einzeldatei-Build vergleichen, bevor der neue Build ihn ersetzt. Die Original-
   Oberfläche bleibt ohne lokale Kerneländerungen synchronisierbar.
4. `mathe-apps-classroom` als Rahmen, nicht als dritte Engine: Katalog mit Materialtyp und Fassung,
   Sammlung mit stabilen Positionen, Schülerliste und Lehrkraft-Fortschritt. Zuerst bestehende Apps
   einbetten. Nachrichten nach Herkunft, sendendem Fenster und Sitzung prüfen. Eigene Schüleransicht
   erst bei nachgewiesenem Bedarf.
5. Den vorhandenen LTI-Start in `asbl/online-material` wiederverwenden. Plattformschlüssel, Launch-
   Prüfung und spätere Moodle-Dienste bleiben serverseitig. Erst nach Klärung von Rollen, Speicherung
   und Löschfristen Deep Linking, Teilnehmerlisten und Notenrückgabe ergänzen. Kein zusätzliches
   Dienst-Repo und keine Moodle-Zugangsdaten im App-Bundle nötig.
