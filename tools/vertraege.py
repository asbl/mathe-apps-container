"""Kompatibilität vor dem Build prüfen, ohne die Submodule zu verändern."""
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

LAUFZEIT = Path(__file__).resolve().parents[1] / 'laufzeit'      # nur das Vertragsschema; Modulbeschreibungen liegen in den Engines
HOOKS = Path(__file__).with_name('hooks.js')
NAME = re.compile(r'[a-z][a-z0-9._-]*')


def lesen(pfad):
    return json.loads(pfad.read_text(encoding='utf-8'))


def fehlend(anforderungen, vorhanden):
    if not isinstance(anforderungen, dict):
        raise ValueError('Stufen als Objekt erwartet')
    for name, stufe in anforderungen.items():
        if not name or type(stufe) is not int or stufe < 1:
            raise ValueError(f'Ungültige Stufe für {name!r}: {stufe!r}')
        if vorhanden.get(name, 0) < stufe:
            yield f'{name} ab Stufe {stufe}'


def reihenfolge(module, auswahl):
    fertig = []
    offen = []
    stufen = {name: modul['stufe'] for name, modul in module.items()}

    def einplanen(name):
        if name in offen:
            raise ValueError('Zyklische Abhängigkeit: ' + ' → '.join(offen + [name]))
        if name in fertig:
            return
        offen.append(name)
        braucht = module[name].get('braucht', {})
        for problem in fehlend(braucht, stufen):
            raise ValueError(f'{name} benötigt {problem}')
        for abhaengigkeit in braucht:
            einplanen(abhaengigkeit)
        offen.pop()
        fertig.append(name)

    for name in auswahl:
        einplanen(name)
    return fertig


def deklarierte_haken(core):
    """Haken, die der Host in core/ext.js (LA.ext.hooks) deklariert. Ohne ext.js (Original): keine."""
    if not (core / 'ext.js').is_file():
        return {}
    test = subprocess.run(['node', HOOKS, core.resolve(), '--deklariert'], capture_output=True, text=True)
    if test.returncode:
        raise ValueError('Hook-Test fehlgeschlagen: ' + test.stderr.strip())
    hooks = json.loads(test.stdout)
    if not isinstance(hooks, dict) or any(not name or type(stufe) is not int or stufe < 1 for name, stufe in hooks.items()):
        raise ValueError('Hook-Test: ungültige Stufen in LA.ext.hooks')
    return hooks


def entdecke(core):
    """Module einer Engine: jede core/{components,erweiterungen}/<name>.modul.json beschreibt eines (Beschreibung
    liegt beim Code, damit sie zur festgeschriebenen Engine-Version passt)."""
    katalog = {}
    for ordner in ('components', 'erweiterungen'):
        for beschreibung in sorted((core / ordner).glob('*.modul.json')):
            name = beschreibung.name[:-len('.modul.json')]
            if not NAME.fullmatch(name):
                raise ValueError(f'{beschreibung.name}: ungültiger Modulname')
            if name in katalog:
                raise ValueError(f'Modul {name} doppelt beschrieben')
            modul = lesen(beschreibung)
            if not isinstance(modul, dict) or type(modul.get('stufe')) is not int or modul['stufe'] < 1:
                raise ValueError(f'{beschreibung.name}: stufe (ganze Zahl ab 1) erwartet')
            if modul.keys() - {'stufe', 'dateien', 'hooks', 'braucht', 'platzKB'} or 'hooks' not in modul:
                raise ValueError(f'{beschreibung.name}: unbekannte Felder oder hooks fehlt')
            platz = modul.get('platzKB')
            if platz is not None and (type(platz) is not int or platz < 0):
                raise ValueError(f'{beschreibung.name}: platzKB (ganze Zahl ab 0) erwartet – Größenkontingent für dist, siehe check_dist.py der Engine')
            basis = f'{ordner}/{name}'
            dateien = modul.get('dateien')
            if (not isinstance(dateien, list) or basis + '.js' not in dateien
                    or any(datei not in (basis + '.js', basis + '.css', basis + '.texts.json') for datei in dateien)
                    or len(dateien) != len(set(dateien))):
                raise ValueError(f'{beschreibung.name}: ungültige oder doppelte Moduldateien')
            katalog[name] = modul
    return katalog


def komponenten(core):
    """Namen aller Komponenten dieser Engine (mit und ohne Modulbeschreibung)."""
    return {pfad.stem for pfad in (core / 'components').glob('*.js')}


def module(core):
    """Module der Engine prüfen und in Ladereihenfolge liefern: { Name: Beschreibung }."""
    shell = re.sub(r'/\*.*?\*/|//[^\n]*', '', (core / 'shell.js').read_text(encoding='utf-8'), flags=re.S)
    aufrufe = set(re.findall(r'\bLA\.ext\.(\w+)\s*\(', shell))
    hooks = {name: stufe for name, stufe in deklarierte_haken(core).items() if name in aufrufe}   # deklariert und aufgerufen
    vorhanden = {}
    for name, modul in entdecke(core).items():
        probleme = [datei for datei in modul['dateien'] if not (core / datei).is_file() or (core / datei).is_symlink()]
        probleme += fehlend(modul.get('hooks', {}), hooks)
        if probleme:
            raise ValueError(f'{name}: Dateien oder Haken fehlen: {", ".join(probleme)}')
        vorhanden[name] = modul
    deklariert = {datei for modul in vorhanden.values() for datei in modul['dateien']}
    for quelle in (core / 'erweiterungen').glob('*'):
        if quelle.name.endswith(('.js', '.css', '.texts.json')) and quelle.relative_to(core).as_posix() not in deklariert:
            raise ValueError(f'Nicht deklarierte Erweiterung: {quelle.name}')
    benoetigt = sorted({hook for modul in vorhanden.values() for hook in modul.get('hooks', {})})
    if benoetigt:
        test = subprocess.run(['node', HOOKS, core.resolve(), *benoetigt], capture_output=True, text=True)
        if test.returncode:
            raise ValueError('Hook-Test fehlgeschlagen: ' + test.stderr.strip())
    return {name: vorhanden[name] for name in reihenfolge(vorhanden, vorhanden)}


