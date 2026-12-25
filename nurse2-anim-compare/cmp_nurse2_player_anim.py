#!/usr/bin/env python3
"""nurse2-anim-compare — the port's per-tick player animation status vs the engine's own NURSE2 trace.

Distinct harness (W163). Ground truth: an engine trace of NURSE2 (the cutscene-emulator's
`P -1 1 ... st<N> ... state <s>` player lines). Port side: `FOGPOC_ANM_TRACE=1`, whose
`[anm-trace] tNNN low st=...` lines are the player's per-tick low-body status.

    FOGPOC_ANM_TRACE=1 ./fog_poc --glb glbs_all/ER04FD.glb --cutscene NURSE2 \
        --audio-dump /dev/null --audio-seconds 60 > port.txt
    python3 cmp_nurse2_player_anim.py /home/user/eng/NURSE2.0.txt port.txt

Prints both run-length sequences and the first divergence.
"""
import re, sys, collections

def engine_seq(path):
    out = []
    for line in open(path, errors="replace"):
        if not line.startswith("P -1 "):
            continue
        m = re.search(r" f[0-9A-Fa-f]+ st(\d+) ", line + " ")
        if m:
            out.append(int(m.group(1)))
    return out

def port_seq(path):
    out = []
    for line in open(path, errors="replace"):
        m = re.search(r"anm-trace\] t\d+ low st=\s*(\d+)", line)
        if m:
            out.append(int(m.group(1)))
    return out

def rle(seq):
    r = []
    for v in seq:
        if r and r[-1][0] == v:
            r[-1][1] += 1
        else:
            r.append([v, 1])
    return r

def fmt(r):
    return " | ".join("%d x%d" % (v, n) for v, n in r)

def main():
    e = engine_seq(sys.argv[1]); p = port_seq(sys.argv[2])
    print("engine ticks %d : %s" % (len(e), fmt(rle(e))))
    print("port   ticks %d : %s" % (len(p), fmt(rle(p))))
    es = [v for v, _ in rle(e)]; ps = [v for v, _ in rle(p)]
    print("\nstatus VALUES  engine: %s" % es)
    print("status VALUES  port  : %s" % ps)
    print("SEQUENCE MATCHES" if es == ps else "SEQUENCE DIFFERS")
    for i, (a, b) in enumerate(zip(es, ps)):
        if a != b:
            print("first divergence at run %d: engine %d, port %d" % (i, a, b)); break
    else:
        if len(es) != len(ps):
            print("prefixes agree; engine has %d runs, port %d" % (len(es), len(ps)))
    # the tick 0 status and the final status are the two W163 open questions
    print("\ntick 0: engine %s   port %s" % (e[0] if e else None, p[0] if p else None))
    print("final : engine %s   port %s" % (e[-1] if e else None, p[-1] if p else None))

if __name__ == "__main__":
    main()
