#!/usr/bin/env python3
"""human/mouse.py computes:
       steps = clamp(round(dist / mouse_steps_divisor), mouse_min_steps, mouse_max_steps)
   with defaults divisor=8, min=25, max=80. If the observed event count per move
   matches that formula, the path length carries no information beyond distance,
   and it saturates for anything past 640px."""
import json, math, pathlib, sys
sys.path.insert(0, '/home/star/workspace/cloakbrowser/research')
from cloakbrowser import launch

PAGE = pathlib.Path('behavior/recorder.html').resolve().as_uri()
PAIRS = [(100,100,140,130),(100,100,200,160),(150,150,300,260),(200,200,420,380),
         (120,120,520,460),(100,100,700,600),(80,80,900,700),(60,60,1200,760),
         (100,700,1400,120),(200,100,1500,700),(50,50,1700,760),(900,400,905,405)]

def predict(d, div=8, lo=25, hi=80):
    return max(lo, min(hi, round(d / div)))

def main(preset="default"):
    b = launch(headless=True, humanize=True, human_preset=preset)
    try:
        p = b.new_page(); p.goto(PAGE); p.wait_for_timeout(400)
        rows = []
        for (x0, y0, x1, y1) in PAIRS:
            p.mouse.move(x0, y0); p.wait_for_timeout(120)
            p.evaluate("window.__ev.push({t:'MARK'})")
            p.mouse.move(x1, y1); p.wait_for_timeout(200)
            p.evaluate("window.__ev.push({t:'MARK'})")
            rows.append((x0, y0, x1, y1))
        ev = p.evaluate("window.__ev")
    finally:
        b.close()

    # split the stream on markers; odd-indexed chunks are the measured moves
    chunks, cur = [], []
    for e in ev:
        if e['t'] == 'MARK':
            chunks.append(cur); cur = []
        else:
            cur.append(e)
    chunks.append(cur)
    moves = [c for i, c in enumerate(chunks) if i % 2 == 1]

    print(f"preset={preset}   formula: clamp(round(dist/8), 25, 80)\n")
    print("%-22s %8s %8s %9s %8s" % ("move", "dist", "events", "predicted", "match"))
    hits = 0
    for (x0,y0,x1,y1), ch in zip(rows, moves):
        mm = [e for e in ch if e['t'] == 'mousemove']
        if not mm: continue
        d = math.hypot(x1-x0, y1-y0)
        pred = predict(d)
        n = len(mm)
        ok = abs(n - (pred + 1)) <= 1 or abs(n - pred) <= 1
        hits += ok
        print("%-22s %8.0f %8d %9d %8s" % (f"({x0},{y0})->({x1},{y1})", d, n, pred, "yes" if ok else "no"))
    print(f"\nmatched formula (+/-1 event): {hits}/{len(moves)}")

    sat = [(math.hypot(x1-x0,y1-y0), len([e for e in ch if e['t']=='mousemove']))
           for (x0,y0,x1,y1), ch in zip(rows, moves) if math.hypot(x1-x0,y1-y0) > 640]
    if sat:
        print("moves longer than 640px (formula saturates at 80):")
        for d, n in sat: print("   dist %.0fpx -> %d events" % (d, n))

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else "default")
