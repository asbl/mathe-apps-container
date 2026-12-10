#!/usr/bin/env python3
"""Werkzeug des Containers: bauen und testen der Apps (im Submodul apps/) mit den Engines (Submodule engines/).
Nur Python-Standardbibliothek.

    python3 tools/sammlung.py bauen  [--engine sek] [app …] [--scorm]   Apps der Engine bauen (ohne App: alle, mit Übersicht)
    python3 tools/sammlung.py links  [--engine sek]                     core/ und dist/ je Bereich auf die Engine zeigen lassen
    python3 tools/sammlung.py test   [--engine sek] [app] [--e2e] [--webkit] [--shots]
                                                                        bauen, Aufgabentests, Metadaten, Netzprüfung, Browser-Tests
    python3 tools/sammlung.py original [--bis <commit>] [--pruefen]     ruft apps/tools/original.py im apps-Submodul auf

Welche Bereiche mit welcher Engine gebaut werden, wohin die Ausgabe geht und wo die Apps liegen („apps_pfad“, das
Submodul apps/), steht in sammlung.json. Standard-Engine ist die erste in „engines“ mit eigener Adresse („web“),
sonst die erste überhaupt.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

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


def engine(name: str) -> dict:
    if name not in CFG["engines"]:
        fail(f"Engine {name!r} unbekannt (sammlung.json: {', '.join(CFG['engines'])})")
    e = dict(CFG["engines"][name])
    e["name"], e["pfad"], e["dist"] = name, ROOT / e["pfad"], ROOT / e["dist"]
    if not (e["pfad"] / "build.py").exists():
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
        if i + 1 >= len(argv):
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


def bauen(eng: dict, apps: list[str], scorm: bool) -> None:
    vorschau(eng)
    cmd = [sys.executable, eng["pfad"] / "build.py"]
    for b in bereiche(eng["name"]):
        cmd += ["--apps", APPS / b / "apps"]
    cmd += ["--dist", eng["dist"]] + (["--web", eng["web"]] if eng.get("web") else [])
    cmd += apps or ["--all"]
    if scorm:
        cmd.append("--scorm")
    run(cmd)
    links(eng)


# ---------------------------------------------------------------------------------------------------- testen
def test(eng: dict, app: str | None, e2e: bool, flags: list[str]) -> None:
    for b in ([app_bereich(app)] if app else bereiche(eng["name"])):
        if eng["name"] not in CFG["bereiche"][b]["engines"]:
            fail(f"{app} ({b}) wird nicht mit der Engine {eng['name']} gebaut")
    bauen(eng, [app] if app else [], scorm=True)
    names = [app] if app else sorted(p.parent.name for b in bereiche(eng["name"]) for p in (APPS / b / "apps").glob("*/manifest.json"))
    print(f"Aufgabentests ({eng['name']}): {len(names)} Apps")
    for n in names:
        t = APPS / app_bereich(n) / "apps" / n / "tasks.test.js"
        if t.exists():
            r = run(["node", t], check=False, capture=True)
            last = (r.stdout.strip().splitlines() or [""])[-1]
            if r.returncode:
                fail(f"{n}: Aufgabentest\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
            print("  " + last)
    for t in sorted((ROOT / "metadaten").glob("*.test.js")):
        run(["node", t])
    cmd = [sys.executable, eng["pfad"] / "tests" / "check_dist.py", "--dist", eng["dist"]]
    run(cmd + (["--web", eng["web"]] if eng.get("web") else []))
    if app or e2e:
        failed = []
        for n in names:
            t = APPS / app_bereich(n) / "tests" / f"e2e_{n}.js"
            if not t.exists():
                print(f"  (kein Browser-Test für {n})")
                continue
            r = run(["node", t] + flags, check=False, capture=not app)
            if r.returncode and n in CFG.get("bekannt", {}) and os.environ.get("CI"):
                print(f"  ! {n}: bekannter Fehler in der CI – {CFG['bekannt'][n]}")
                print("\n".join(l for l in (r.stdout or "").splitlines() if "✘" in l))
            elif r.returncode:
                failed.append(n)
                if not app:
                    print(f"  ✘ {n}\n{(r.stdout + r.stderr)[-2500:]}")
            elif not app:
                print("  " + ((r.stdout.strip().splitlines() or [""])[-1]))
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


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("bauen", "links", "test", "original"):
        print(__doc__)
        return 1
    cmd, argv = argv[0], argv[1:]
    if cmd == "original":
        return original(argv)
    eng = engine(take(argv, "--engine", default_engine()))
    if cmd == "links":
        links(eng)
    elif cmd == "bauen":
        bauen(eng, [a for a in argv if not a.startswith("--")], "--scorm" in argv)
    else:
        apps = [a for a in argv if not a.startswith("--")]
        test(eng, apps[0] if apps else None, "--e2e" in argv, [a for a in argv if a in ("--webkit", "--shots")])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
