#!/usr/bin/env python3
"""Characterise a recorded input stream. The question is not 'is this fast or slow'
but 'what SHAPE is the distribution' — a uniform distribution over a bounded window
is not something a human hand produces."""
import json, math, pathlib, sys, collections

def stats(xs):
    n = len(xs)
    if n < 2: return None
    m = sum(xs)/n
    var = sum((x-m)**2 for x in xs)/n
    sd = math.sqrt(var)
    if sd == 0: return dict(n=n, mean=m, sd=0, skew=0, exkurt=0, lo=min(xs), hi=max(xs), median=m)
    skew = sum(((x-m)/sd)**3 for x in xs)/n
    kurt = sum(((x-m)/sd)**4 for x in xs)/n - 3.0
    s = sorted(xs)
    return dict(n=n, mean=m, sd=sd, skew=skew, exkurt=kurt,
                lo=s[0], hi=s[-1], median=s[n//2])

def ks_uniform(xs):
    """Max deviation between the empirical CDF and Uniform(min,max). Small = uniform."""
    s = sorted(xs); n = len(s); a, b = s[0], s[-1]
    if b == a or n < 5: return None
    d = 0.0
    for i, x in enumerate(s):
        f = (x - a) / (b - a)
        d = max(d, abs((i+1)/n - f), abs(f - i/n))
    return d

def report(path):
    d = json.loads(pathlib.Path(path).read_text())
    ev = d['events']
    print(f"\n{'='*74}\n{path}   humanize={d['humanize']} headless={d['headless']}  dpr={d['meta']['dpr']}\n{'='*74}")
    kinds = collections.Counter(e['t'] for e in ev)
    print('event counts:', dict(kinds))

    # ---- keystrokes ----
    kd = [e for e in ev if e['t'] == 'keydown']
    ku = [e for e in ev if e['t'] == 'keyup']
    iki = [round(kd[i+1]['ts'] - kd[i]['ts'], 3) for i in range(len(kd)-1)]
    iki = [x for x in iki if 0 < x < 400]           # drop the injected long pauses
    pend = {}
    dwell = []
    for e in ev:
        if e['t'] == 'keydown': pend[e['code']] = e['ts']
        elif e['t'] == 'keyup' and e['code'] in pend:
            dwell.append(round(e['ts'] - pend.pop(e['code']), 3))
    if iki:
        s = stats(iki)
        print(f"\nINTER-KEYSTROKE INTERVAL (ms)  n={s['n']}")
        print(f"  range {s['lo']:.1f}–{s['hi']:.1f}  mean {s['mean']:.1f}  median {s['median']:.1f}  sd {s['sd']:.1f}")
        print(f"  skew {s['skew']:+.3f}   excess kurtosis {s['exkurt']:+.3f}")
        print(f"  sd if perfectly uniform over that range: {(s['hi']-s['lo'])/math.sqrt(12):.1f}")
        print(f"  KS distance vs Uniform(min,max): {ks_uniform(iki):.4f}   (uniform≈0, human lognormal≫0)")
    if dwell:
        s = stats(dwell)
        print(f"\nKEY DWELL / HOLD TIME (ms)  n={s['n']}")
        print(f"  range {s['lo']:.1f}–{s['hi']:.1f}  mean {s['mean']:.1f}  median {s['median']:.1f}  sd {s['sd']:.1f}")
        print(f"  skew {s['skew']:+.3f}   excess kurtosis {s['exkurt']:+.3f}")
        print(f"  KS distance vs Uniform(min,max): {ks_uniform(dwell):.4f}")

    # ---- mouse ----
    mm = [e for e in ev if e['t'] == 'mousemove']
    if mm:
        xs = [e['x'] for e in mm]; ys = [e['y'] for e in mm]
        allint = all(float(v).is_integer() for v in xs+ys)
        frac = sum(1 for v in xs+ys if not float(v).is_integer())
        print(f"\nMOUSE MOVE  n={len(mm)}")
        print(f"  all coordinates integral: {allint}   fractional samples: {frac}/{len(xs)*2}")
        gaps = [round(mm[i+1]['ts'] - mm[i]['ts'], 3) for i in range(len(mm)-1)]
        gaps = [g for g in gaps if 0 <= g < 200] or [0]
        near0 = sum(1 for g in gaps if g < 1.0)
        print(f"  inter-move gap: n={len(gaps)} median {sorted(gaps)[len(gaps)//2]:.2f}ms"
              f"  <1ms: {near0} ({100*near0/len(gaps):.0f}%)")
        h = collections.Counter(int(g) for g in gaps)
        print('  gap histogram (ms:count):', dict(sorted(h.items())[:16]))
        print(f"  screenX==clientX on every event: {all(e['sx']==e['x'] for e in mm)}")
        print(f"  distinct pointer pressure values: {sorted({e['pressure'] for e in ev if e['t'].startswith('pointer') and e['pressure'] is not None})}")
        print(f"  coalesced-event counts seen: {dict(collections.Counter(e['coal'] for e in ev if e['t']=='pointermove'))}")

    # ---- wheel ----
    wh = [e for e in ev if e['t'] == 'wheel']
    if wh:
        dys = [e['dy'] for e in wh]
        s = stats([abs(v) for v in dys])
        print(f"\nWHEEL  n={len(wh)}")
        print(f"  |deltaY| range {s['lo']}–{s['hi']}  mean {s['mean']:.1f}  distinct values: {len(set(dys))}")
        print(f"  all deltaY integral: {all(float(v).is_integer() for v in dys)}")
        print(f"  multiples of 100: {sum(1 for v in dys if v and abs(v)%100==0)}/{len(dys)}"
              f"   multiples of 120: {sum(1 for v in dys if v and abs(v)%120==0)}/{len(dys)}")
        print(f"  deltaMode values: {sorted(set(e['dmode'] for e in wh))}")
        print(f"  KS vs Uniform: {ks_uniform([abs(v) for v in dys])}")
        wg = [round(wh[i+1]['ts']-wh[i]['ts'],2) for i in range(len(wh)-1)]
        wg = [g for g in wg if 0 <= g < 200]
        if wg:
            ws = stats(wg)
            print(f"  inter-wheel gap: median {ws['median']:.1f}ms range {ws['lo']:.1f}–{ws['hi']:.1f}"
                  f"  KS vs Uniform {ks_uniform(wg):.4f}")

for p in sys.argv[1:]:
    if pathlib.Path(p).exists(): report(p)
