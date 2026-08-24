#!/usr/bin/env python3
"""Open a demo page inside a visible CloakBrowser window and drive it the way
automation drives a browser, so you can watch the verdict turn red.

    python demo/run-in-cloakbrowser.py pointer      pointer-timeline.html
    python demo/run-in-cloakbrowser.py causality    event-causality.html
    python demo/run-in-cloakbrowser.py both         one after the other

Open the same pages in your own browser for comparison. They stay green.

Requires: pip install cloakbrowser playwright
"""
import math
import pathlib
import sys
import time

import pathlib as _pl
HERE = _pl.Path(__file__).resolve().parent

PAGES = {
    'pointer': HERE / 'pointer-timeline.html',
    'causality': HERE / 'event-causality.html',
}

PHRASES = [
    'the quick brown fox jumps over the lazy dog ',
    'a handler cannot run before its own event ',
    'checking input authenticity one two three ',
]


def drive(page, laps=3):
    """Move, click and type. Covers what both demo pages measure."""
    pad = None
    try:
        pad = page.locator('#pad').bounding_box()
    except Exception:
        pass

    for lap in range(1, laps + 1):
        # pointer movement, which feeds the coalesced-sample check
        cx, cy = (pad['x'] + pad['width'] / 2, pad['y'] + pad['height'] / 2) if pad else (480, 400)
        span = min(pad['width'], pad['height']) / 2 - 8 if pad else 150
        for i in range(30):
            a = 2 * math.pi * i / 30
            page.mouse.move(cx + span * math.cos(a) * 1.6, cy + span * math.sin(a))
            page.wait_for_timeout(12)

        # clicks and keystrokes, which feed the event-timing check
        for sel in ('#btn',):
            try:
                for _ in range(3):
                    page.click(sel)
                    page.wait_for_timeout(80)
            except Exception:
                pass
        try:
            page.click('#typebox')
            page.wait_for_timeout(80)
            page.type('#typebox', PHRASES[(lap - 1) % len(PHRASES)])
        except Exception:
            pass
        page.wait_for_timeout(300)

        try:
            print('  lap %d  ->  %s' % (lap, page.inner_text('#vtitle')))
        except Exception:
            pass


def run(which):
    from cloakbrowser import launch

    path = PAGES[which]
    if not path.exists():
        sys.exit('missing page: %s' % path)

    print('\n=== %s ===' % path.name)
    print('opening in CloakBrowser...')

    try:
        browser = launch(headless=False, humanize=False)
    except Exception as exc:
        if 'session limit' in str(exc).lower():
            print('\n  CloakBrowser reports its session limit is reached.')
            print('  A free licence allows one browser at a time, and a seat can stay')
            print('  held for a few minutes after a previous run ends.')
            print('\n  Check with:  cloakbrowser info      (look for "Sessions:")')
            print('  Wait until it reads 0 seats, then run this again.')
            return
        raise
    try:
        page = browser.new_page()
        page.goto(path.resolve().as_uri())
        page.wait_for_timeout(1200)
        drive(page)

        print('\nWindow is open. You can also type in it yourself.')
        print('Press Enter here to close it.')
        try:
            input()
        except EOFError:
            time.sleep(15)
    finally:
        browser.close()


def main():
    which = sys.argv[1].lower() if len(sys.argv) > 1 else 'both'
    if which == 'both':
        run('pointer')
        run('causality')
    elif which in PAGES:
        run(which)
    else:
        sys.exit('usage: run-in-cloakbrowser.py [pointer|causality|both]')


if __name__ == '__main__':
    main()
