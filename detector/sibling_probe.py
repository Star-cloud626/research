#!/usr/bin/env python3
"""Clue 1: sibling APIs, and clue 4: ordering invariants.

getCoalescedEvents() has a neighbour, getPredictedEvents(). If the same code
fabricates both, the neighbour is likely wrong too, and its invariants are
stricter: predicted samples must lie in the FUTURE relative to the event, and
must ascend.

Also checks the Event Timing API, where every entry must satisfy
    startTime <= processingStart <= processingEnd <= startTime + duration
"""
import json, math, pathlib, sys

sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from playwright.sync_api import sync_playwright
from cloakbrowser import launch

PAGE = (pathlib.Path(__file__).parent.parent / 'behavior' / 'recorder.html').resolve().as_uri()

CAP = """
window.__p = { predSeen: 0, predBad: 0, predLens: {}, example: null };
addEventListener('pointermove', function (e) {
  var pr = null;
  try { pr = e.getPredictedEvents ? e.getPredictedEvents() : null; } catch (x) {}
  if (!pr) return;
  window.__p.predLens[pr.length] = (window.__p.predLens[pr.length] || 0) + 1;
  if (pr.length > 0) {
    window.__p.predSeen++;
    var bad = false;
    for (var i = 0; i < pr.length; i++) if (pr[i].timeStamp < e.timeStamp) bad = true;
    for (var j = 1; j < pr.length; j++) if (pr[j].timeStamp < pr[j - 1].timeStamp) bad = true;
    if (bad) window.__p.predBad++;
    if (!window.__p.example) window.__p.example = {
      parent: +e.timeStamp.toFixed(1),
      pred: [].map.call(pr, function (c) { return +c.timeStamp.toFixed(1); })
    };
  }
}, true);

window.__et = { n: 0, bad: 0, example: null };
try {
  new PerformanceObserver(function (l) {
    l.getEntries().forEach(function (en) {
      window.__et.n++;
      var ok = en.startTime <= en.processingStart &&
               en.processingStart <= en.processingEnd &&
               en.processingEnd <= en.startTime + en.duration + 0.001;
      if (!ok) {
        window.__et.bad++;
        if (!window.__et.example) window.__et.example = {
          name: en.name, start: +en.startTime.toFixed(2),
          pStart: +en.processingStart.toFixed(2), pEnd: +en.processingEnd.toFixed(2),
          dur: +en.duration.toFixed(2)
        };
      }
    });
  }).observe({ type: 'event', buffered: true, durationThreshold: 0 });
} catch (x) {}
"""


def drive(page):
    page.goto(PAGE)
    page.wait_for_timeout(300)
    page.evaluate(CAP)
    for i in range(45):
        a = 2 * math.pi * i / 45
        page.mouse.move(470 + 165 * math.cos(a), 300 + 115 * math.sin(a))
        page.wait_for_timeout(13)
    page.click('#btn'); page.wait_for_timeout(120)
    page.click('#field'); page.type('#field', 'hello there testing'); page.wait_for_timeout(500)
    return page.evaluate("({pred: window.__p, et: window.__et})")


def show(label, r):
    p, et = r['pred'], r['et']
    print('%-32s predicted lengths=%-20s nonEmpty=%-4s invalid=%s'
          % (label, json.dumps(p['predLens']), p['predSeen'], p['predBad']))
    if p['example']:
        print('%-32s   example: parent=%s predicted=%s'
              % ('', p['example']['parent'], p['example']['pred']))
    print('%-32s eventTiming entries=%-5s violating ordering=%s' % ('', et['n'], et['bad']))
    if et['example']:
        print('%-32s   example: %s' % ('', json.dumps(et['example'])))
    print()


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
    try:
        show('STOCK Chromium 151', drive(b.new_page()))
    finally:
        b.close()

for hz in (False, True):
    b = launch(headless=True, humanize=hz)
    try:
        show('CLOAKBROWSER humanize=%s' % hz, drive(b.new_page()))
    finally:
        b.close()
