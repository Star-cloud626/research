/**
 * Event Timing causality detector.
 *
 * The Event Timing API reports, for every input event:
 *
 *     startTime        when the event occurred
 *     processingStart  when its handler began running
 *     processingEnd    when the handler finished
 *
 * A handler cannot begin before its own event exists, so on a real engine
 *     startTime <= processingStart <= processingEnd
 * holds without exception. Both marks come from the same clock domain, so
 * timestamp coarsening cannot invert them.
 *
 * A browser that rewrites event timestamps to disguise automated input, but
 * takes the processing marks from the real clock, inverts this ordering.
 *
 *     const d = EventTimingCheck.observe();
 *     ...let the visitor use the page...
 *     const r = d.evaluate();   // { verdict, entries, inverted, rate, worstMs, byType }
 *
 * Requires PerformanceObserver with entry type "event" (Chromium-based browsers).
 * Reports "unsupported" elsewhere rather than guessing.
 */
(function (root) {
  'use strict';

  // Ignore inversions at or below this size, so clock granularity can never
  // produce a verdict on its own.
  var EPSILON_MS = 0.05;
  // Minimum entries before any verdict is issued.
  var MIN_ENTRIES = 30;
  // Real engines measure 0%. The product measured 9% to 46%. This sits far
  // below the lower observation and far above zero.
  var RATE_THRESHOLD = 0.02;
  // Require more than one inversion, so a single outlier is never decisive.
  var MIN_INVERSIONS = 2;

  function observe(opts) {
    opts = opts || {};
    var cap = opts.cap || 5000;
    var entries = 0, inverted = 0, worst = 0, byType = {}, samples = [];
    var obs = null, supported = true;

    try {
      obs = new PerformanceObserver(function (list) {
        list.getEntries().forEach(function (en) {
          if (entries >= cap) return;
          entries++;
          var gap = en.startTime - en.processingStart;   // positive means inverted
          if (gap > EPSILON_MS) {
            inverted++;
            if (gap > worst) worst = gap;
            byType[en.name] = (byType[en.name] || 0) + 1;
            if (samples.length < 20) samples.push({
              name: en.name,
              startTime: +en.startTime.toFixed(2),
              processingStart: +en.processingStart.toFixed(2),
              earlyByMs: +gap.toFixed(2)
            });
          }
        });
      });
      // durationThreshold 0 so short events are reported too; buffered picks up
      // anything that happened before this ran.
      obs.observe({ type: 'event', buffered: true, durationThreshold: 0 });
    } catch (e) {
      supported = false;
    }

    return {
      stop: function () { try { if (obs) obs.disconnect(); } catch (e) {} },
      evaluate: function () {
        if (!supported) return {
          verdict: 'unsupported',
          detail: 'PerformanceObserver does not expose the "event" entry type here.'
        };
        if (entries < MIN_ENTRIES) return {
          verdict: 'insufficient', entries: entries, inverted: inverted,
          detail: entries + ' events observed, need ' + MIN_ENTRIES +
                  '. Click, type and move the pointer.'
        };
        var rate = inverted / entries;
        var fail = inverted >= MIN_INVERSIONS && rate > RATE_THRESHOLD;
        return {
          verdict: fail ? 'synthetic-input' : 'clean',
          entries: entries,
          inverted: inverted,
          rate: +(100 * rate).toFixed(1),
          worstMs: +worst.toFixed(2),
          byType: byType,
          samples: samples,
          detail: fail
            ? inverted + ' of ' + entries + ' events (' + (100 * rate).toFixed(1) +
              '%) had their handler start before the event itself, by up to ' +
              worst.toFixed(2) + 'ms. A handler cannot run before its own event.'
            : inverted === 0
              ? 'All ' + entries + ' events had their handler start at or after the event.'
              : inverted + ' of ' + entries + ' events inverted, below the threshold.'
        };
      }
    };
  }

  root.EventTimingCheck = { observe: observe, EPSILON_MS: EPSILON_MS };
})(typeof window !== 'undefined' ? window : globalThis);

if (typeof module !== 'undefined') module.exports = globalThis.EventTimingCheck;
