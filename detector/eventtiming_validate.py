#!/usr/bin/env python3
"""Validation matrix for the Event Timing causality check."""
import collections, json, math, pathlib, random, sys

sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from playwright.sync_api import sync_playwright
from cloakbrowser import launch

DET = (pathlib.Path(__file__).parent / 'eventtiming-detect.js').read_text()
PAGE = (pathlib.Path(__file__).parent.parent / 'behavior' / 'recorder.html').resolve().as_uri()


def exercise(page):
    page.goto(PAGE)
    page.wait_for_timeout(250)
    page.add_script_tag(content=DET)
    page.evaluate('window.__t = EventTimingCheck.observe()')
    for lap in range(2):
        for i in range(26):
            a = 2 * math.pi * i / 26
            page.mouse.move(470 + 160 * math.cos(a), 300 + 110 * math.sin(a))
            page.wait_for_timeout(12)
        page.click('#btn'); page.wait_for_timeout(90)
        page.click('#field'); page.wait_for_timeout(70)
        page.type('#field', 'causality check one two three ')
        page.wait_for_timeout(260)
    return page.evaluate('window.__t.evaluate()')


rows = []


def record(label, r):
    rows.append((label, r['verdict']))
    print('  %-42s %-17s entries=%-5s inverted=%-5s rate=%-6s worst=%s'
          % (label, r['verdict'], r.get('entries', '-'), r.get('inverted', '-'),
             (str(r.get('rate', '-')) + '%') if 'rate' in r else '-',
             (str(r.get('worstMs', '-')) + 'ms') if 'worstMs' in r else '-'))


print('CLOAKBROWSER v151')
for headless in (False, True):
    for hz in (False, True):
        for k in range(2):
            seed = random.randint(10000, 99999)
            b = launch(headless=headless, humanize=hz, args=['--fingerprint=%d' % seed])
            try:
                record('%s humanize=%-5s seed=%s'
                       % ('headed' if not headless else 'headless', hz, seed),
                       exercise(b.new_page()))
            except Exception as e:
                print('   failed:', repr(e)[:80])
            finally:
                b.close()

print('\nSTOCK CHROMIUM 151 (control, driven identically)')
with sync_playwright() as pw:
    for headless in (False, True):
        for k in range(3):
            b = pw.chromium.launch(headless=headless, args=['--no-sandbox'])
            try:
                record('stock %s run %d' % ('headed' if not headless else 'headless', k + 1),
                       exercise(b.new_page()))
            except Exception as e:
                print('   failed:', repr(e)[:80])
            finally:
                b.close()

print('\n' + '=' * 74)
cloak = [r for r in rows if not r[0].startswith('stock')]
stock = [r for r in rows if r[0].startswith('stock')]
print('CloakBrowser flagged synthetic-input : %d/%d'
      % (sum(1 for r in cloak if r[1] == 'synthetic-input'), len(cloak)))
print('Stock Chromium flagged               : %d/%d'
      % (sum(1 for r in stock if r[1] == 'synthetic-input'), len(stock)))