def pruefe_app(manifest, vorhanden, komponenten=None):
    """Pflichtmodule prüfen (Fehler), fehlende optionale Module melden (Warnungen). `komponenten`: Namen der
    Komponenten der Engine; None = Komponenten nicht prüfen."""
    if not isinstance(manifest, dict):
        raise ValueError('Manifest muss ein Objekt sein')
    namen = manifest.get('components', [])
    if (not isinstance(namen, list) or any(not isinstance(name, str) or not NAME.fullmatch(name) for name in namen)
            or len(namen) != len(set(namen))):
        raise ValueError('components erwartet eine Liste eindeutiger Komponentennamen')
    laufzeit = manifest.get('laufzeit', {})
    if not isinstance(laufzeit, dict) or laufzeit.keys() - {'braucht', 'nutzt'}:
        raise ValueError('laufzeit erwartet ein Objekt mit braucht und/oder nutzt')
    pflicht = list(fehlend(laufzeit.get('braucht', {}), vorhanden))
    optional = list(fehlend(laufzeit.get('nutzt', {}), vorhanden))
    if komponenten is not None:
        pflicht.extend(f'Komponente {name}' for name in namen if name not in komponenten)
    if manifest.get('erklaerungen') and 'erklaerung' not in {**laufzeit.get('nutzt', {}), **laufzeit.get('braucht', {})}:
        raise ValueError('erklaerungen ohne laufzeit.nutzt.erklaerung')
    if pflicht:
        raise ValueError('Pflichtmodule fehlen: ' + ', '.join(dict.fromkeys(pflicht)))
    return list(dict.fromkeys(optional))


def aufloesen(manifest, katalog, komponenten=None):
    """Ergebnis: (Manifest mit ergänzten Komponenten, Ladeplan der Module, Warnungen). `braucht` zwischen Modulen
    heißt: muss vorhanden sein, sobald Haken laufen. Zugriff beim Laden der Datei ist nicht erlaubt, die Reihenfolge
    (Komponenten, dann Erweiterungen alphabetisch) gibt die Engine vor."""
    warnungen = pruefe_app(manifest, {name: modul['stufe'] for name, modul in katalog.items()}, komponenten)
    laufzeit = manifest.get('laufzeit', {})
    erweiterungen = sorted(name for name, modul in katalog.items() if modul['dateien'][0].startswith('erweiterungen/'))
    auswahl = [name for name in manifest.get('components', []) if name in katalog]
    auswahl.extend(laufzeit.get('braucht', {}))
    auswahl.extend(name for name, stufe in laufzeit.get('nutzt', {}).items()
                   if name in katalog and katalog[name]['stufe'] >= stufe)
    plan = reihenfolge(katalog, auswahl + erweiterungen)
    komponentenplan = [name for name in plan if katalog[name]['dateien'][0].startswith('components/')]
    plan = komponentenplan + erweiterungen
    erweitert = dict(manifest)
    erweitert['components'] = [name for name in manifest.get('components', []) if name not in komponentenplan] + komponentenplan
    return erweitert, plan, warnungen


def lockdatei(profil, core, katalog, plaene):
    dateien = sorted(pfad for pfad in core.rglob('*') if pfad.is_file() and pfad.suffix in {'.js', '.css', '.html', '.json'})
    host = hashlib.sha256()
    for pfad in dateien:
        host.update(pfad.relative_to(core).as_posix().encode() + b'\0')
        host.update(hashlib.sha256(pfad.read_bytes()).digest())
    module = {}
    for name, modul in katalog.items():
        hashes = {datei: hashlib.sha256((core / datei).read_bytes()).hexdigest() for datei in modul['dateien']}
        module[name] = {'stufe': modul['stufe'], 'sha256': hashes}
    return {'format': 1, 'oberflaeche': profil, 'core_sha256': host.hexdigest(), 'module': module, 'apps': plaene}


def pruefe_ausgabe(core, dist, datei, plan, katalog, scorm):
    def pruefe(text, ziel):
        position = 0
        for name in plan:
            for quelle in katalog[name]['dateien']:
                if quelle.endswith(('.js', '.css')):
                    inhalt = (core / quelle).read_text(encoding='utf-8').rstrip()
                    block = f'/* ===== core/{quelle} ===== */\n{inhalt}'
                    if not inhalt or text.count(block) != 1:
                        raise ValueError(f'{ziel}: {quelle} fehlt oder weicht von der Quelle ab')
                    if quelle.endswith('.js'):
                        position = text.find(block, position)
                        if position < 0:
                            raise ValueError(f'{ziel}: falsche Ladereihenfolge bei {quelle}')

    pruefe((dist / datei).read_text(encoding='utf-8'), datei)
    if scorm:
        paket = dist / 'scorm' / (Path(datei).stem + '_scorm.zip')
        with zipfile.ZipFile(paket) as archiv:
            pruefe(archiv.read('index.html').decode('utf-8'), paket.name)
