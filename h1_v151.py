#!/usr/bin/env python3
"""Hypothesis #1 on v151: does any driver-derived value fail to track the
claimed GPU identity?

A: 10 random seeds, headless   -> what moves with the seed, what is pinned
B: 3 seeds, headed             -> headed adds --ignore-gpu-blocklist
C: one seed x 3 personas       -> do limits track the claimed platform
D: stock Chromium 151 control  -> what the real driver on this host reports
"""
import json, pathlib, random, sys
sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from run_seeds import PROBE, _local_server
from cloakbrowser import launch
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/home/star/workspace/cloakbrowser/research/runs/v151')
OUT.mkdir(parents=True, exist_ok=True)

def grab(page):
    return page.evaluate(PROBE)

def cloak(url, headless, args):
    b = launch(headless=headless, args=args)
    try:
        p = b.new_page(); p.goto(url); return grab(p)
    finally:
        b.close()

data = {'seeds_headless': [], 'seeds_headed': [], 'platforms': {}, 'stock': {}}

with _local_server() as url:
    for i in range(10):
        s = random.randint(10000, 99999)
        print(f'  headless seed {s} ({i+1}/10)', flush=True)
        data['seeds_headless'].append({'seed': s, 'probe': cloak(url, True, [f'--fingerprint={s}'])})

    for i in range(3):
        s = random.randint(10000, 99999)
        print(f'  headed seed {s} ({i+1}/3)', flush=True)
        try:
            data['seeds_headed'].append({'seed': s, 'probe': cloak(url, False, [f'--fingerprint={s}'])})
        except Exception as e:
            print('   headed failed:', repr(e)[:120])

    for plat in ['windows', 'macos', 'linux']:
        print(f'  persona {plat}', flush=True)
        data['platforms'][plat] = cloak(url, True, [
            '--no-sandbox', '--fingerprint=12345', f'--fingerprint-platform={plat}'])

with _local_server() as url, sync_playwright() as pw:
    for mode, hl in [('headless', True), ('headed', False)]:
        try:
            b = pw.chromium.launch(headless=hl, args=['--no-sandbox'])
            p = b.new_page(); p.goto(url); data['stock'][mode] = grab(p); b.close()
        except Exception as e:
            print(f'  stock {mode} failed:', repr(e)[:120])

(OUT / 'h1.json').write_text(json.dumps(data, indent=2))
print('saved', OUT / 'h1.json')
