# Regeln für KI-Agenten (und alle anderen)

Zuerst `README.md` und `CONTRIBUTING.md` lesen, für die App-Schnittstelle das README der Engine
(`engines/grundschule/README.md`, Abschnitt „So meldet sich eine App beim Kern“).

## Was wohin gehört

| Änderung | Ort |
|---|---|
| App, Kindertexte, Handbuchtext, Aufgaben- und Browser-Test | Submodul `apps/` (asbl/mathe-apps-apps), im passenden Bereich |
| Zuordnungen (Förderkurs, Lehrplan, Material) | `metadaten/` hier, mit Test |
| Kern, Komponenten, Build, Regal, Kursbaukasten | **nicht hier**: PR an `asbl/mathe-apps-sek-engine`. Wenn es allgemein ist, an `asbl/mathe-apps-grundschul-engine` bzw. das Original |
| Anbindung an material.it-teaching.de | Sek-Engine, `core/erweiterungen/report.js` |
| Container (sammlung.json, tools/, CI, Doku) | hier |

Nie Dateien unter `apps/` oder `engines/` direkt ändern – `apps/` und `engines/` sind Submodule. Apps und App-Tests
gehören als PR ins apps-Repo, Engine-Änderungen als PR ins jeweilige Engine-Repo; danach hebt `.github/workflows/pins.yml`
die Pins hier an. Zum Testen lokal: `git submodule update --init` und die gewünschten Submodule auf den Arbeits-Branch
auschecken.

## Feste Regeln

- Kennungen, Ordnernamen, Dateinamen, Modus- und Stufen-IDs veröffentlichter Apps nie ändern oder entfernen.
- Neue Sek-Apps: Kennung `s<n>`. Die Grundschul-Buchstaben a–g gehören dem Original.
- Kein Netzzugriff in Apps (`check_dist.py` prüft das). Ziel 400 KB je App, Obergrenze 800 KB.
- Kindertexte: kurze Sätze, Du-Form, Fachwörter wie im Unterricht, Rückmeldungen sachbezogen (`check.tip` benennt
  erkannte Fehler). Gegenlesen über `dist/texte/<app>_kindertexte.txt`.
- Änderungen an Grundschul-Apps sind erlaubt, kollidieren aber beim wöchentlichen Abgleich mit dem Original (PR in
  asbl/mathe-apps-apps). Deshalb klein halten und im Commit begründen. Was allgemein nützt, zusätzlich dem Original
  vorschlagen.
- `dist/`, `build/` und die Verknüpfungen `core`, `assets`, `dist` in den Bereichen des apps-Submoduls werden nicht
  committet (`.gitignore` im apps-Repo). Keine Dateien über 1 MB einchecken (prüft die CI).

## Vor jedem Commit

```bash
./test.sh <app>                          # jede geänderte App, mit Browser-Test
./test.sh <app> --engine grundschule     # zusätzlich bei Grundschul-Apps
./test.sh                                # Metadaten und Netzprüfung über alles
```

Ein Thema je Branch und PR. Commit-Betreff auf Deutsch, z. B. `C14: Primzahlen bis 200`. Fachliche Entscheidungen
(Stufen, Aufgabenauswahl, Texte für Kinder) im PR kurz begründen. Freigabe durch die Lehrkraft.
