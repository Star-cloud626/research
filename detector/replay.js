// Replay a recorded input-sampler session through the live detector logic.
const fs = require('fs');
require('./detect.js');
const D = globalThis.CloakDetect;

function toSample(j) {
  const p = j.pointer, w = j.wheel || {}, k = j.keyboard || {};
  const raw = w.raw || [];
  return {
    dpr: j.env.dpr,
    windowScreenX: j.env.windowScreenX,
    windowScreenY: j.env.windowScreenY,
    pointerCount: p.n,
    clientToScreenX: (p.raw || []).map(r => [r.x, r.sx]),
    coalescedHistogram: p.coalescedHistogram,
    coalescedListsSeen: p.coalescedListsSeen,
    coalescedOutOfOrder: p.coalescedOutOfOrder,
    fractionalCoords: p.fractionalCoords,
    zeroDeltaPct: p.zeroDeltaPct,
    maxIdenticalRun: p.maxIdenticalRun,
    dwellMs: k.dwellMs || [],
    wheelDeltaY: raw.map(x => x.dy),
    wheelDeltaModes: raw.map(x => x.dm),
  };
}

const pad = (s, n) => String(s).padEnd(n);
for (const [label, path] of process.argv.slice(2).map(a => a.split('='))) {
  const j = JSON.parse(fs.readFileSync(path, 'utf8'));
  const r = D.analyse(toSample(j));
  console.log('\n=== ' + label + ' ===');
  console.log('  verdict: ' + r.verdict + '   score: ' + r.score +
              '   checks run: ' + r.checksRun + '/' + r.checks.length);
  for (const c of r.checks) {
    const mark = c.status === 'fail' ? 'FAIL' : c.status === 'pass' ? 'pass' : ' -- ';
    console.log('   [' + mark + '] ' + pad(c.id, 20) + pad(c.kind, 15) + c.detail);
  }
}
