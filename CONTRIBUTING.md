# Neue Apps beitragen

## Wohin?

Apps liegen im Submodul `apps/` ([asbl/mathe-apps-apps](https://github.com/asbl/mathe-apps-apps)):

- **Klasse 1–4**: `apps/grundschule/apps/<kennung>_<name>/`, Browser-Test in `apps/grundschule/tests/e2e_<kennung>_<name>.js`
- **ab Klasse 4/5**: `apps/sek/apps/…`, `apps/sek/tests/…`
- Ein neuer Bereich, z. B. für eine andere Schule oder Schulform, ist ein neuer Eintrag in `sammlung.json` mit eigenem Ordner im apps-Repo.

Eine App besteht wie im Original aus `manifest.json`, `texts.json`, `app.js`, optional `app.css` und `data.js`,
dazu `tasks.test.js`, `README.md` und `handbuch.md`. Die Schnittstelle beschreibt das README der Engine
(„So meldet sich eine App beim Kern“). Vorlage: eine vorhandene App desselben Bereichs.

## Kennungen

`id`, Ordnername und `file` müssen in der ganzen Sammlung eindeutig sein, der Build bricht sonst ab.

- Grundschule: Buchstaben a–g wie bisher (Leitideen), fortlaufend.
- Sek: Neue Apps bekommen den Buchstaben **s** und eine fortlaufende Nummer (`s1_…`). C8–C14 sind schon veröffentlicht und behalten ihre Kennung.

Kennungen, Modus- und Stufen-IDs veröffentlichter Apps werden nie umbenannt oder entfernt, denn Arbeitsblätter,
Links und gespeicherte Lernstände verweisen darauf.

## Ablauf

1. Branch im apps-Repo anlegen, App schreiben.
2. Im Container testen: `./test.sh <app>`, für Grundschul-Apps zusätzlich `./test.sh <app> --engine grundschule`.
3. Pull Request gegen `asbl/mathe-apps-apps`. Die CI des Containers baut und testet mit beiden Engines
   (Pin wird danach von `.github/workflows/pins.yml` angehoben).

Braucht eine App etwas, das der Kern noch nicht kann (neue Komponente, neue Funktion), ist das zuerst ein PR an die
Engine. Allgemeines gehört an die Grundschul-Engine bzw. das Original, Sek-Spezifisches an die Sek-Engine.
