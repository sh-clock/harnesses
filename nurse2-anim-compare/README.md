# nurse2-anim-compare — line-by-line player animation audit of NURSE2 vs verbatim game code

Distinct harness (W163, 2026-12-25). The owner reports "NURSE2 has incorrect HERO animations".

`cmp_nurse2_player_anim.py` diffs the engine's own per-tick player anim status against the port's.
Measured 2026-12-25:

```
engine ticks  694 : 111 x1 | 112 x3 | 113 x174 | 114 x3 | 115 x118 | 116 x3 | 117 x391 | 52 x1
port   ticks 3614 :   4 x1 | 112 x2 | 113 x351 | 114 x7 | 115 x233 | 116 x7 | 117 x611 | 52 x13 | 53 x2389
```

**The status sequence is exactly right** (112→113→114→115→116→117→52) — the driver's
`CharaAnimCmd_SetState 156/157/158` (`src/maps/map7_s01/map7_s01_2.c:425/:439/:473`) and the blend-link
law are correct. Two divergences remain OPEN and UNFILED:

1. **tick 0**: engine `st111` with `extra.state = 155`; port status `4`. `NURSE1.DMS` is never read in
   the engine trace, so state 155 does NOT come from NURSE1's driver (`map7_s01_2.c:325`).
2. **the tail**: the engine ends on `st52` and the scene is over; the port sits on status `53` for 2389
   further ticks.

Prerequisite: `glbs_chara/HERO.glb` must be installed (see ../glb-corpus-fetch), or every player
animation path is silently skipped and the comparison is meaningless.
