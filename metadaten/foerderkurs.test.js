/* Metadaten: metadaten/foerderkurs-klasse5.json (Förderkurs Klasse 5: Kompetenzen → Apps/Modi). node metadaten/foerderkurs.test.js */
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
let n = 0;
const test = (name, fn) => { fn(); n++; console.log('  ✔ ' + name); };
const ROOT = path.join(__dirname, '..');
const katalog = JSON.parse(fs.readFileSync(path.join(__dirname, 'foerderkurs-klasse5.json'), 'utf8'));
// Apps aus allen Bereichen der Sammlung (sammlung.json)
const CFG = JSON.parse(fs.readFileSync(path.join(ROOT, 'sammlung.json'), 'utf8'));
const BEREICHE = Object.keys(CFG.bereiche);
const APPS = path.join(ROOT, CFG.apps_pfad || '.');   // apps-Submodul
const manifest = id => {
  const f = BEREICHE.map(b => path.join(APPS, b, 'apps', id, 'manifest.json')).find(fs.existsSync);
  assert.ok(f, 'App ' + id + ' gibt es in keinem Bereich');
  return JSON.parse(fs.readFileSync(f, 'utf8'));
};

const KOMPETENZEN = ['addition', 'subtraktion', 'multiplikation', 'division',
  'operationsverstaendnis', 'ueberschlag', 'zahlenverstaendnis'];

test('alle sieben Foerderkurs-Kompetenzen sind zugeordnet', () => {
  assert.deepStrictEqual(katalog.kompetenzen.map(k => k.id).sort(), [...KOMPETENZEN].sort());
});

test('jede Kompetenz nennt Stufen im Muster stufe-<n>', () => {
  for (const k of katalog.kompetenzen) {
    assert.ok(k.stufen.length, k.id + ' ohne Stufen');
    for (const s of k.stufen) assert.match(s, /^stufe-[0-9][0-9a-z]*$/, k.id + ': ' + s);
  }
});

test('jede App existiert; ohne Ausbau-Marker fuehrt sie Klasse 5', () => {
  for (const k of katalog.kompetenzen) {
    for (const ref of k.apps) {
      const m = manifest(ref.app);
      if (ref.klassen_ausbau) continue;   // Prio-2-Kandidat: Klasse/Stufen fehlen noch (Plan Abschnitt 6)
      assert.ok(m.klassen.includes(5), `${k.id}: ${ref.app} hat keine Klasse 5 (${m.klassen})`);
    }
  }
});

test('Ausbau-Marker zeigt die offenen Klasse-5-Luecken', () => {
  const offen = [];
  for (const k of katalog.kompetenzen) {
    for (const ref of k.apps) {
      const m = manifest(ref.app);
      if (ref.klassen_ausbau) assert.ok(!m.klassen.includes(5), `${k.id}: ${ref.app} ist ausgebaut, Marker entfernen`);
      else if (!m.klassen.includes(5)) offen.push(ref.app);
    }
  }
  assert.deepStrictEqual(offen, []);
});

test('jeder Modus existiert im Manifest', () => {
  for (const k of katalog.kompetenzen) {
    for (const ref of k.apps) {
      const ids = manifest(ref.app).modes.map(m => m.id);
      assert.ok(ref.modi.length, `${k.id}: ${ref.app} ohne Modi`);
      for (const modus of ref.modi) assert.ok(ids.includes(modus), `${k.id}: ${ref.app}/${modus} fehlt (${ids})`);
    }
  }
});

console.log(`\n${n} Tests bestanden (Foerderkurs-Zuordnung).`);
