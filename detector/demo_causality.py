#!/usr/bin/env python3
"""Open the Event Causality page in a visible CloakBrowser window and drive it
the way automation does, so you can watch the banner turn red.

    .venv/bin/python detector/demo_causality.py           # local page
    .venv/bin/python detector/demo_causality.py <url>     # published page

This check gets most of its signal from keystrokes, so the script types as well
as clicking and moving. The window stays open until you press Enter.
"""
import math, pathlib, sys, time

sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from cloakbrowser import launch

LOCAL = pathlib.Path(__file__).parent.parent / 'collect' / 'event-causality.html'

PHRASES = [
    'the quick brown fox jumps over the lazy dog ',
    'causality check one two three four five ',
    'a handler cannot run before its own event ',
]


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else LOCAL.resolve().as_uri()
    print('opening:', target)

    browser = launch(headless=False, humanize=False)
    try:
        page = browser.new_page()
        page.goto(target)
        page.wait_for_timeout(1200)

        pad = page.locator('#pad').bounding_box()

        for lap, phrase in enumerate(PHRASES, 1):
            # pointer movement over the pad
            if pad:
                for i in range(20):
                    a = 2 * math.pi * i / 20
                    page.mouse.move(pad['x'] + pad['width'] / 2 + 55 * math.cos(a),
                                    pad['y'] + pad['height'] / 2 + 30 * math.sin(a))
                    page.wait_for_timeout(12)
            # clicks
            for _ in range(3):
                page.click('#btn')
                page.wait_for_timeout(80)
            # keystrokes, which is where the effect shows most
            page.click('#typebox')
            page.wait_for_timeout(80)
            page.type('#typebox', phrase)
            page.wait_for_timeout(350)

            print('  lap %d  ->  %-28s events=%-5s inverted=%-5s rate=%-7s worst=%s'
                  % (lap, page.inner_text('#vtitle'), page.inner_text('#cN'),
                     page.inner_text('#cBad'), page.inner_text('#cPct'),
                     page.inner_text('#cWorst')))

        print('\nWindow is still open. You can type in it yourself to add more events.')
        print('Press Enter here to close it.')
        try:
            input()
        except EOFError:
            time.sleep(20)
    finally:
        browser.close()


if __name__ == '__main__':
    main()
