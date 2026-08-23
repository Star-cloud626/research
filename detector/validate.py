#!/usr/bin/env python3
"""Validation matrix: how often does the detector fire on CloakBrowser, and does
it ever fire on a real browser engine?"""
import json, math, pathlib, random, sys, collections
sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from playwright.sync_api import sync_playwright
from cloakbrowser import launch

DET = pathlib.Path('detector/detect.js').read_text()
PAGE = pathlib.Path('behavior/recorder.html').resolve().as_uri()

def exercise(page, keys=True):
    page.goto(PAGE); page.wait_for_timeout(250)
    page.add_script_tag(content=DET)
    page.evaluate("window.__d = CloakDetect.observe()")
    for i in range(30):
        a = random.random() * 2 * math.pi
        page.mouse.move(480 + 170*math.cos(a), 300 + 110*math.sin(a))
        page.wait_for_timeout(16)
    if keys:
        page.click('#field'); page.wait_for_timeout(120)
        page.type('#field', 'the quick brown fox jumps over the lazy dog again and again')
        page.wait_for_timeout(250)
    return page.evaluate("window.__d.evaluate()")

rows = []
def record(label, r):
    rows.append((label, r['verdict'], r['score'], r['failed']))
    print('  %-46s %-17s %-4s %s' % (label, r['verdict'], r['score'], ','.join(r['failed']) or '-'))

print('CLOAKBROWSER v151')
for headless in (False, True):
    for hz in (False, True):
        for k in range(2):
            seed = random.randint(10000, 99999)
            b = launch(headless=headless, humanize=hz, args=['--fingerprint=%d' % seed])
            try:
                lbl = 'headed' if not headless else 'headless'
                record('%s humanize=%-5s seed=%s' % (lbl, hz, seed), exercise(b.new_page()))
            except Exception as e:
                print('   failed:', repr(e)[:80])
            finally:
                b.close()

print('\nCLOAKBROWSER with explicit --window-position (headless)')
for pos in ('300,200', '700,150'):
    b = launch(headless=True, humanize=True,
               args=['--window-position=%s' % pos, '--window-size=1100,800'])
    try:
        record('headless --window-position=%s' % pos, exercise(b.new_page()))
    except Exception as e:
        print('   failed:', repr(e)[:80])
    finally:
        b.close()

print('\nSTOCK CHROMIUM 151 (control - a genuine browser engine)')
with sync_playwright() as pw:
    for headless in (False, True):
        for k in range(2):
            b = pw.chromium.launch(headless=headless, args=['--no-sandbox'])
            try:
                record('stock %s run %d' % ('headed' if not headless else 'headless', k+1),
                       exercise(b.new_page()))
            except Exception as e:
                print('   failed:', repr(e)[:80])
            finally:
                b.close()

print('\n' + '='*72)
cloak = [r for r in rows if not r[0].startswith('stock')]
stock = [r for r in rows if r[0].startswith('stock')]
hit = sum(1 for r in cloak if r[1] == 'synthetic-input')
sus = sum(1 for r in cloak if r[1] == 'suspect')
fp  = sum(1 for r in stock if r[1] in ('synthetic-input', 'suspect'))
print('CloakBrowser flagged synthetic-input : %d/%d' % (hit, len(cloak)))
print('CloakBrowser flagged suspect         : %d/%d' % (sus, len(cloak)))
print('Stock Chromium flagged (any)         : %d/%d' % (fp, len(stock)))
c = collections.Counter(f for r in cloak for f in r[3])
print('checks that fired on CloakBrowser    :', dict(c))
