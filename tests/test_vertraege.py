import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from jsonschema import Draft202012Validator

from tools import sammlung, vertraege

ROOT = vertraege.LAUFZEIT.parent
ENGINE = Path(os.environ['SEK_ENGINE']).resolve() if os.environ.get('SEK_ENGINE') else ROOT / 'engines/sek'   # andere Engine-Arbeitskopie testen
CORE = ENGINE / 'core'
SCHEMA = vertraege.lesen(vertraege.LAUFZEIT / 'vertraege.schema.json')


def validator(typ):
    return Draft202012Validator({'$defs': SCHEMA['$defs'], '$ref': f'#/$defs/{typ}'})


class Vertraege(unittest.TestCase):
    def test_schemas(self):
        Draft202012Validator.check_schema(SCHEMA)
        for typ, muster in [('modul', 'core/*/*.modul.json'), ('app', 'apps/*/apps/*/manifest.json')]:
            dateien = list((ENGINE if typ == 'modul' else ROOT).glob(muster))
            self.assertTrue(dateien or typ == 'modul', muster)       # eine Engine ohne Module ist gültig (Original)
            for pfad in dateien:
                with self.subTest(pfad=pfad):
                    validator(typ).validate(vertraege.lesen(pfad))

    def test_stufen(self):
        manifest = {'laufzeit': {'braucht': {'plot': 2}, 'nutzt': {'erklaerung': 1}}}
        with self.assertRaisesRegex(ValueError, 'plot ab Stufe 2'):
            vertraege.pruefe_app(manifest, {'plot': 1})
        self.assertEqual(vertraege.pruefe_app(manifest, {'plot': 3}), ['erklaerung ab Stufe 1'])
        for falsch in [True, -1, 0, '1']:
            with self.assertRaises(ValueError):
                vertraege.pruefe_app({'laufzeit': {'braucht': {'plot': falsch}}}, {})

    def test_bestandsapps(self):
        with self.assertRaisesRegex(ValueError, 'Komponente plot'):
            vertraege.pruefe_app({'components': ['plot']}, {}, {'abacus'})
        self.assertEqual(vertraege.pruefe_app({'components': ['plot']}, {}, {'plot'}), [])
        with self.assertRaisesRegex(ValueError, 'Komponente report'):
            vertraege.pruefe_app({'components': ['report']}, {'report': 1}, {'plot'})
        for falsch in ['plot', ['plot', 'plot'], ['../report'], [{}], None]:
            with self.assertRaisesRegex(ValueError, 'components'):
                vertraege.pruefe_app({'components': falsch}, {}, {'plot'})
        with self.assertRaisesRegex(ValueError, 'ohne laufzeit.nutzt.erklaerung'):
            vertraege.pruefe_app({'erklaerungen': [{}]}, {'erklaerung': 1})
        manifest = {'erklaerungen': [{}], 'laufzeit': {'nutzt': {'erklaerung': 1}}}
        self.assertEqual(vertraege.pruefe_app(manifest, {}), ['erklaerung ab Stufe 1'])      # Original-Engine: Warnung, kein Fehler
        self.assertEqual(vertraege.pruefe_app(manifest, {'erklaerung': 1}), [])

    def kern(self, ordner):
        core = Path(ordner) / 'core'
        shutil.copytree(CORE, core)
        return core

    def test_haken_und_dateien_des_players(self):
        if not (CORE / 'erweiterungen/erklaerung.modul.json').is_file():
            self.skipTest('Engine ohne Player')
        with TemporaryDirectory() as ordner:
            core = self.kern(ordner)
            self.assertIn('erklaerung', vertraege.module(core))
            (core / 'ext.js').write_text("globalThis.LA = { ext: { hooks: { start: 1, task: 1, round: 1, resultActions: 1 }, "
                                         "start() {}, task() {}, round() {}, resultActions() {} } };")
            with self.assertRaisesRegex(ValueError, 'home'):
                vertraege.module(core)
            shutil.copyfile(CORE / 'ext.js', core / 'ext.js')
            (core / 'erweiterungen/erklaerung.texts.json').unlink()
            with self.assertRaisesRegex(ValueError, 'texts.json'):
                vertraege.module(core)

    def test_beschreibungen(self):
        with TemporaryDirectory() as ordner:
            core = Path(ordner)
            (core / 'erweiterungen').mkdir()
            (core / 'components').mkdir()
            self.assertEqual(vertraege.entdecke(core), {})
            (core / 'erweiterungen/a.modul.json').write_text('{"stufe": 0, "dateien": ["erweiterungen/a.js"]}')
            with self.assertRaisesRegex(ValueError, 'stufe'):
                vertraege.entdecke(core)
            pfad = core / 'erweiterungen/a.modul.json'
            modul = {'stufe': 1, 'hooks': {}, 'dateien': ['erweiterungen/a.js']}
            for falsch in [[], {**modul, 'hook': {}}, {**modul, 'dateien': 'erweiterungen/a.js'},
                           {**modul, 'dateien': ['erweiterungen/a.js', '../fremd.js']},
                           {**modul, 'dateien': ['erweiterungen/a.js', 'erweiterungen/a.js']},
                           {**modul, 'dateien': ['components/a.js']}, {**modul, 'dateien': ['erweiterungen/b.js']},
                           {**modul, 'platzKB': -1}, {**modul, 'platzKB': '400'}, {**modul, 'platzKB': 1.5}]:
                pfad.write_text(json.dumps(falsch))
                with self.assertRaises(ValueError):
                    vertraege.entdecke(core)
            pfad.write_text(json.dumps({**modul, 'platzKB': 400}))     # platzKB erlaubt (int >= 0)
            self.assertEqual(vertraege.entdecke(core)['a']['platzKB'], 400)
            pfad.write_text(json.dumps(modul))
            (core / 'components/a.modul.json').write_text(json.dumps({**modul, 'dateien': ['components/a.js']}))
            with self.assertRaisesRegex(ValueError, 'doppelt'):
                vertraege.entdecke(core)
            self.assertEqual(vertraege.komponenten(core), set())
            (core / 'components/b.js').touch()
            self.assertEqual(vertraege.komponenten(core), {'b'})

    def test_abhaengigkeit_ueber_beschreibung(self):
        katalog = {'report': {'stufe': 1, 'braucht': {'transport.web': 1}, 'dateien': ['erweiterungen/report.js']},
                   'transport.web': {'stufe': 1, 'dateien': ['erweiterungen/transport.web.js']}}
        plan = vertraege.aufloesen({'components': []}, katalog)[1]
        self.assertEqual(plan, ['report', 'transport.web'])                # Ladereihenfolge gibt die Engine vor
        del katalog['transport.web']
        with self.assertRaisesRegex(ValueError, 'transport.web ab Stufe 1'):
            vertraege.aufloesen({'components': []}, katalog)

    def test_leere_und_auskommentierte_hooks(self):
        with TemporaryDirectory() as ordner:
            core = self.kern(ordner)
            (core / 'ext.js').write_text('')
            with self.assertRaisesRegex(ValueError, 'Hook-Test'):
                vertraege.module(core)
            shutil.copyfile(CORE / 'ext.js', core / 'ext.js')
            (core / 'shell.js').write_text('// LA.ext.start( LA.ext.task( LA.ext.round( LA.ext.resultActions(')
            with self.assertRaisesRegex(ValueError, 'start'):
                vertraege.module(core)

    def test_lock_und_unbekannte_erweiterung(self):
        with TemporaryDirectory() as ordner:
            core = self.kern(ordner)
            katalog = vertraege.module(core)
            vorher = vertraege.lockdatei('sekundarstufe', core, katalog, {})
            (core / 'embed.js').write_text('')
            self.assertNotEqual(vorher, vertraege.lockdatei('sekundarstufe', core, katalog, {}))
            (core / 'erweiterungen/neu.js').touch()
            with self.assertRaisesRegex(ValueError, 'Nicht deklarierte'):
                vertraege.module(core)

    def test_transitive_module(self):
        katalog = {'basis': {'stufe': 1}, 'plot': {'stufe': 1, 'braucht': {'basis': 1}}}
        self.assertEqual(vertraege.reihenfolge(katalog, ['plot']), ['basis', 'plot'])
        katalog['basis']['braucht'] = {'plot': 1}
        with self.assertRaisesRegex(ValueError, 'Zyklische'):
            vertraege.reihenfolge(katalog, ['plot'])
        katalog['basis']['braucht'] = {'texte': 2}
        with self.assertRaisesRegex(ValueError, 'texte ab Stufe 2'):
            vertraege.reihenfolge(katalog, ['plot'])

    def test_plot_ohne_components_in_html_und_scorm(self):
        with TemporaryDirectory() as ordner:
            temp = Path(ordner)
            eng = sammlung.engine('sek')
            eng['dist'] = temp / 'dist'
            eng['pfad'] = ENGINE
            if 'plot' not in vertraege.entdecke(CORE):
                self.skipTest('Engine ohne plot-Beschreibung')
            basis = temp / 'apps'
            (basis / 'grundschule').mkdir(parents=True)
            (basis / 'grundschule/apps').symlink_to(sammlung.APPS / 'grundschule/apps')
            app = 'c8_punktefeld'
            kopie = basis / 'sek/apps' / app
            shutil.copytree(sammlung.APPS / 'sek/apps' / app, kopie)
            pfad = kopie / 'manifest.json'
            manifest = vertraege.lesen(pfad)
            manifest.update(components=[], laufzeit={'braucht': {'plot': 1}, 'nutzt': {'erklaerung': 1}})
            pfad.write_text(json.dumps(manifest))
            with patch.object(sammlung, 'APPS', basis), patch.object(sammlung, 'links'):
                sammlung.bauen(eng, [app], True)
            self.assertEqual(vertraege.lesen(pfad), manifest)
            html = eng['dist'] / manifest['file']
            self.assertEqual(html.read_text().count('/* ===== core/components/plot.js ===== */'), 1)
            html.write_text('')
            with self.assertRaisesRegex(ValueError, 'plot.js'):
                vertraege.pruefe_ausgabe(eng['pfad'] / 'core', eng['dist'], html.name, ['plot'],
                                        vertraege.module(eng['pfad'] / 'core'), False)

    def test_report_an_fremden_empfaenger(self):
        ausgabe = subprocess.check_output(['node', '-e', '''
            global.fetch = async (url, options) => {
                console.log(JSON.stringify({url, body: JSON.parse(options.body)}));
                return {ok: true};
            };
            const dir = process.env.CORE + '/erweiterungen/';
            require(dir + 'report.js');
            if (require('node:fs').existsSync(dir + 'transport.web.js')) require(dir + 'transport.web.js');
            const report = global.LA.report;
            report.endpoint = 'https://schule.invalid/events';
            report.queue = [];
            report.session('inaktiv');
            report.code = 'ABCD-1234';
            report.session('start');
            report.task({ok: true});
            report.round({total: 1});
            clearTimeout(report._timer);
            report.flush();
        '''], cwd=ROOT, text=True, env={**os.environ, 'CORE': str(CORE)})
        anfrage = json.loads(ausgabe)
        self.assertEqual(anfrage['url'], 'https://schule.invalid/events')
        events = anfrage['body']['events']
        self.assertEqual([event['type'] for event in events], ['session', 'task', 'round'])
        for event in events:
            validator('ereignis').validate(event)
