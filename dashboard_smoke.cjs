// Test dashboard controls against generated data using a lightweight DOM stub.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {resolve} = require('node:path');
const root = resolve(__dirname);
const documentText = fs.readFileSync(process.argv[2] || resolve(root, 'output/dashboard.html'), 'utf8');
const orderRows = [...documentText.matchAll(/<tr data-status='([A-Z_]+)' data-delta='(-?\d+)'>(.*?)<\/tr>/g)]
  .map(match => ({
    dataset: {status: match[1], delta: match[2]},
    cells: [...match[3].matchAll(/<td>(.*?)<\/td>/g)].map(x => ({textContent: x[1]}))
  }));
const el = (value = '') => ({
  value, listeners: {},
  addEventListener(name, fn) { this.listeners[name] = fn; },
  change(value) { this.value = value; this.listeners.input(); },
  click() { this.listeners.click(); }
});
const elements = Object.fromEntries(['empty','status','query','sort','prev','next','row-count','filters','results','export']
  .map(id => [id, el()]));
elements.status.value = 'review';
const visible = [];
elements.results.querySelectorAll = () => orderRows;
elements.results.insertBefore = row => {
  const existing = visible.indexOf(row);
  if (existing !== -1) visible.splice(existing, 1);
  visible.push(row);
};
let exported;
const ctx = {
  document: {
    getElementById: id => elements[id],
    createElement: () => ({click() {}, remove() {}}),
    body: {appendChild() {}}
  },
  URL: {createObjectURL: blob => { exported = blob; return 'blob:test'; }},
  Blob, setTimeout: () => {}
};
vm.runInNewContext(fs.readFileSync(resolve(root, 'dashboard.js'), 'utf8'), ctx);
const check = expected => assert.equal(elements['row-count'].textContent, expected);
if (orderRows.length === 14) {
  check('1–9 of 9');
  elements.query.change('ord-003'); check('1–1 of 1');
  elements.query.change('ORD-008'); check('0 orders');
  elements.status.change('all'); check('1–1 of 1');
  elements.query.change(''); check('1–14 of 14');
  elements.sort.change('delta');
  assert.equal(visible.filter(row => !row.hidden)[0].cells[0].textContent, 'ORD-007');
  elements.query.change('ORD-003'); elements.export.click();
  assert.ok(exported, 'export generates a CSV');
  exported.text().then(csv => {
    assert.match(csv, /"ORD-003","Amount Mismatch","1200.00","1100.00","-100.00"/);
    assert.doesNotMatch(csv, /ORD-001/);
    console.log('Passed: search, status filter, sorting, current-filter CSV export');
  });
} else {
  check('1–25 of 424');
  elements.next.click(); check('26–50 of 424');
  elements.prev.click(); check('1–25 of 424');
  console.log('Passed: exception queue pagination at scale');
}
