/**
 * CloakBrowser input-layer detector.
 *
 * Design rule: every check is either an internal contradiction (two values the
 * page reads itself that a real browser cannot disagree on) or a separation so
 * wide that no threshold tuning is involved. Every check declares its own
 * precondition and returns "insufficient" rather than guessing.
 *
 *   const d = CloakDetect.observe();      // attach listeners
 *   ...let the visitor use the page...
 *   const r = d.evaluate();               // { verdict, score, checks[] }
 *
 * analyse(sample) is pure, so a recorded session can be replayed through the
 * identical logic that runs live.
 */
(function (root) {
  'use strict';

  var CHECKS = [

    // --- contradiction: the window says it is at x, the events say x = 0 ---
    {
      id: 'screen-offset',
      kind: 'contradiction',
      why: 'MouseEvent.screenX is an exact linear function of clientX: the slope ' +
           'is the browser zoom factor and the intercept is the window position. ' +
           'Verified R^2 = 1.000000 on real Chrome at 100% and 125% zoom. The ' +
           'intercept must therefore match window.screenX to within the border.',
      run: function (s) {
        var pairs = s.clientToScreenX || [];
        if (s.windowScreenX == null) return { status: 'insufficient', note: 'no window position' };
        if (pairs.length < 25) return { status: 'insufficient', note: pairs.length + ' pairs, need 25' };
        var n = 0, sx = 0, sy = 0;
        pairs.forEach(function (p) { n++; sx += p[0]; sy += p[1]; });
        var mx = sx / n, my = sy / n, num = 0, den = 0;
        pairs.forEach(function (p) { num += (p[0]-mx)*(p[1]-my); den += (p[0]-mx)*(p[0]-mx); });
        if (den < 1000) return { status: 'insufficient', note: 'pointer barely moved horizontally' };
        var slope = num / den, intercept = my - slope * mx;
        // goodness of fit: a real browser is exactly linear here
        var ssr = 0, sst = 0;
        pairs.forEach(function (p) {
          var f = slope*p[0] + intercept; ssr += (p[1]-f)*(p[1]-f); sst += (p[1]-my)*(p[1]-my);
        });
        var r2 = sst ? 1 - ssr/sst : 1;
        if (r2 < 0.99) return { status: 'insufficient', note: 'non-linear mapping, R2=' + r2.toFixed(4) };
        var gap = Math.abs(intercept - s.windowScreenX);
        return {
          status: gap > 24 ? 'fail' : 'pass',
          detail: 'screenX = ' + slope.toFixed(3) + '*clientX + ' + intercept.toFixed(1) +
                  ' ; window.screenX=' + s.windowScreenX + ' ; gap=' + gap.toFixed(1) + 'px',
        };
      },
    },

    // --- separation: synthesized bursts never coalesce down to 1 ---
    {
      id: 'coalesced-floor',
      kind: 'separation',
      why: 'A real pointer moving slowly delivers one event per frame, so most ' +
           'events report getCoalescedEvents().length of 1 or 2. Synthesised ' +
           'bursts are dispatched several at a time and rarely drop that low. ' +
           'Measured: real mouse 96.7%, CloakBrowser 0-20%. Threshold sits in ' +
           'the gap, not tuned to either side.',
      run: function (s) {
        var h = s.coalescedHistogram || {}, tot = 0, low = 0;
        for (var k in h) { tot += h[k]; if (+k <= 2) low += h[k]; }
        if (tot < 30) return { status: 'insufficient', note: tot + ' pointer samples, need 30' };
        var pct = 100 * low / tot;
        return {
          status: pct < 50 ? 'fail' : 'pass',
          detail: pct.toFixed(1) + '% of ' + tot + ' events coalesced to 1 or 2',
        };
      },
    },

    // --- contradiction: coalesced samples must run oldest to newest ---
    {
      id: 'coalesced-order',
      kind: 'contradiction',
      why: 'getCoalescedEvents() returns the intermediate samples in ascending ' +
           'timestamp order. Chromium relies on this internally: pointer_event.cc ' +
           'states "Assume that time stamps of coalesced events are in ascending ' +
           'order." A list that is not ascending was not produced by the engine ' +
           'input pipeline.',
      run: function (s) {
        var tot = s.coalescedListsSeen || 0;
        if (tot < 8) return { status: 'insufficient', note: tot + ' multi-sample lists, need 8' };
        var bad = s.coalescedOutOfOrder || 0;
        var pct = 100 * bad / tot;
        return {
          status: bad > 0 ? 'fail' : 'pass',
          detail: bad + ' of ' + tot + ' coalesced lists not in ascending order (' +
                  pct.toFixed(0) + '%)',
        };
      },
    },

    // --- contradiction: fractional scaling cannot yield whole-pixel input ---
    {
      id: 'integer-lock',
      kind: 'contradiction',
      why: 'At non-integer devicePixelRatio, device pixels map to fractional ' +
           'CSS pixels, so coordinates are fractional most of the time.',
      run: function (s) {
        var dpr = s.dpr;
        if (dpr == null || Number.isInteger(dpr))
          return { status: 'insufficient', note: 'devicePixelRatio is ' + dpr };
        if (s.pointerCount < 40)
          return { status: 'insufficient', note: s.pointerCount + ' samples, need 40' };
        var pct = 100 * s.fractionalCoords / s.pointerCount;
        return {
          status: s.fractionalCoords === 0 ? 'fail' : 'pass',
          detail: 'dpr=' + dpr + ', ' + pct.toFixed(1) + '% fractional coordinates',
        };
      },
    },

    // --- separation: a stationary pointer emits no event at all ---
    {
      id: 'stationary-repeat',
      kind: 'separation',
      why: 'A pointer that has not moved does not fire pointermove, so long ' +
           'runs of identical coordinates do not occur.',
      run: function (s) {
        if (s.pointerCount < 40)
          return { status: 'insufficient', note: s.pointerCount + ' samples, need 40' };
        return {
          status: s.maxIdenticalRun >= 5 ? 'fail' : 'pass',
          detail: 'longest run of identical coordinates: ' + s.maxIdenticalRun +
                  ', zero-delta ' + (s.zeroDeltaPct || 0).toFixed(1) + '%',
        };
      },
    },

    // --- separation: key hold time ---
    {
      id: 'key-dwell',
      kind: 'separation',
      why: 'Human key hold time centres near 100ms. Synthesised typing holds ' +
           'far shorter because the delay is a sleep, not a finger.',
      run: function (s) {
        var d = (s.dwellMs || []).filter(function (x) { return x > 5 && x < 500; });
        if (d.length < 20) return { status: 'insufficient', note: d.length + ' keys, need 20' };
        d.sort(function (a, b) { return a - b; });
        var m = d[d.length >> 1];
        return {
          status: m < 55 ? 'fail' : 'pass',
          detail: 'median dwell ' + m.toFixed(1) + 'ms over ' + d.length + ' keys',
        };
      },
    },

    // --- weak: wheel granularity. A discrete wheel steps in fixed units. ---
    {
      id: 'wheel-granularity',
      kind: 'weak',
      why: 'A notched wheel emits a fixed delta per notch (100 with ' +
           'wheelDeltaY -120 on Chrome). Trackpads vary, so this is advisory.',
      run: function (s) {
        var w = s.wheelDeltaY || [];
        if (w.length < 10) return { status: 'insufficient', note: w.length + ' wheel events, need 10' };
        if (s.wheelDeltaModes && s.wheelDeltaModes.some(function (m) { return m !== 0; }))
          return { status: 'insufficient', note: 'non-pixel deltaMode' };
        var uniq = {}, n100 = 0;
        w.forEach(function (v) { uniq[v] = 1; if (v && Math.abs(v) % 100 === 0) n100++; });
        var distinct = Object.keys(uniq).length;
        var bounded = w.every(function (v) { return Math.abs(v) > 0 && Math.abs(v) < 60; });
        return {
          status: (n100 === 0 && bounded && distinct > 5) ? 'fail' : 'pass',
          detail: distinct + ' distinct deltas, ' + n100 + '/' + w.length + ' multiples of 100',
        };
      },
    },
  ];

  var WEIGHT = { contradiction: 50, separation: 25, weak: 8 };

  function analyse(s) {
    var checks = CHECKS.map(function (c) {
      var r;
      try { r = c.run(s); } catch (e) { r = { status: 'insufficient', note: 'threw: ' + e.message }; }
      return { id: c.id, kind: c.kind, why: c.why, status: r.status,
               detail: r.detail || r.note || '' };
    });
    var failed = checks.filter(function (c) { return c.status === 'fail'; });
    var score = failed.reduce(function (a, c) { return a + WEIGHT[c.kind]; }, 0);
    var hardFail = failed.some(function (c) { return c.kind === 'contradiction'; });
    var ran = checks.filter(function (c) { return c.status !== 'insufficient'; }).length;

    return {
      verdict: hardFail ? 'synthetic-input'
             : score >= 50 ? 'synthetic-input'
             : score >= 25 ? 'suspect'
             : ran === 0 ? 'no-data' : 'clean',
      score: Math.min(100, score),
      checksRun: ran,
      failed: failed.map(function (c) { return c.id; }),
      checks: checks,
    };
  }

  // ---- live observation ------------------------------------------------
  function observe(target) {
    target = target || document;
    var mv = [], wheel = [], down = {}, dwell = [], last = null;
    var zero = 0, dup = 0, run = 1, maxRun = 1, frac = 0, coal = {};
    var coalLists = 0, coalBad = 0;

    function onPointer(e) {
      if (e.pointerType && e.pointerType !== 'mouse' && e.pointerType !== 'pen') return;
      var n = 1;
      try {
        if (e.getCoalescedEvents) {
          var list = e.getCoalescedEvents();
          n = list.length;
          if (n > 1) {
            coalLists++;
            for (var i = 1; i < n; i++) {
              if (list[i].timeStamp < list[i - 1].timeStamp) { coalBad++; break; }
            }
          }
        }
      } catch (_) {}
      coal[n] = (coal[n] || 0) + 1;
      if (!Number.isInteger(e.clientX) || !Number.isInteger(e.clientY)) frac++;
      if (last) {
        if (e.movementX === 0 && e.movementY === 0) zero++;
        if (e.clientX === last.x && e.clientY === last.y) { dup++; run++; if (run > maxRun) maxRun = run; }
        else run = 1;
      }
      last = { x: e.clientX, y: e.clientY };
      if (mv.length < 4000) mv.push([e.clientX, e.screenX]);
    }
    function onWheel(e) { if (wheel.length < 400) wheel.push({ dy: e.deltaY, dm: e.deltaMode }); }
    function onDown(e) { (down[e.code] = down[e.code] || []).push(e.timeStamp); }
    function onUp(e) {
      var q = down[e.code];
      if (q && q.length) dwell.push(e.timeStamp - q.shift());
    }

    addEventListener('pointermove', onPointer, true);
    addEventListener('wheel', onWheel, { capture: true, passive: true });
    addEventListener('keydown', onDown, true);
    addEventListener('keyup', onUp, true);

    return {
      stop: function () {
        removeEventListener('pointermove', onPointer, true);
        removeEventListener('wheel', onWheel, true);
        removeEventListener('keydown', onDown, true);
        removeEventListener('keyup', onUp, true);
      },
      sample: function () {
        var n = mv.length;
        return {
          dpr: devicePixelRatio, windowScreenX: screenX, windowScreenY: screenY,
          pointerCount: n,
          clientToScreenX: mv,
          coalescedHistogram: coal,
          coalescedListsSeen: coalLists,
          coalescedOutOfOrder: coalBad,
          fractionalCoords: frac,
          zeroDeltaPct: n > 1 ? 100 * zero / (n - 1) : 0,
          maxIdenticalRun: maxRun,
          dwellMs: dwell,
          wheelDeltaY: wheel.map(function (w) { return w.dy; }),
          wheelDeltaModes: wheel.map(function (w) { return w.dm; }),
        };
      },
      evaluate: function () { return analyse(this.sample()); },
    };
  }

  root.CloakDetect = { observe: observe, analyse: analyse, CHECKS: CHECKS };
})(typeof window !== 'undefined' ? window : globalThis);

if (typeof module !== 'undefined') module.exports = globalThis.CloakDetect;
