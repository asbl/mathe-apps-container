# Mathewettbewerb: Pflichtteil der 1. Runde

`mathewettbewerb.json` ordnet Übungen der Lernapps dem [Mathematik-Wettbewerb des Landes Hessen](https://www.mathematik-wettbewerb.de) zu.
Grundlage sind die Pflichtaufgaben der 1. Runde 2006/07 bis 2026/27, Gruppen A, B und C, zusammen 504 Aufgaben. Die Themen folgen der
[Lerntheke](https://mathematik-wettbewerb.de/aufgabenauswahl). Wahlaufgaben sind noch nicht erfasst.

| Feld | Bedeutung |
|---|---|
| `kompetenzen[].titel` | Ich-kann-Satz |
| `app`, `modus` | Übung in der Sammlung |
| `gruppen` | je Wettbewerbsgruppe die passenden Stufen der App |
| `themen` | Themen der Lerntheke |
| `belege` | Schuljahr/Aufgabe, in der das Thema vorkam: `2026/1` = Schuljahr 2026/27, P1 |
| `ohne_uebung` | Pflichtaufgaben ohne passende Übung |

Ein Beleg heißt: Das Thema kam vor. Er heißt nicht, dass jede Teilaufgabe geübt wird. Die Belege sind von Hand zugeordnet.

## Probe-Pflichtteil

`s12_probe` stellt acht gemischte Aufgaben je Gruppe, mit Hilfe (Training) oder ohne (Probe mit Auswertung am Ende). Die Themen sind nach ihrer
Häufigkeit in den Klausuren gewichtet. Der Test prüft, dass nur Übungen vorkommen, die der Gruppe zugeordnet und belegt sind.

## Übungen zusammenstellen

`inv appkatalog` in `online-material` liest diese Datei. In Classroom filtert „Sammlung“ nach dem Wettbewerb oder einer Gruppe, dazu passen
die Filter Thema und Klasse. Ausgewählte Übungen werden wie sonst als Auftrag vergeben. Ohne Sammlung stehen dieselben Übungen im
normalen Katalog.

## Rechte

Stand 2026-12-23, [Impressum des Wettbewerbs](https://mathematik-wettbewerb.de/pages/impressum.xml): Die Rechte liegen beim Hessischen Ministerium für Kultus,
Bildung und Chancen. Verbreitung für Schule und Weiterbildung ist mit Quelle und URL erwünscht, kommerzielle Verbreitung ohne
schriftliche Genehmigung untersagt.

Diese Sammlung steht unter CC0 und erlaubt damit auch kommerzielle Nutzung. Originalaufgaben, auch nur leicht geänderte, dürfen deshalb
nicht hinein. Regeln für neue Übungen:

- Thema, Rechenverfahren und Aufgabenformat dürfen übernommen werden.
- Texte, Zahlenkombinationen, Geschichten und Zeichnungen entstehen neu. Keine wörtlichen Übernahmen, auch nicht in Tests.
- Auf Originale nur verlinken, zum Beispiel auf die [Klausuren mit Lösungen](https://mathematik-wettbewerb.de/pages/aufgloes.xml).
- Kein Logo und keine Gestaltung, die ein offizielles Angebot vermuten lässt.
