/* Metadaten: metadaten/gleichungen.json (Lernweg „Gleichungen lösen“ → Apps, Modi, Stufen). node metadaten/gleichungen.test.js */
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
let n = 0;
const test = (name, fn) => { fn(); n++; console.log('  ✔ ' + name); };
const ROOT = path.join(__dirname, '..'), lies = f => JSON.parse(fs.readFileSync(f, 'utf8'));
const S = lies(path.join(__dirname, 'gleichungen.json')), CFG = lies(path.join(ROOT, 'sammlung.json')), APPS = path.join(ROOT, CFG.apps_pfad || '.');
const manifest = app => { const f = Object.keys(CFG.bereiche).map(b => path.join(APPS, b, 'apps', app, 'manifest.json')).find(fs.existsSync); assert.ok(f, 'App fehlt: ' + app); return lies(f); };

test('Kennungen sind eindeutig, jede Übung nur einmal zugeordnet', () => {
  assert.strictEqual(new Set(S.kompetenzen.map(k => k.id)).size, S.kompetenzen.length);
  assert.strictEqual(new Set(S.kompetenzen.map(k => k.app + '|' + k.modus)).size, S.kompetenzen.length);
});
test('App, Modus, Stufen, Gruppen und Themen existieren und werden benutzt', () => {
  for (const k of S.kompetenzen) {
    const m = manifest(k.app), mode = m.modes.find(x => x.id === k.modus);
    assert.ok(mode, `${k.id}: Modus ${k.modus} fehlt`);
    const erlaubt = mode.levels || m.levels.map(l => l.id);
    for (const [g, stufen] of Object.entries(k.gruppen)) { assert.ok(S.gruppen[g] && stufen.length, k.id + ': Gruppe ' + g); for (const s of stufen) assert.ok(erlaubt.includes(s), `${k.id}: Stufe ${s} fehlt`); }
  }
  assert.deepStrictEqual([...new Set(S.kompetenzen.flatMap(k => Object.keys(k.gruppen)))].sort(), Object.keys(S.gruppen).sort());
  assert.deepStrictEqual([...new Set(S.kompetenzen.flatMap(k => k.themen))].sort(), Object.keys(S.themen).sort());
});
test('jede Übung und Stufe von s20 (außer dem freien Modus) ist genau einem Schritt zugeordnet', () => {
  for (const mode of manifest('s20_gleichungen_umformen').modes.filter(m => !m.free)) {
    const k = S.kompetenzen.find(x => x.app === 's20_gleichungen_umformen' && x.modus === mode.id);
    assert.ok(k, mode.id); assert.deepStrictEqual(Object.values(k.gruppen).flat().sort(), mode.levels.slice().sort(), mode.id);
  }
});
console.log(`\n${n} Tests bestanden (Lernweg Gleichungen).`);
