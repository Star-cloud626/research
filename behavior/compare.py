#!/usr/bin/env python3
"""Side-by-side: real Chrome sample vs CloakBrowser, in the sampler schema."""
import json, math, pathlib, sys, collections

def load(p): return json.loads(pathlib.Path(p).read_text())

def med(xs): 
    s = sorted(xs); return s[len(s)//2] if s else None

R = load('mousetest.json')
C = load('runs/behavior/sampler-humanize-True.json')

print("REAL  :", R['env']['userAgent'][:66])
print("        dpr=%s  window %sx%s at screen(%s,%s)" % (
    R['env']['dpr'], R['env']['innerW'], R['env']['innerH'],
    R['env']['windowScreenX'], R['env']['windowScreenY']))
print("CLOAK :", C['env']['userAgent'][:66])
print("        dpr=%s  window %sx%s at screen(%s,%s)" % (
    C['env']['dpr'], C['env']['innerW'], C['env']['innerH'],
    C['env']['windowScreenX'], C['env']['windowScreenY']))

rp, cp = R['pointer'], C['pointer']
print("\n%-32s %-26s %-26s" % ("POINTER", "real Chrome", "CloakBrowser"))
rows = [
  ("samples", rp['n'], cp['n']),
  ("zeroDelta %", "%.2f%%" % rp['zeroDeltaPct'], "%.2f%%" % cp['zeroDeltaPct']),
  ("max identical-coord run", rp['maxIdenticalRun'], cp['maxIdenticalRun']),
  ("fractional coords", "%d / %d (%.1f%%)" % (rp['fractionalCoords'], rp['n'],
      100*rp['fractionalCoords']/rp['n']),
   "%d / %d (%.1f%%)" % (cp['fractionalCoords'], cp['n'], 100*cp['fractionalCoords']/cp['n'])),
  ("coalesced histogram", json.dumps(rp['coalescedHistogram']), json.dumps(cp['coalescedHistogram'])),
  ("pressures", rp['pressures'], cp['pressures']),
]
for a,b,c in rows: print("%-32s %-26s %-26s" % (a,b,c))

# coalesced overlap
rh = {int(k):v for k,v in rp['coalescedHistogram'].items()}
ch = {int(k):v for k,v in cp['coalescedHistogram'].items()}
rlow = sum(v for k,v in rh.items() if k <= 2); rtot = sum(rh.values())
clow = sum(v for k,v in ch.items() if k <= 2); ctot = sum(ch.values())
print("  coalesced <= 2 :  real %d/%d (%.1f%%)   cloak %d/%d (%.1f%%)" % (
    rlow, rtot, 100*rlow/rtot, clow, ctot, 100*clow/ctot))

print("\nSCREEN-COORDINATE CONSISTENCY   (rule: |(screenX-clientX) - window.screenX| should be small)")
rx = sorted(rp['screenMinusClientX']); cx = cp['screenMinusClientX']
print("  real  : window.screenX=%-6s  offset=%.1f  ->  gap %.1f px" % (
    R['env']['windowScreenX'], rx[0], rx[0]-R['env']['windowScreenX']))
print("  cloak : window.screenX=%-6s  offset=%.1f  ->  gap %.1f px" % (
    C['env']['windowScreenX'], cx[0], cx[0]-C['env']['windowScreenX']))
ry = sorted(rp['screenMinusClientY'])
print("  real  : window.screenY=%-6s  offset=%.1f  ->  implied chrome %.1f px" % (
    R['env']['windowScreenY'], ry[0], ry[0]-R['env']['windowScreenY']))
print("  cloak : window.screenY=%-6s  offset=%.1f  ->  implied chrome %.1f px" % (
    C['env']['windowScreenY'], cp['screenMinusClientY'][0],
    cp['screenMinusClientY'][0]-C['env']['windowScreenY']))

rw, cw = R['wheel'], C['wheel']
print("\n%-32s %-26s %-26s" % ("WHEEL", "real Chrome", "CloakBrowser"))
print("%-32s %-26s %-26s" % ("events", rw['n'], cw['n']))
print("%-32s %-26s %-26s" % ("distinct deltaY", sorted(set(rw['deltaYValues']))[:6],
                             sorted(set(cw['deltaYValues']))[:6]))
print("%-32s %-26s %-26s" % ("multiples of 100", "%d/%d" % (rw['multiplesOf100'], rw['n']),
                             "%d/%d" % (cw['multiplesOf100'], cw['n'])))
print("%-32s %-26s %-26s" % ("all integral", rw['allIntegral'], cw['allIntegral']))
rwd = {w['wdy'] for w in rw['raw']}; cwd = {w['wdy'] for w in cw['raw']}
print("%-32s %-26s %-26s" % ("distinct wheelDeltaY", sorted(rwd)[:6], sorted(cwd)[:6]))

rk, ck = R['keyboard'], C['keyboard']
rd = [d for d in rk['dwellMs'] if 5 < d < 500]
cd = [d for d in ck['dwellMs'] if 5 < d < 500]
print("\n%-32s %-26s %-26s" % ("KEYBOARD", "real Chrome", "CloakBrowser"))
print("%-32s %-26s %-26s" % ("dwell samples (5-500ms)", len(rd), len(cd)))
print("%-32s %-26s %-26s" % ("dwell median", "%.1f ms" % med(rd), "%.1f ms" % med(cd)))
print("%-32s %-26s %-26s" % ("dwell range", "%.1f - %.1f" % (min(rd), max(rd)),
                             "%.1f - %.1f" % (min(cd), max(cd))))
over = [d for d in cd if d >= min(rd)]
print("  cloak dwells falling inside the real range: %d/%d (%.0f%%)" % (
    len(over), len(cd), 100*len(over)/len(cd)))
