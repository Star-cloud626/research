#!/usr/bin/env python3
"""Show the leak. Launches CloakBrowser, moves the mouse, prints the actual
merged-sample lists it reports, and checks whether they are in time order.

    .venv/bin/python detector/demo.py            # CloakBrowser, humanize off
    .venv/bin/python detector/demo.py humanize   # CloakBrowser, humanize on
    .venv/bin/python detector/demo.py real       # compare against a saved real session
"""
import json, math, pathlib, sys

sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')

PAGE = pathlib.Path(__file__).parent.parent / 'behavior' / 'recorder.html'

CAPTURE = """
window.__lists = [];
addEventListener('pointermove', function (e) {
  var out = [];
  try {
    var list = e.getCoalescedEvents();
    for (var i = 0; i < list.length; i++)
      out.push({ t: +list[i].timeStamp.toFixed(1), x: Math.round(list[i].clientX) });
  } catch (err) {}
  if (out.length > 1 && window.__lists.length < 300)
    window.__lists.push({ parent: +e.timeStamp.toFixed(1), samples: out });
}, true);
"""


def check(lists):
    """A list is valid only if its timestamps never go backwards."""
    bad = []
    for L in lists:
        ts = [s['t'] for s in L['samples']]
        if any(ts[i] < ts[i - 1] for i in range(1, len(ts))):
            bad.append(L)
    return bad


def show_examples(lists, label, limit=3):
    print('\n  %s' % label)
    for L in lists[:limit]:
        print('    event timestamp %s' % L['parent'])
        for i, s in enumerate(L['samples']):
            mark = ''
            if i == 0 and s['t'] == L['parent']:
                mark = '   <-- the event itself, but placed FIRST'
            elif i > 0 and s['t'] < L['samples'][i - 1]['t']:
                mark = '   <-- time goes BACKWARDS here'
            elif i == len(L['samples']) - 1 and s['t'] == L['parent']:
                mark = '   <-- the event itself, correctly placed LAST'
            print('      sample[%d]  t = %-9s x = %-6s%s' % (i, s['t'], s['x'], mark))
        print()


def run_cloakbrowser(humanize):
    from cloakbrowser import launch
    b = launch(headless=True, humanize=humanize)
    try:
        page = b.new_page()
        page.goto(PAGE.resolve().as_uri())
        page.wait_for_timeout(300)
        page.evaluate(CAPTURE)
        for i in range(40):
            a = 2 * math.pi * i / 40
            page.mouse.move(470 + 170 * math.cos(a), 300 + 120 * math.sin(a))
            page.wait_for_timeout(14)
        return page.evaluate('window.__lists')
    finally:
        b.close()


def load_real(path):
    """Pull the ordering counters out of a saved Input Sampler session."""
    d = json.loads(pathlib.Path(path).read_text())
    p = d['pointer']
    return p.get('coalescedListsSeen'), p.get('coalescedOutOfOrder'), p.get('coalescedExample')


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''

    if mode == 'real':
        path = sys.argv[2] if len(sys.argv) > 2 else 'real-fastmouse-ordering.json'
        seen, bad, example = load_real(path)
        print('=' * 68)
        print('REAL CHROME on a real machine  (%s)' % path)
        print('=' * 68)
        if seen is None:
            sys.exit('  That session predates the ordering capture. Re-record it.')
        print('  merged lists recorded      : %s' % seen)
        print('  lists with time going back : %s' % bad)
        if example:
            print('\n  one real list:')
            print('    event timestamp %s' % example['parent']['t'])
            for i, s in enumerate(example['list']):
                mark = '   <-- the event itself, correctly placed LAST' \
                    if s['t'] == example['parent']['t'] else ''
                print('      sample[%d]  t = %-9s x = %-8s%s'
                      % (i, s['t'], round(s['x'], 1), mark))
        print('\n  VERDICT: %s' % ('every list in correct time order' if bad == 0
                                   else '%s lists out of order' % bad))
        return

    humanize = (mode == 'humanize')
    print('=' * 68)
    print('CLOAKBROWSER v151   humanize=%s' % humanize)
    print('=' * 68)
    lists = run_cloakbrowser(humanize)
    bad = check(lists)
    print('  merged lists recorded      : %d' % len(lists))
    print('  lists with time going back : %d' % len(bad))
    show_examples(bad or lists, 'what it actually returned:')
    print('  VERDICT: %s' % ('every list in correct time order' if not bad
                             else '%d of %d lists out of order (%.0f%%)'
                                  % (len(bad), len(lists), 100 * len(bad) / len(lists))))


if __name__ == '__main__':
    main()
