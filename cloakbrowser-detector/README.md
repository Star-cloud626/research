# CloakBrowser input detection

Two independent checks that identify CloakBrowser from a web page, using
JavaScript only. Both work against the default configuration, with the
`humanize` option switched off.

Tested against CloakBrowser **v151.0.7922.108.2** (current build as of
24 August 2026), headed and headless, with `humanize` on and off.

---

## The two checks

### 1. Coalesced sample ordering — `detect-input-layer.js`

When a mouse moves faster than the screen refreshes, the browser merges several
positions into one event and keeps the individual samples attached to it. Those
samples must run oldest to newest. Chromium relies on this internally.

CloakBrowser fabricates those samples and places the current event **first**
instead of last, so the timestamps run backwards.

| | result |
|---|---|
| CloakBrowser mouse events failing | **100%** |
| CloakBrowser configurations detected | **10 of 10** |
| Real human sessions, samples checked | 277, **none failed** |
| Stock Chromium runs | **0 of 4** flagged by any contradiction check |

Fires on essentially every mouse movement, so no observation window is needed.

### 2. Event causality — `detect-event-timing.js`

Browsers record when an input event happened and when the page's handler began
running. The handler cannot start first.

CloakBrowser rewrites input event timestamps but leaves the processing marks on
the real clock, so the two stop agreeing and the order inverts.

| | events | inverted |
|---|---|---|
| Stock Chromium, 6 runs, identical driving script | 1176 | **0 (0%)** |
| CloakBrowser, 8 runs | — | **8% to 49%** |

Needs a few dozen events before it will give a verdict.

### They are complementary, not duplicates

Driven with **keyboard only**: check 1 has zero lists to examine, check 2 finds
111 of 266 events inverted.

Driven with **mouse only**: check 2 has zero entries to examine, check 1 finds
40 of 40 lists out of order.

Different APIs, different underlying mistakes. A fix for one does not close the
other. Run `verify/independence-test.py` to reproduce.

---

## Using the checks

Both files are plain JavaScript with no dependencies.

```js
// 1. coalesced sample ordering (plus five supporting checks)
const d = CloakDetect.observe();
// ...let the visitor use the page...
const r = d.evaluate();
// { verdict, score, checksRun, failed, checks }

// 2. event causality
const e = EventTimingCheck.observe();
const s = e.evaluate();
// { verdict, entries, inverted, rate, worstMs, byType, samples }
```

Each check declares what data it needs and reports **insufficient** rather than
guessing. A short or unusual session produces no verdict instead of a wrong one.

`detect-input-layer.js` contains seven checks in total. Two are contradictions
(coalesced ordering, and a window-geometry check), three are statistical, and
one — wheel granularity — I rate weak and would be comfortable dropping.

---

## Seeing it work

Open either page in a browser and use it for a few seconds. Green means real
browser input, red means synthetic.

**In your own browser** — open either file directly. Both stay green.

```
demo/pointer-timeline.html     move the mouse
demo/event-causality.html      type and click
```

**In CloakBrowser** — a driver is included. It opens a visible window and drives
it the way automation does, so you can watch the verdict turn red.

From inside this folder:

```bash
python demo/run-in-cloakbrowser.py pointer      # coalesced ordering
python demo/run-in-cloakbrowser.py causality    # event causality
python demo/run-in-cloakbrowser.py both         # one after the other
```

Or from a parent directory, using a virtual environment:

```bash
.venv/bin/python cloakbrowser-detector/demo/run-in-cloakbrowser.py pointer
.venv/bin/python cloakbrowser-detector/demo/run-in-cloakbrowser.py causality
.venv/bin/python cloakbrowser-detector/demo/run-in-cloakbrowser.py both
```

The driver finds the demo pages relative to itself, so either works.

The window stays open at the end so you can type in it yourself. Press Enter in
the terminal to close.

Both pages show the raw timestamps behind the verdict, so the evidence is
visible rather than asserted.

> A free CloakBrowser licence allows one browser at a time, and a seat can stay
> held for a few minutes after a run ends. If the driver reports a session
> limit, check `cloakbrowser info` and wait for `Sessions: 0 seats`.

---

## Reproducing the measurements

Requires Python with `playwright` and `cloakbrowser` installed.

```bash
python verify/validate-input-layer.py    # 10 CloakBrowser configs + stock controls
python verify/validate-event-timing.py   # 8 runs, both browsers, identical script
python verify/independence-test.py       # proves the two checks are distinct
```

---

## Known limitations

**Real hardware input is untested.** All measurements drive the browser through
the automation protocol, which is how a scraper operates. A human physically
moving a mouse over a CloakBrowser window may produce correct data, since there
would be nothing to fabricate. This does not affect detection of automated
traffic, which is the target.

**Check 2 has no human control yet.** Its false positive claim rests on 1176
events from stock Chromium, a genuine browser engine, but driven by automation
rather than by a person. Check 1 does have human data: four real sessions.

**Not tested on other Chromium browsers.** Edge, Brave and Opera share the
engine but not the build.

**Reference sessions come from one Windows machine.** A second machine, and
ideally macOS, would strengthen the false positive claim.
