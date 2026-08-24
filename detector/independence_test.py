#!/usr/bin/env python3
"""Are the two findings the same defect wearing two hats?

Decisive test: drive KEYBOARD ONLY, with no pointer movement at all.

Keyboard events have no getCoalescedEvents() list, so the first check has
nothing to examine. If the second check still fires under those conditions, it
cannot be a restatement of the first.
"""
import json, math, pathlib, sys

sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from cloakbrowser import launch

PAGE = (pathlib.Path(__file__).parent.parent / 'behavior' / 'recorder.html').resolve().as_uri()

CAP = """
window.__r = { coalLists: 0, coalBad: 0, etN: 0, etBad: 0, etByType: {} };

addEventListener('pointermove', function (e) {
  var l = null;
  try { l = e.getCoalescedEvents ? e.getCoalescedEvents() : null; } catch (x) {}
  if (!l || l.length < 2) return;
  window.__r.coalLists++;
  for (var i = 1; i < l.length; i++)
    if (l[i].timeStamp < l[i-1].timeStamp) { window.__r.coalBad++; break; }
}, true);

new PerformanceObserver(function (list) {
  list.getEntries().forEach(function (en) {
    window.__r.etN++;
    if (en.startTime - en.processingStart > 0.05) {
      window.__r.etBad++;
      window.__r.etByType[en.name] = (window.__r.etByType[en.name] || 0) + 1;
    }
  });
}).observe({ type: 'event', buffered: true, durationThreshold: 0 });
"""

TEXT = ('the quick brown fox jumps over the lazy dog while seventeen travellers '
        'waited quietly beside the harbour for a ferry that never arrived ')


def run(label, keyboard_only):
    b = launch(headless=True, humanize=False)
    try:
        p = b.new_page()
        p.goto(PAGE)
        p.wait_for_timeout(300)
        p.evaluate(CAP)

        if keyboard_only:
            # focus without moving the pointer around
            p.focus('#field')
            p.wait_for_timeout(150)
            p.keyboard.type(TEXT)
        else:
            for i in range(40):
                a = 2 * math.pi * i / 40
                p.mouse.move(470 + 165 * math.cos(a), 300 + 115 * math.sin(a))
                p.wait_for_timeout(12)

        p.wait_for_timeout(600)
        r = p.evaluate('window.__r')
    finally:
        b.close()

    print('%-28s coalesced lists=%-5s out-of-order=%-5s | eventTiming n=%-5s inverted=%-5s (%s)'
          % (label, r['coalLists'], r['coalBad'], r['etN'], r['etBad'],
             ('%.0f%%' % (100 * r['etBad'] / r['etN'])) if r['etN'] else '-'))
    if r['etByType']:
        print('%-28s   inverted by type: %s' % ('', json.dumps(r['etByType'])))
    return r


print('CloakBrowser v151, humanize off\n')
kb = run('KEYBOARD ONLY (no mouse)', True)
ms = run('MOUSE ONLY (no typing)', False)

print()
print('Check 1 (coalesced ordering) needs pointer movement:')
print('   keyboard-only run gave it %s lists to examine' % kb['coalLists'])
print('Check 2 (event causality) under keyboard-only conditions:')
print('   %s of %s events inverted' % (kb['etBad'], kb['etN']))
print()
if kb['coalLists'] == 0 and kb['etBad'] > 0:
    print('=> The second check fires where the first cannot look at all.')
    print('   They are not the same defect.')
elif kb['etBad'] == 0:
    print('=> The second check did NOT fire without pointer movement.')
    print('   That would point to a shared cause. Worth investigating further.')
