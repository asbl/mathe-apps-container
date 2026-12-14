'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const [core, ...hooks] = process.argv.slice(2);
require(path.join(core, 'ext.js'));
const ext = globalThis.LA.ext;
if (hooks[0] === '--deklariert') {                 // vom Host selbst deklarierte Haken: { name: Stufe }
  assert.ok(ext && ext.hooks && typeof ext.hooks === 'object', 'LA.ext.hooks fehlt');
  process.stdout.write(JSON.stringify(ext.hooks));
  process.exit(0);
}
const shell = {};
const payload = {};
const button = { nodeType: 1, label: 'Test', onclick() {} };
const result = { home: button, feedback: [button], resultActions: { buttons: [button], primary: true } };
for (const hook of hooks) {
  const args = ['task', 'round'].includes(hook) ? [payload, shell] : [hook === 'start' ? shell : { shell }];
  let calls = 0;
  ext.register({ [hook](...actual) {
    assert.deepEqual(actual, args);
    calls++;
    return result[hook];
  } });
  const output = ext[hook](...args);
  assert.equal(calls, 1, hook);
  if (hook === 'home' || hook === 'feedback') assert.deepEqual(output, [button]);
  if (hook === 'resultActions') {
    assert.equal(output.primary, true);
    assert.deepEqual(output.buttons, [button]);
  }
}
