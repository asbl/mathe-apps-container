# mathe-apps-container – Container der Mathe-Lernapps

Lernapps für Mathematik von Klasse 1 bis 10. Jede App ist am Ende **eine HTML-Datei**, die ohne Internet läuft
(Doppelklick, Lernplattform, SCORM, LearningView). Dieses Repository enthält **nur den Container**: Konfiguration,
Build-Werkzeug, Metadaten und CI. Apps und Engines liegen als **Submodule**:

```
apps/                 Submodul asbl/mathe-apps-apps – nur die Apps (grundschule/, sek/) mit Tests und Vorschaubildern
engines/grundschule/  Submodul asbl/mathe-apps-grundschule – Engine des Originals (Bingenberger/mathe_lernapps) ohne Apps
engines/sek/          Submodul asbl/mathe-apps-sek – Grundschul-Engine + Erweiterungen (Klasse 4–10, material.it-teaching.de)
sammlung.json         Bereiche, Engines, Apps-Pfad, Ausgabe
laufzeit/             Vertragsschema (Modulbeschreibungen und Haken liegen in den Engines)
tools/sammlung.py     bauen, testen, Original-Abgleich (delegiert an apps/tools/original.py)
metadaten/            Zuordnungen: Förderkurs Klasse 5, Mathewettbewerb (metadaten/mathewettbewerb.md),
                      Lernweg „Gleichungen lösen“ (metadaten/gleichungen.json) → Apps und Übungen
test.sh               Kurzform für „tools/sammlung.py test“
```

| Engine | Repository | wofür |
|---|---|---|
| Grundschul-Engine | [asbl/mathe-apps-grundschule](https://github.com/asbl/mathe-apps-grundschule) | das Original von [Bingenberger/mathe_lernapps](https://github.com/Bingenberger/mathe_lernapps) ohne Apps |
| Sek-Engine | [asbl/mathe-apps-sek](https://github.com/asbl/mathe-apps-sek) | Grundschul-Engine + Erweiterungen |

Beide Engines haben dieselbe App-Schnittstelle. Eine App, die mit der Grundschul-Engine läuft, läuft auch mit der
Sek-Engine. Das prüft die CI bei jedem Push.

## Klonen

```bash
git clone --recurse-submodules --shallow-submodules https://github.com/asbl/mathe-apps-container.git
```

`--shallow-submodules` (oder lokal `git clone --filter=blob:none` für die Engines) spart viel Platz: Die Engine-Repos
enthalten historisch bedingt große Build-Artefakte (ZIPs/PDFs in alten Commits, ~390 MB), die für die Arbeit nicht
gebraucht werden. Die CI klont die Submodule ebenfalls flach.

## Bauen und testen

```bash
cd mathe-apps-container
./test.sh                              # mit der Sek-Engine: alle Apps nach dist/, Aufgabentests, Netzprüfung
./test.sh --engine grundschule         # Grundschul-Apps mit der Grundschul-Engine nach build/grundschule/
./test.sh c8_punktefeld                # eine App, mit Browser-Test
./test.sh --e2e                        # alle Browser-Tests
python3 tools/sammlung.py bauen        # nur bauen
python3 tools/sammlung.py pruefen      # alle konfigurierten App/Oberflächen-Paare, ohne Build
python3 tools/sammlung.py pruefen --engine sek --quelle /pfad/zu/mathe-apps-sek   # andere Engine-Arbeitskopie prüfen
python3 tools/sammlung.py bauen --engine sek --quelle /pfad/zu/mathe-apps-sek --scorm
python3 tools/sammlung.py bauen --engine sek --quelle /pfad/zu/mathe-apps-sek --lock dist/laufzeit.lock.json
python3 tools/sammlung.py original --pruefen   # Abgleich mit dem Original anzeigen (Apps-Submodul)
```

Die [Laufzeitverträge](VERTRAEGE.md) werden vor jedem Container-Build geprüft. Die zusätzliche Schemaprüfung
in der CI benötigt `jsonschema`; der Build selbst bleibt bei der Python-Standardbibliothek.

Gebraucht werden Python 3.10 oder neuer und Node.js. Für die Browser-Tests braucht es dazu Playwright (`PW_PATH`, ggf.
`CHROME_PATH`, gern in `tests/env.local.sh`). `tools/sammlung.py links` legt in jedem Bereich des apps-Submoduls
`core/`, `assets/` und `dist/` als Verknüpfung auf die gewählte Engine an. Die Tests erwarten diese Ordner wie im
Original neben `apps/`.

Veröffentlicht wird aus den Engines (jeweils `.github/workflows/pages.yml`), nicht aus diesem Container:

- <https://asbl.github.io/mathe-apps-sek/> – Übersicht mit allen Apps, gebaut mit der Sek-Engine
  (diese Adresse steht als `web` in `sammlung.json` und landet in Direktlinks und QR-Codes)
- <https://asbl.github.io/mathe-apps-grundschule/> – Grundschul-Apps, gebaut mit der Grundschul-Engine

Das alte Repository `asbl/mathe-apps` (<https://asbl.github.io/mathe-apps/>) bleibt als Altstand bestehen.

## Zusammenarbeit mit dem Original (Bingenberger/mathe_lernapps)

Die asbl-Repos (dieser Container, `mathe-apps-apps`, die beiden Engines) sind der gemeinsame Arbeitsort —
Bingenberger wird als Collaborator eingeladen. `main` ist dort per Branch Protection geschützt
(Pull Request + Review, CODEOWNERS siehe `.github/CODEOWNERS`).

Wichtig wegen der bereinigten Fork-History: `asbl/mathe-apps-grundschule` hat durch `git filter-repo`
**keine gemeinsamen Commits** mehr mit `Bingenberger/mathe_lernapps`. PRs zum Original also nicht aus dem
Fork öffnen, sondern: frischen Branch ab `upstream/main` im Original anlegen und die gewünschten Commits
cherry-picken (`git fetch https://github.com/Bingenberger/mathe_lernapps.git main`, Branch ab FETCH_HEAD,
`git cherry-pick <sha>` aus der Grundschul-Engine). Umgekehrt bleibt der wöchentliche Abgleich in die
asbl-Repos eine Einbahnstraße (pin-basiert, siehe unten).

## Wöchentliche Abgleiche

- **Apps**: `asbl/mathe-apps-apps` holt sich Änderungen des Originals (Bingenberger/mathe_lernapps) per
  `.github/workflows/original.yml` in `apps/tools/original.py` als PR gegen das apps-Repo.
- **Engines**: Die Engine-Repos gleichen sich selbst mit ihrem Original ab (PR gegen das jeweilige Engine-Repo).
- **Dieser Container**: `.github/workflows/pins.yml` hebt danach die Submodule-Pins an und öffnet einen PR hier.

## Neue Apps beitragen

Neue Apps entstehen im apps-Submodul (`asbl/mathe-apps-apps`), siehe dessen README und
[CONTRIBUTING.md](CONTRIBUTING.md) hier. Für KI-Agenten gelten zusätzlich die Regeln in [AGENTS.md](AGENTS.md).

## Verwendung

- **Materialwerkstatt** (Plugin „uebungen“) liest die Manifeste aus allen Bereichen und die fertigen Dateien aus `dist/`.
  Den Ordner gibt die Materialwerkstatt über `MATERIAL_LERNAPPS_DIR` vor (unabhängig vom Dateisystempfad).
- **material.it-teaching.de** bekommt die Dateien aus `dist/` beim Veröffentlichen einer Klasse.

Lizenz: CC0 1.0 wie das Original (Schrift in den Engines: OFL).
