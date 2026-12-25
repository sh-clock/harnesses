#!/usr/bin/env python3
"""The cutscene WorldEnv_PresetsSet / WorldEnv_TransitionStart census.

Walks every corpus driver function (the `driverFns` list in
<PoC>/tools/driver_semantics.json), reports every call with its case label, and
splits the two families apart:

  * INSTANT  WorldEnv_PresetsSet(a, b)
             = WorldEnv_TransitionStart(a, b, PrimitiveType_None, NULL, 0, 0)
               + WorldEnv_Update()          (world/effects.c:301-305)
             -> a whole-env state swap that applies immediately. Portable as a
                row (the PoC's `worldEnvPairs` family, W172 / PR #843).
  * RAMPED   WorldEnv_TransitionStart(a, b, PrimitiveType_S32, &var, 0, Q12)
             -> needs the per-map progress variable `var` the same driver
                advances each tick (func_8003F6F0's blend law). NOT portable as
                a one-shot row; the variable is the missing carrier.

See README.md for the two-sided measurement recipe.
"""
import argparse
import json
import os
import re

INSTANT = re.compile(r"\bWorldEnv_PresetsSet\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*;")
RAMPED = re.compile(r"\bWorldEnv_TransitionStart\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,"
                    r"\s*PrimitiveType_(\w+)\s*,\s*([^,]+),")
CASE = re.compile(r"^\s*(case\s+(-?\d+)\s*:|default\s*:)")


def fn_span(text, fn):
    # the decomp's own def form: `void func_800D13D8(void) // 0x…` then `{`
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
    inst, ramp = [], []
    seen = set()
    for drv in sorted(sem["drivers"]):
        for f in (sem["drivers"][drv].get("driverFns") or []):
            s = (f if isinstance(f, str) else f.get("fn", "")).split("/")[-1]
            if ":" not in s:
                continue
            fname, fn = s.split(":", 1)
            if (fname, fn) in seen:
                continue
            seen.add((fname, fn))
            p = flat.get(fname)
            if not p:
                continue
            text = open(p, encoding="utf-8", errors="replace").read()
            span = fn_span(text, fn)
            if not span:
                continue
            body = text[span[0]:span[1]]
            case = None
            for line in body.splitlines():
                m = CASE.match(line)
                if m:
                    case = -1 if m.group(1).startswith("default") else \
                        int(m.group(2))
                    continue
                m = INSTANT.search(line)
                if m:
                    inst.append((drv, fname, fn, case, m.group(1), m.group(2)))
                    continue
                m = RAMPED.search(line)
                if m:
                    ramp.append((drv, fname, fn, case, m.group(1), m.group(2),
                                 m.group(3), m.group(4).strip()))

    print("INSTANT  WorldEnv_PresetsSet: %d site(s) over %d driver fn(s)"
          % (len(inst), len({(x[1], x[2]) for x in inst})))
    for r in inst:
        print("  %-9s %-14s %-16s case %-4s -> (%s,%s)"
              % (r[0], r[1], r[2], r[3], r[4], r[5]))
    print("\nRAMPED   WorldEnv_TransitionStart(S32, &var): %d site(s)"
          % len(ramp))
    for r in ramp:
        print("  %-9s %-14s %-16s case %-4s -> (%s,%s) %s var=%s"
              % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7]))


if __name__ == "__main__":
    main()
