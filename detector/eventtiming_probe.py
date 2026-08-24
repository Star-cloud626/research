#!/usr/bin/env python3
"""The Event Timing API records, for each input event:
       startTime        when the event occurred
       processingStart  when the handler began running
       processingEnd    when it finished

A handler cannot begin before the event exists, so processingStart >= startTime
always holds on a real engine. If a browser spoofs the event timestamp but takes
the processing marks from the real clock, that ordering can invert.
"""
import json, math, pathlib, statistics, sys

sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from playwright.sync_api import sync_playwright
from cloakbrowser import launch

PAGE = (pathlib.Path(__file__).parent.parent / 'behavior' / 'recorder.html').resolve().as_uri()

CAP = """
window.__e = [];
new PerformanceObserver(function (l) {
  l.getEntries().forEach(function (en) {
    if (window.__e.length < 4000) window.__e.push({
      name: en.name,
      start: en.startTime,
      pStart: en.processingStart,
      pEnd: en.processingEnd,
      dur: en.duration
    });
  });
}).observe({ type: 'event', buffered: true, durationThreshold: 0 });
"""


def drive(page, laps=2):
    page.goto(PAGE)
    page.wait_for_timeout(250)
    page.evaluate(CAP)
    for lap in range(laps):
        for i in range(40):
            a = 2 * math.pi * i / 40
            page.mouse.move(470 + 165 * math.cos(a), 300 + 115 * math.sin(a))
            page.wait_for_timeout(12)
        page.click('#btn'); page.wait_for_timeout(100)
        page.click('#field'); page.wait_for_timeout(80)
        page.type('#field', 'timing check one two three ')
        page.wait_for_timeout(300)
    return page.evaluate('window.__e')


def analyse(label, entries):
    bad = [e for e in entries if e['pStart'] < e['start']]
    deltas = [e['start'] - e['pStart'] for e in bad]
    by_name = {}
    for e in bad:
        by_name[e['name']] = by_name.get(e['name'], 0) + 1
    print('%-34s entries=%-5s inverted=%-5s (%.1f%%)'
          % (label, len(entries), len(bad), 100 * len(bad) / max(1, len(entries))))
    if bad:
        print('%-34s   inversion size: min %.2fms  median %.2fms  max %.2fms'
              % ('', min(deltas), statistics.median(deltas), max(deltas)))
        print('%-34s   by event type: %s' % ('', json.dumps(by_name)))
        w = max(bad, key=lambda e: e['start'] - e['pStart'])
        print('%-34s   worst: %s start=%.2f processingStart=%.2f  (handler ran %.2fms BEFORE the event)'
              % ('', w['name'], w['start'], w['pStart'], w['start'] - w['pStart']))
    print()


with sync_playwright() as pw:
    for mode, hl in [('STOCK Chromium headless', True), ('STOCK Chromium headed', False)]:
        b = pw.chromium.launch(headless=hl, args=['--no-sandbox'])
        try:
            analyse(mode, drive(b.new_page()))
        finally:
            b.close()

for hz in (False, True):
    for hl in (True, False):
        b = launch(headless=hl, humanize=hz)
        try:
            analyse('CLOAK humanize=%-5s %s' % (hz, 'headless' if hl else 'headed'),
                    drive(b.new_page()))
        finally:
            b.close()
