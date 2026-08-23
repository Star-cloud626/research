#!/usr/bin/env python3
"""Open the Pointer Timeline page inside a visible CloakBrowser window and drive
the mouse the way automation actually drives it, so you can watch the banner
turn red.

    .venv/bin/python detector/demo_live.py                 # local page
    .venv/bin/python detector/demo_live.py <url>           # any URL

The window stays open until you press Enter, so you can show it to someone.
"""
import math, pathlib, sys, time

sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from cloakbrowser import launch

LOCAL = pathlib.Path(__file__).parent.parent / 'collect' / 'pointer-timeline.html'


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else LOCAL.resolve().as_uri()
    print('opening:', target)

    browser = launch(headless=False, humanize=False)
    try:
        page = browser.new_page()
        page.goto(target)
        page.wait_for_timeout(1200)

        print('driving the mouse... watch the banner')
        cx, cy = 480, 420
        for lap in range(6):
            for i in range(40):
                a = 2 * math.pi * i / 40
                r = 150 + 40 * math.sin(a * 3)
                page.mouse.move(cx + r * math.cos(a), cy + r * math.sin(a))
                page.wait_for_timeout(12)
            try:
                verdict = page.inner_text('#vtitle')
                seen = page.inner_text('#cSeen')
                bad = page.inner_text('#cBad')
                print('  lap %d  ->  %-28s  checked=%-5s backwards=%s' % (lap + 1, verdict, seen, bad))
            except Exception:
                pass

        print('\nWindow is still open. Press Enter here to close it.')
        try:
            input()
        except EOFError:
            time.sleep(20)
    finally:
        browser.close()


if __name__ == '__main__':
    main()
