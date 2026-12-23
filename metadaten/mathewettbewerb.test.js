/* Metadaten: metadaten/mathewettbewerb.json (Pflichtteil des Mathematik-Wettbewerbs Hessen → Apps, Modi, Stufen). node metadaten/mathewettbewerb.test.js */
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
let n = 0;
const test = (name, fn) => { fn(); n++; console.log('  ✔ ' + name); };
const ROOT = path.join(__dirname, '..'), lies = f => JSON.parse(fs.readFileSync(f, 'utf8'));
const S = lies(path.join(__dirname, 'mathewettbewerb.json')), CFG = lies(path.join(ROOT, 'sammlung.json')), APPS = path.join(ROOT, CFG.apps_pfad || '.');
const manifest = app => { const f = Object.keys(CFG.bereiche).map(b => path.join(APPS, b, 'apps', app, 'manifest.json')).find(fs.existsSync); assert.ok(f, 'App fehlt: ' + app); return lies(f); };
const GR = ['A', 'B', 'C'], [VON, BIS] = S.quelle.jahrgaenge;

test('Kennungen sind eindeutig, jede Übung nur einmal zugeordnet', () => {
  assert.strictEqual(new Set(S.kompetenzen.map(k => k.id)).size, S.kompetenzen.length);
  assert.strictEqual(new Set(S.kompetenzen.map(k => k.app + '|' + k.modus)).size, S.kompetenzen.length);
});
test('App, Modus und Stufen existieren', () => {
  for (const k of S.kompetenzen) {
    const m = manifest(k.app), mode = m.modes.find(x => x.id === k.modus);
    assert.ok(mode, `${k.id}: Modus ${k.modus} fehlt`);
    const erlaubt = mode.levels || m.levels.map(l => l.id);
    assert.ok(Object.keys(k.gruppen).length, k.id + ' ohne Gruppe');
    for (const [g, stufen] of Object.entries(k.gruppen)) {
      assert.ok(GR.includes(g) && stufen.length, k.id + ': Gruppe ' + g);
      for (const s of stufen) assert.ok(erlaubt.includes(s), `${k.id}: Stufe ${s} fehlt`);
    }
  }
});
test('jede eigene Wettbewerbs-Übung (Baustein uebung) ist zugeordnet', () => {
  for (const app of fs.readdirSync(path.join(APPS, 'sek', 'apps'))) {
    const m = manifest(app); if (!m.components.includes('uebung')) continue;
    const da = S.kompetenzen.filter(k => k.app === app).map(k => k.modus).sort();
    assert.deepStrictEqual(da, m.modes.map(x => x.id).sort(), app);
  }
});
test('Themen sind bekannt und werden benutzt', () => {
  const da = new Set(S.kompetenzen.flatMap(k => k.themen));
  assert.deepStrictEqual([...da].sort(), Object.keys(S.themen).sort());
});
test('Belege: jede Pflichtaufgabe ist belegt oder als offen genannt', () => {
  const da = Object.fromEntries(GR.map(g => [g, new Set()]));
  for (const k of S.kompetenzen) for (const [g, l] of Object.entries(k.belege)) { assert.ok(k.gruppen[g], `${k.id}: Beleg für ${g} ohne Gruppe`); for (const b of l) { assert.match(b, /^20\d\d\/[1-8]$/); da[g].add(b); } }
  for (const g of GR) for (let j = VON; j <= BIS; j++) for (let p = 1; p <= 8; p++) assert.notStrictEqual(da[g].has(j + '/' + p), S.ohne_uebung[g].includes(j + '/' + p), `${g} ${j}/${p}`);
});
test('Bauplan der Probe: nur Übungen, die der Gruppe zugeordnet und belegt sind', () => {
  require(path.join(APPS, 'sek', 'apps', 's12_probe', 'data.js'));
  for (const [nr, plan] of Object.entries(globalThis.PROBE_PLAN)) {
    const g = 'CBA'[nr - 1];
    for (const [, , formen] of plan.plaetze.flat()) {
      for (const [app, modus] of formen) { const k = S.kompetenzen.find(x => x.app === app && x.modus === modus); assert.ok(k && k.gruppen[g] && k.gruppen[g].includes(plan.stufe), `Gruppe ${g}: ${app}.${modus} Stufe ${plan.stufe} ist nicht zugeordnet`); assert.ok((k.belege[g] || []).length, `Gruppe ${g}: ${app}.${modus} ohne Beleg`); }
    }
  }
});
console.log(`\n${n} Tests bestanden (Mathewettbewerb-Zuordnung).`);
