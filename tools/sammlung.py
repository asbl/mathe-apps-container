#!/usr/bin/env python3
"""Werkzeug des Containers: bauen und testen der Apps (im Submodul apps/) mit den Engines (Submodule engines/).
Nur Python-Standardbibliothek.

    python3 tools/sammlung.py bauen  [--engine sek] [app …] [--scorm]   Apps der Engine bauen (ohne App: alle, mit Übersicht)
    python3 tools/sammlung.py pruefen [--engine sek]                    Laufzeitverträge ohne Build prüfen
    python3 tools/sammlung.py bauen --engine NAME --pages PFAD --web URL --scorm
                                                                        Pages aus dem angegebenen Engine-Checkout
    python3 tools/sammlung.py bauen|test|pruefen --engine NAME --quelle PFAD
                                                                        Andere Arbeitskopie der Engine mit den Apps der Sammlung
                                                                        verwenden (Ausgabe dort, Verknüpfungen nur während test)
    python3 tools/sammlung.py links  [--engine sek]                     core/ und dist/ je Bereich auf die Engine zeigen lassen
    python3 tools/sammlung.py test   [--engine sek] [app] [--e2e] [--webkit] [--shots]
                                                                        bauen, Aufgabentests, Metadaten, Netzprüfung, Browser-Tests
                                                                        --jobs N: N Tests gleichzeitig (Standard 1)
                                                                        --teil I/N: nur jede N-te App ab der I-ten (CI-Aufteilung)
    python3 tools/sammlung.py original [--bis <commit>] [--pruefen]     ruft apps/tools/original.py im apps-Submodul auf

Welche Bereiche mit welcher Engine gebaut werden, wohin die Ausgabe geht und wo die Apps liegen („apps_pfad“, das
Submodul apps/), steht in sammlung.json. Standard-Engine ist die erste in „engines“ mit eigener Adresse („web“),
sonst die erste überhaupt.
"""
import json
import os
import re
import subprocess
import sys
import contextlib
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__:
    from . import vertraege
else:
    import vertraege

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "sammlung.json").read_text(encoding="utf-8"))
APPS = ROOT / CFG.get("apps_pfad", ".")          # Submodul mit den Bereichen (grundschule/, sek/)


def fail(msg: str) -> None:
    raise SystemExit("FEHLER: " + msg)


def run(cmd, cwd=ROOT, check=True, capture=False, env=None):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, text=True, capture_output=capture, env=dict(os.environ, **(env or {})))
    if check and r.returncode:
        fail(f"{' '.join(map(str, cmd))} (Rückgabe {r.returncode})" + (("\n" + r.stdout + r.stderr) if capture else ""))
    return r


def default_engine() -> str:
    engines = CFG["engines"]
    return next((n for n, e in engines.items() if e.get("web")), next(iter(engines)))


def engine(name: str, quelle: str | None = None, pages: bool = False) -> dict:
    if name not in CFG["engines"]:
        fail(f"Engine {name!r} unbekannt (sammlung.json: {', '.join(CFG['engines'])})")
    e = dict(CFG["engines"][name])
    e["name"], e["pfad"], e["dist"] = name, ROOT / e["pfad"], ROOT / e["dist"]
    if quelle:
        checkout = Path(quelle).resolve()
        if not (checkout / 'build.py').is_file():
            fail(f'{checkout}: kein Engine-Checkout')
        return dict(e, pfad=checkout, dist=checkout / 'dist', quelle=not pages, pages=pages)
    if not (e["pfad"] / "build.py").is_file():
        fail(f"{e['pfad']} fehlt – git submodule update --init")
    return e


def bereiche(eng: str) -> list[str]:
    """Bereiche, die mit dieser Engine gebaut werden."""
    return [b for b, cfg in CFG["bereiche"].items() if eng in cfg.get("engines", [])]


def app_bereich(app: str) -> str:
    for b in CFG["bereiche"]:
        if (APPS / b / "apps" / app / "manifest.json").exists():
            return b
    fail(f"App {app!r} gibt es in keinem Bereich")


def take(argv: list[str], key: str, default=None):
    if key in argv:
        i = argv.index(key)
        if argv.count(key) != 1 or i + 1 >= len(argv) or not argv[i + 1] or argv[i + 1].startswith('--'):
            fail(f"{key} braucht einen Wert")
        val = argv[i + 1]
        del argv[i:i + 2]
        return val
    return default


