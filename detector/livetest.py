#!/usr/bin/env python3
"""Run the detector live against CloakBrowser (humanize on/off) and stock Chromium."""
import pathlib, sys, math, random
sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from playwright.sync_api import sync_playwright
from cloakbrowser import launch

DET = pathlib.Path('detector/detect.js').read_text()
PAGE = pathlib.Path('behavior/recorder.html').resolve().as_uri()

def exercise(page):
    page.goto(PAGE); page.wait_for_timeout(300)
    page.add_script_tag(content=DET)
    page.evaluate("window.__d = CloakDetect.observe()")
    for i in range(34):
        a = random.random() * 2 * math.pi
        page.mouse.move(500 + 180*math.cos(a), 300 + 120*math.sin(a))
        page.wait_for_timeout(18)
    page.click('#btn'); page.wait_for_timeout(150)
    page.click('#field'); page.wait_for_timeout(150)
    page.type('#field', 'the quick brown fox jumps over the lazy dog again')
    page.wait_for_timeout(300)
    try:
        page.click('#target')       # far element -> humanized scroll path
    except Exception:
        pass
    page.wait_for_timeout(400)
    return page.evaluate("window.__d.evaluate()")

def show(label, r):
    print('\n=== %s ===' % label)
    print('  verdict: %-18s score: %-4s checks run: %s/%s' % (
        r['verdict'], r['score'], r['checksRun'], len(r['checks'])))
    for c in r['checks']:
        m = 'FAIL' if c['status'] == 'fail' else ('pass' if c['status'] == 'pass' else ' -- ')
        print('   [%s] %-20s %-15s %s' % (m, c['id'], c['kind'], c['detail']))

for hz in (True, False):
    for hl in (False,):
        b = launch(headless=hl, humanize=hz)
        try:
            show('CloakBrowser v151  humanize=%s headed' % hz, exercise(b.new_page()))
        finally:
            b.close()

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=False, args=['--no-sandbox'])
    try:
        show('STOCK Chromium 151 headed (control)', exercise(b.new_page()))
    finally:
        b.close()
