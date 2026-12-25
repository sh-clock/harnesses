#!/usr/bin/env python3
"""The LensFlare_LensFlareDisable/Enable case-body census (see README.md).

Reads only the decomp + the PoC's driver_semantics.json (for the driver fn
list) and prints, per driver, every site's polarity and the driver's shape.
"""
import argparse
import json
import os
import re

SITE = re.compile(r"\bLensFlare_LensFlare(Disable|Enable)\s*\(\s*\)\s*;")


def fn_span(text, fn):
    # the decomp's own def form: `void func_800E3EF4(void) // 0x800E3EF4`
    # with the body's `{` on the NEXT line
    m = re.search(r"\n[A-Za-z_][\w \*]*\b%s\s*\([^;{}]*\)[^\n{]*\n\s*\{"
                  % re.escape(fn), text)
    if not m:
        return None
    i = m.end() - 1
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return m.start(), j + 1
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--sem", required=True)
    a = ap.parse_args()

    flat = {}
    for root, dirs, files in os.walk(os.path.join(a.decomp, "src", "maps")):
        dirs.sort()
        for f in sorted(files):
            flat.setdefault(f, os.path.join(root, f))

    sem = json.load(open(a.sem))
    per = {}
    for drv in sorted(sem["drivers"]):
        hits = []
        for f in (sem["drivers"][drv].get("driverFns") or []):
            s = f if isinstance(f, str) else f.get("fn", "")
            s = s.split("/")[-1]
            if ":" not in s:
                continue
            fname, fn = s.split(":", 1)
            p = flat.get(fname)
            if not p:
                continue
            text = open(p, encoding="utf-8", errors="replace").read()
            span = fn_span(text, fn)
            if not span:
                continue
            for i, line in enumerate(text[span[0]:span[1]].splitlines(), 1):
                m = SITE.search(line)
                if m:
                    hits.append((fname, fn, i, m.group(1)))
        if hits:
            per[drv] = hits

    print("%d sites over %d drivers"
          % (sum(len(v) for v in per.values()), len(per)))
    for drv in sorted(per):
        pol = [h[3] for h in per[drv]]
        shape = ("paired" if "Disable" in pol and "Enable" in pol else
                 "disable-only" if "Disable" in pol else "enable-only")
        print("  %-9s %-13s %d site(s): %s"
              % (drv, shape, len(per[drv]),
                 ", ".join("%s %s:%d" % (h[3][:3], h[0], h[2])
                           for h in per[drv])))


if __name__ == "__main__":
    main()