# ---------------------------------------------------------------------------------------------------- bauen
def links(eng: dict) -> None:
    """Je Bereich core/ und assets/ → Engine, dist/ → Ausgabe der Engine (relativ, für Aufgaben- und Browser-Tests,
    die wie im Original ../../core, ../../assets und ../dist erwarten). Die Verknüpfungen liegen im apps-Submodul
    und sind dort per .gitignore ausgenommen."""
    eng["dist"].mkdir(parents=True, exist_ok=True)
    for b in bereiche(eng["name"]):
        for name, target in (("core", eng["pfad"] / "core"), ("assets", eng["pfad"] / "assets"), ("dist", eng["dist"])):
            link = APPS / b / name
            if link.is_symlink() or link.exists():
                if not link.is_symlink():
                    fail(f"{link} ist ein echter Ordner, keine Verknüpfung – bitte entfernen")
                link.unlink()
            link.symlink_to(os.path.relpath(target, link.parent), target_is_directory=True)


def vorschau(eng: dict) -> None:
    """Vorschaubilder der Apps (<bereich>/vorschau/<datei>.jpg im apps-Submodul, erzeugt mit node tests/vorschau.js
    der Engine) nach <dist>/vorschau/ – die Übersichtsseite zeigt sie auf den Kacheln."""
    out = eng["dist"] / "vorschau"
    out.mkdir(parents=True, exist_ok=True)
    for b in bereiche(eng["name"]):
        for f in sorted((APPS / b / "vorschau").glob("*.jpg")):
            (out / f.name).write_bytes(f.read_bytes())


def app_ordner(eng):
    ordner = [APPS / bereich / 'apps' for bereich in bereiche(eng['name'])]
    if eng.get('pages'):
        ordner.append(eng['pfad'] / 'apps')
    return ordner


def pruefen(eng: dict, apps: list[str]):
    profil = eng['oberflaeche']
    ort = profil
    try:
        vorhanden = vertraege.module(eng['pfad'] / 'core')
        komponenten = vertraege.komponenten(eng['pfad'] / 'core')
        plaene, manifeste, geaendert = {}, {}, set()
        for ordner in app_ordner(eng):
            if not ordner.is_dir():
                fail(f'{ordner} fehlt – git submodule update --init apps')
            for pfad in sorted(ordner.glob('*/manifest.json')):
                if apps and pfad.parent.name not in apps:
                    continue
                ort = f'{profil}/{pfad.parent.name}'
                original = vertraege.lesen(pfad)
                manifest, plan, warnungen = vertraege.aufloesen(original, vorhanden, komponenten)
                datei = manifest.get('file')
                if not isinstance(datei, str) or not re.fullmatch(r'[a-z0-9][a-z0-9._-]*\.html', datei):
                    fail(f'{ort}: ungültiger HTML-Dateiname')
                if pfad.parent.name in plaene:
                    fail(f'{ort}: doppelter App-Ordner')
                plaene[pfad.parent.name] = plan
                manifeste[pfad] = manifest
                if manifest != original:
                    geaendert.add(pfad)
                for warnung in warnungen:
                    print(f'WARNUNG: {ort}: optional fehlt {warnung}', file=sys.stderr)
        if not plaene or set(apps) - plaene.keys():
            fail(f'{profil}: keine passenden Apps für {sorted(set(apps) - plaene.keys())}')
        print(f'{profil}: {len(plaene)} Apps geprüft. Module: {", ".join(vorhanden) or "–"}')
        return vorhanden, plaene, manifeste, geaendert
    except (OSError, ValueError, KeyError) as fehler:
        fail(f'{ort}: {fehler}')


def build_ordner(ordner, ziel, manifeste, geaendert):
    if not any(pfad.parent.parent == ordner for pfad in geaendert):
        return ordner
    ziel.mkdir()
    for app in ordner.iterdir():
        pfad = app / 'manifest.json'
        if pfad not in geaendert:
            (ziel / app.name).symlink_to(app)
            continue
        kopie = ziel / app.name
        kopie.mkdir()
        for quelle in app.iterdir():
            if quelle != pfad:
                (kopie / quelle.name).symlink_to(quelle)
        (kopie / pfad.name).write_text(json.dumps(manifeste[pfad], ensure_ascii=False), encoding='utf-8')
    return ziel


