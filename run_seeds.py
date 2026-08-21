#!/usr/bin/env python3
"""Seed sweep: does CloakBrowser's *claimed* identity vary while its *actual*
capability stays pinned?

CloakBrowser derives GPU/vendor/renderer strings from --fingerprint=<seed>.
The WebGL/WebGPU capability limits, however, come from whatever driver is
really underneath. On a real machine those two co-vary — an RTX 4090 and an
Intel UHD 620 do not report the same MAX_VERTEX_UNIFORM_VECTORS. If the sweep
shows identity moving while limits stay frozen, that is a contradiction that
cannot occur on real hardware, and it needs no external reference corpus to
demonstrate.

  python run_seeds.py sweep  --n 24 --out runs/cloak
  python run_seeds.py sweep  --n 1 --no-stealth --out runs/native   # control
  python run_seeds.py analyze runs/cloak
  python run_seeds.py diff   runs/cloak runs/native
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys

PROBE = (pathlib.Path(__file__).parent / "probe" / "fingerprint-probe.js").read_text()


import contextlib
import functools
import http.server
import threading


@contextlib.contextmanager
def _local_server():
    """Serve a blank page on 127.0.0.1. about:blank is not a secure context, so
    WebGPU and EME are unavailable there; localhost is treated as trustworthy."""
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"<!doctype html><meta charset=utf-8><title>probe</title><body>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}/"
    finally:
        srv.shutdown()


def run_sweep(n: int, out_dir: pathlib.Path, headless: bool, stealth: bool, extra: list[str]) -> None:
    from cloakbrowser import launch

    out_dir.mkdir(parents=True, exist_ok=True)
    seeds = [random.randint(10000, 99999) for _ in range(n)]

    server = _local_server()
    url = server.__enter__()
    try:
      for i, seed in enumerate(seeds, 1):
          args = list(extra)
          if stealth:
              args.append(f"--fingerprint={seed}")
          label = str(seed) if stealth else "native"
          print(f"[{i}/{n}] seed={label} ...", flush=True)

          browser = launch(headless=headless, stealth_args=stealth, args=args)
          try:
              page = browser.new_page()
              page.goto(url)
              result = page.evaluate(PROBE)
              result["_seed"] = seed if stealth else None
              result["_args"] = args
              (out_dir / f"{label}-{i:03d}.json").write_text(json.dumps(result, indent=2))
          finally:
              browser.close()
    finally:
        server.__exit__(None, None, None)

    print(f"wrote {n} runs to {out_dir}")


def _flatten(obj, prefix="", out=None):
    """Flatten nested dicts to dotted paths; lists become JSON strings."""
    out = {} if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            _flatten(v, f"{prefix}.{k}" if prefix else k, out)
    elif isinstance(obj, list):
        out[prefix] = json.dumps(obj)
    else:
        out[prefix] = obj
    return out


def analyze(run_dir: pathlib.Path) -> None:
    files = sorted(run_dir.glob("*.json"))
    if not files:
        sys.exit(f"no runs in {run_dir}")
    rows = [_flatten(json.loads(f.read_text())) for f in files]
    keys = sorted({k for r in rows for k in r})

    varying, pinned = {}, {}
    for k in keys:
        if k.startswith("_"):
            continue
        vals = {json.dumps(r.get(k)) for r in rows}
        (varying if len(vals) > 1 else pinned)[k] = vals

    def show(title, d, limit=None):
        print(f"\n=== {title} ({len(d)}) ===")
        for k in sorted(d)[: limit or len(d)]:
            vs = sorted(d[k])
            preview = ", ".join(v[:70] for v in vs[:4])
            more = f" (+{len(vs)-4} more)" if len(vs) > 4 else ""
            print(f"  {k}\n      {preview}{more}")

    # The contradiction: identity keys that move, capability keys that do not.
    ident = [k for k in varying if any(t in k for t in
             ("unmaskedRenderer", "unmaskedVendor", "webgpu.info", "identity."))]
    caps = [k for k in pinned if any(t in k for t in
            (".limits.", ".precision.", ".extensions", "webgpu.features"))]

    print(f"\n{len(files)} runs analyzed from {run_dir}")
    show("IDENTITY THAT VARIES ACROSS SEEDS", {k: varying[k] for k in ident})
    show("CAPABILITY THAT IS PINNED ACROSS SEEDS", {k: pinned[k] for k in caps})
    show("EVERYTHING ELSE THAT VARIES", {k: varying[k] for k in varying if k not in ident}, limit=40)

    if ident and caps:
        print("\n>>> CONTRADICTION: the graphics identity changes per seed while the")
        print(">>> driver-derived capability values do not. No real machine can swap")
        print(">>> GPUs without its WebGL limits changing.")


def diff(a: pathlib.Path, b: pathlib.Path) -> None:
    """Compare the first run of each directory field-by-field."""
    ra = _flatten(json.loads(sorted(a.glob("*.json"))[0].read_text()))
    rb = _flatten(json.loads(sorted(b.glob("*.json"))[0].read_text()))
    print(f"{'FIELD':<62} {a.name:<28} {b.name}")
    for k in sorted(set(ra) | set(rb)):
        if k.startswith("_"):
            continue
        va, vb = ra.get(k), rb.get(k)
        if va != vb:
            print(f"{k:<62} {str(va)[:26]:<28} {str(vb)[:40]}")


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sweep")
    s.add_argument("--n", type=int, default=20)
    s.add_argument("--out", type=pathlib.Path, default=pathlib.Path("runs/cloak"))
    s.add_argument("--headed", action="store_true")
    s.add_argument("--no-stealth", action="store_true",
                   help="control run: no stealth args, no seed, real fingerprint")
    s.add_argument("--arg", action="append", default=[], help="extra chromium arg")

    a = sub.add_parser("analyze")
    a.add_argument("run_dir", type=pathlib.Path)

    d = sub.add_parser("diff")
    d.add_argument("a", type=pathlib.Path)
    d.add_argument("b", type=pathlib.Path)

    ns = p.parse_args()
    if ns.cmd == "sweep":
        run_sweep(ns.n, ns.out, not ns.headed, not ns.no_stealth, ns.arg)
    elif ns.cmd == "analyze":
        analyze(ns.run_dir)
    else:
        diff(ns.a, ns.b)


if __name__ == "__main__":
    main()
