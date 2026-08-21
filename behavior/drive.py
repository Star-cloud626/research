#!/usr/bin/env python3
"""Drive CloakBrowser's humanize layer over the recorder page and dump the raw
event stream. Run twice: once with humanize on, once off, for comparison."""
import json, pathlib, sys, time
sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from run_seeds import _local_server
from cloakbrowser import launch

TEXT = ("The quick brown fox jumps over the lazy dog while seventeen hungry "
        "travellers waited quietly beside the harbour for a ferry that never "
        "arrived on schedule despite repeated assurances from the operator")

def run(humanize, headless, out_path, preset="default"):
    kw = dict(headless=headless, humanize=humanize)
    if humanize:
        kw['human_preset'] = preset
    b = launch(**kw)
    try:
        page = b.new_page()
        page.goto(pathlib.Path('behavior/recorder.html').resolve().as_uri())
        page.wait_for_timeout(400)

        page.click('#btn')                       # move + click
        page.wait_for_timeout(250)
        page.click('#field')                     # move + click into input
        page.wait_for_timeout(250)
        page.type('#field', TEXT)                # long typing sample
        page.wait_for_timeout(400)
        try:
            page.click('#target')                # forces a scroll to reach it
        except Exception as e:
            print('  scroll/click failed:', repr(e)[:90])
        page.wait_for_timeout(600)

        ev = page.evaluate('window.__ev')
        meta = page.evaluate("({dpr: devicePixelRatio, iw: innerWidth, ih: innerHeight,"
                             " sw: screen.width, sh: screen.height, sx: screenX, sy: screenY})")
        pathlib.Path(out_path).write_text(json.dumps(
            {'humanize': humanize, 'headless': headless, 'preset': preset,
             'meta': meta, 'text_len': len(TEXT), 'events': ev}, indent=1))
        print(f'  {out_path}: {len(ev)} events')
    finally:
        b.close()

if __name__ == '__main__':
    pathlib.Path('runs/behavior').mkdir(parents=True, exist_ok=True)
    with _local_server():
        print('humanize=True, headless')
        run(True,  True,  'runs/behavior/human-headless.json')
        print('humanize=True, headed')
        try: run(True, False, 'runs/behavior/human-headed.json')
        except Exception as e: print('  headed failed:', repr(e)[:100])
        print('humanize=False, headless (plain Playwright control)')
        run(False, True,  'runs/behavior/plain-headless.json')