def bauen(eng: dict, apps: list[str], scorm: bool) -> None:
    katalog, plaene, manifeste, geaendert = pruefen(eng, apps)
    core = eng['pfad'] / 'core'
    lock = vertraege.lockdatei(eng['oberflaeche'], core, katalog, plaene)
    if eng.get('lock'):
        try:
            if vertraege.lesen(eng['lock']) != lock:
                fail('Modulplan oder Prüfsummen weichen von der Lockdatei ab')
        except (OSError, ValueError) as fehler:
            fail(f'Lockdatei: {fehler}')
    vorschau(eng)
    cmd = [sys.executable, eng["pfad"] / "build.py"]
    with tempfile.TemporaryDirectory() as temp:
        for index, ordner in enumerate(app_ordner(eng)):
            cmd += ['--apps', build_ordner(ordner, Path(temp) / str(index), manifeste, geaendert)]
        cmd += ["--dist", eng["dist"]] + (["--web", eng["web"]] if eng.get("web") else [])
        cmd += apps or ["--all"]
        if scorm:
            cmd.append("--scorm")
        run(cmd)
    try:
        for pfad, manifest in manifeste.items():
            vertraege.pruefe_ausgabe(core, eng['dist'], manifest['file'], plaene[pfad.parent.name], katalog, scorm)
    except (OSError, ValueError, KeyError) as fehler:
        fail(str(fehler))
    if not apps:
        (eng['dist'] / 'laufzeit.lock.json').write_text(json.dumps(lock, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    if not eng.get('pages') and not eng.get('quelle'):       # fremde Arbeitskopie: Verknüpfungen nicht verbiegen
        links(eng)


# ---------------------------------------------------------------------------------------------------- testen
def parallel(funktion, werte, jobs: int):
    """funktion(wert) für alle Werte, höchstens `jobs` gleichzeitig; Ergebnisse in Eingabereihenfolge, sobald sie vorliegen."""
    with ThreadPoolExecutor(jobs) as pool:
        yield from zip(werte, pool.map(funktion, werte))


def test(eng: dict, app: str | None, e2e: bool, flags: list[str], jobs: int = 1, teil: tuple[int, int] = (1, 1)) -> None:
    for b in ([app_bereich(app)] if app else bereiche(eng["name"])):
        if eng["name"] not in CFG["bereiche"][b]["engines"]:
            fail(f"{app} ({b}) wird nicht mit der Engine {eng['name']} gebaut")
    bauen(eng, [app] if app else [], scorm=True)
    names = [app] if app else sorted(p.parent.name for b in bereiche(eng["name"]) for p in (APPS / b / "apps").glob("*/manifest.json"))
    names = names[teil[0] - 1::teil[1]]
    print(f"Aufgabentests ({eng['name']}): {len(names)} Apps", flush=True)
    aufgaben = [n for n in names if (APPS / app_bereich(n) / "apps" / n / "tasks.test.js").exists()]
    failed = []
    for n, r in parallel(lambda n: run(["node", APPS / app_bereich(n) / "apps" / n / "tasks.test.js"], check=False, capture=True), aufgaben, jobs):
        if r.returncode:
            failed.append(n)
            print(f"  ✘ {n}: Aufgabentest\n{r.stdout[-1500:]}{r.stderr[-1500:]}", flush=True)
        else:
            print("  " + (r.stdout.strip().splitlines() or [""])[-1], flush=True)
    if failed:
        fail(f"Aufgabentests fehlgeschlagen ({eng['name']}): {', '.join(failed)}")
    for t in sorted((ROOT / "metadaten").glob("*.test.js")):
        run(["node", t])
    cmd = [sys.executable, eng["pfad"] / "tests" / "check_dist.py", "--dist", eng["dist"]]
    run(cmd + (["--web", eng["web"]] if eng.get("web") else []))
    if app or e2e:
        vorhanden, _, manifeste, _ = pruefen(eng, [])
        browser = []
        for n in names:
            t = APPS / app_bereich(n) / "tests" / f"e2e_{n}.js"
            if not t.exists():
                print(f"  (kein Browser-Test für {n})")
                continue
            manifest = next((m for p, m in manifeste.items() if p.parent.name == n), {})
            fehlend = sorted(m for m in (manifest.get("laufzeit", {}).get("nutzt") or {}) if m not in vorhanden)
            if fehlend:
                # Die App nutzt optionale Module (z. B. erklaerung), die diese Engine nicht liefert –
                # der Browser-Test der Haupt-Engine (sek) deckt die App ab.
                print(f"  ({n}: Browser-Test übersprungen, Modul {', '.join(fehlend)} fehlt in Engine {eng['name']})")
                continue
            browser.append(n)
        for n, r in parallel(lambda n: run(["node", APPS / app_bereich(n) / "tests" / f"e2e_{n}.js"] + flags, check=False, capture=not app), browser, jobs):
            if r.returncode:
                failed.append(n)
                if not app:
                    print(f"  ✘ {n}\n{(r.stdout + r.stderr)[-2500:]}", flush=True)
            elif not app:
                print("  " + ((r.stdout.strip().splitlines() or [""])[-1]), flush=True)
        if failed:
            fail(f"Browser-Tests fehlgeschlagen ({eng['name']}): {', '.join(failed)}")
    print(f"Sammlung mit Engine {eng['name']}: alle Tests bestanden.")


# ---------------------------------------------------------------------------------------------------- Original
def original(argv: list[str]) -> int:
    """Abgleich mit dem Original – liegt im apps-Submodul (apps/tools/original.py, Konfiguration apps/original.json),
    weil die Änderungen die Apps betreffen und der wöchentliche Lauf als PR gegen das apps-Repository geht."""
    script = APPS / "tools" / "original.py"
    if not script.exists():
        fail(f"{script} fehlt – git submodule update --init apps")
    r = subprocess.run([sys.executable, str(script)] + argv, cwd=APPS, text=True)
    return r.returncode


@contextlib.contextmanager
def vorlaeufig_verknuepft(neu: dict):
    """Auch nach einem abgebrochenen Test den tatsächlichen Ausgangszustand wiederherstellen."""
    vorher = {}
    for bereich in bereiche(neu['name']):
        for name in ('core', 'assets', 'dist'):
            link = APPS / bereich / name
            if link.exists() and not link.is_symlink():
                fail(f'{link} ist keine Verknüpfung')
            vorher[link] = os.readlink(link) if link.is_symlink() else None
    try:
        links(neu)
        yield
    finally:
        for link, ziel in vorher.items():
            if link.is_symlink():
                link.unlink()
            if ziel is not None:
                link.symlink_to(ziel, target_is_directory=True)


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("bauen", "links", "test", "original", "pruefen"):
        print(__doc__)
        return 1
    cmd, argv = argv[0], argv[1:]
    if cmd == "original":
        return original(argv)
    auswahl = take(argv, "--engine")
    quelle = take(argv, '--quelle')
    if cmd == 'pruefen':
        if argv:
            fail('pruefen akzeptiert nur --engine NAME [--quelle PFAD]')
        if quelle and not auswahl:
            fail('pruefen --quelle braucht --engine NAME')
        for name in [auswahl] if auswahl else CFG['engines']:
            pruefen(engine(name, quelle), [])
        return 0
    pages = take(argv, '--pages') if cmd == 'bauen' else None
    eng = engine(auswahl or default_engine(), quelle or pages, pages=bool(pages))
    if cmd == "links":
        if argv or quelle:
            fail('links akzeptiert nur --engine NAME')
        links(eng)
    elif cmd == "bauen":
        web = take(argv, '--web')
        lock = take(argv, '--lock')
        unbekannt = [arg for arg in argv if arg.startswith('--') and arg != '--scorm']
        if unbekannt:
            fail('Unbekannte Optionen: ' + ', '.join(unbekannt))
        if lock:
            eng['lock'] = Path(lock).resolve()
        if pages and (quelle or not web):
            fail('--pages braucht --web URL und ist nicht mit --quelle kombinierbar')
        if web:
            eng['web'] = web
        bauen(eng, [a for a in argv if not a.startswith("--")], "--scorm" in argv)
    else:
        jobs, teil = take(argv, '--jobs', '1'), take(argv, '--teil', '1/1')
        if not re.fullmatch(r'[1-9]\d*', jobs):
            fail('--jobs braucht eine Zahl ab 1')
        treffer = re.fullmatch(r'([1-9]\d*)/([1-9]\d*)', teil)
        if not treffer or int(treffer[1]) > int(treffer[2]):
            fail('--teil braucht I/N mit 1 ≤ I ≤ N')
        unbekannt = [arg for arg in argv if arg.startswith('-') and arg not in ('--webkit', '--shots', '--e2e')]
        if unbekannt:
            fail('Unbekannte Optionen: ' + ', '.join(unbekannt))
        apps = [a for a in argv if not a.startswith("--")]
        if len(apps) > 1:
            fail('test akzeptiert höchstens eine App; ohne App wird die gesamte Sammlung geprüft')
        args = (eng, apps[0] if apps else None, "--e2e" in argv, [a for a in argv if a in ("--webkit", "--shots")],
                int(jobs), (int(treffer[1]), int(treffer[2])))
        if apps and teil != '1/1':
            fail('--teil gilt nur für die gesamte Sammlung')
        with vorlaeufig_verknuepft(eng):
            test(*args)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
