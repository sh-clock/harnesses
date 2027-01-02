# The first full-corpus cutscene census (W207)

* walked: **12/44** cutscenes through the port's own deterministic walk
* vintage: PoC `c86321d686556cb4545413210f69c01432ca3b0f` (fog_poc md5 `ae16d2de325f`), input/anim == the rip's 44 ANIM/DMS (md5-verified)
* walk: `--cutscene NAME --input input --duration <DMS s @30> --shot t=<budget>,file=/dev/null`, budget 1800 s (escalation 3500 s for non-enders), per-cutscene timeout 180 s, FOGPOC_STEPTRACE=1 FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1
* the engine-side truth: `tools/driver_semantics.json` + `tools/cutscene_anim_status.json` (scoped to the primary overlay; the twin-overlay row counts are in the CSV's msgsTableAll/charaStatesAll columns)

## The findings, ranked

* **11 of 12 walked cutscenes carry at least one gap** (1 clean)
* **never reach the walk END**: none
* **missing dialogue (XA lines the tables own that never fired)**: LAST12 (9), LAST4 (1)
* **missing message rows**: AMUSE2B (2), AQRM (4), AQSH1 (1), GARAGE1 (2), LAST12 (4), NURSE1 (1)
* **missing anim-status writes** (SetState schedule / PLAYER status rows / npcSetStates): AMUSE2B, AQRM, AQSH1, LAST12, LAST4
* **zero sfx dispatched of a non-zero table**: none
* **steps the table owns that the walk never visited** (the missing-tail class): AQRM, AQSH1, GARAGE1, NURSE1
* **stalls >= 10 s at one step** (the owner's "freeze for long periods of time" class): LAST12 (step 12, 40.4 s), LAST5 (step 12, 40.4 s), AMUSE2 (step 53, 28.7 s), AMUSE2B (step 53, 28.7 s), AQSH1 (step 36, 27.2 s), AMUSE1 (step 23, 23.6 s), NURSE1 (step 9, 19.8 s), LAST3 (step 15, 17.1 s), LAST4 (step 4, 15.1 s), GARAGE1 (step 28, 12.4 s), AQRM (step 9, 10.7 s)
* **harness timeouts (a real hang)**: none

## The per-cutscene table

| cutscene | room | DMS seg/frames/s | walk END | ticks (x frames) | msgs tbl/fired | XA exp/fired/aud | SetState tbl/fired | PLAYER st rows/fired | sfx tbl/called/fired | steps own/visit | max stall s | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AMUSE1 | MAP6_S04 | 7/244/8.13 | yes@29 | 6036 (24.74x) | 9/9 | 23/23/0 | 9/9 | 6/6 | 7/54/2 | 29/29 | 23.6 @23 | STALL>10s |
| AMUSE2 | MAP6_S04 | 12/456/15.2 | yes@67 | 2872 (6.3x) | 8/14 | 13/34/0 | 12/21 | 8/10 | 8/74/4 | 48/48 | 28.7 @53 | STALL>10s |
| AMUSE2B | MAP6_S04 | 3/146/4.87 | yes@67 | 2500 (17.12x) | 9/7 | 21/21/0 | 8/8 | 2/2 | 2/45/0 | 24/24 | 28.7 @53 | MISSING_MSGS|MISSING_ANIM|STALL>10s |
| AQRM | MAP4_S01 | 10/260/8.67 | yes@11 | 521 (2.0x) | 5/1 | 3/3/0 | 8/4 | 5/4 | 4/7/0 | 42/11 | 10.7 @9 | MISSING_MSGS|MISSING_ANIM|MISSING_TAIL|STALL>10s |
| AQSH1 | MAP4_S01 | 12/166/5.53 | yes@-1 | 5136 (30.94x) | 17/16 | 76/76/0 | 13/15 | 8/10 | 1/155/2 | 45/43 | 27.2 @36 | MISSING_MSGS|MISSING_ANIM|MISSING_TAIL|STALL>10s |
| GARAGE1 | MAP5_S03 | 8/123/4.1 | yes@31 | 3255 (26.46x) | 10/8 | 11/11/0 | 7/8 | 3/3 | 1/27/4 | 34/31 | 12.4 @28 | MISSING_MSGS|MISSING_TAIL|STALL>10s |
| KITCHEN1 | MAP7_S02 | 3/107/3.57 | yes@10 | 421 (3.93x) | 0/0 | 1/1/0 | 1/1 | 1/1 | 1/6/2 | 10/10 | 5.7 @7 | CLEAN |
| LAST12 | MAP7_S03 | 37/342/11.4 | yes@31 | 3786 (11.07x) | 10/6 | 36/27/0 | 19/13 | 5/4 | 2/54/0 | 49/31 | 40.4 @12 | MISSING_DIALOGUE|MISSING_MSGS|MISSING_ANIM|STALL>10s |
| LAST3 | MAP7_S03 | 23/731/24.37 | yes@64 | 4211 (5.76x) | 7/7 | 20/20/0 | 19/21 | 4/4 | 1/41/1 | 64/64 | 17.1 @15 | STALL>10s |
| LAST4 | MAP7_S03 | 17/1123/37.43 | yes@42 | 3029 (2.7x) | 0/0 | 2/1/0 | 17/15 | 7/7 | 7/6/2 | 42/38 | 15.1 @4 | MISSING_DIALOGUE|MISSING_ANIM|STALL>10s |
| LAST5 | MAP7_S03 | 8/302/10.07 | yes@13 | 5662 (18.75x) | 9/15 | 16/43/0 | 5/17 | 3/6 | 2/84/0 | 21/21 | 40.4 @12 | STALL>10s |
| NURSE1 | MAP7_S01 | 4/158/5.27 | yes@21 | 1452 (9.19x) | 5/4 | 13/13/0 | 7/7 | 4/4 | 2/26/0 | 25/22 | 19.8 @9 | MISSING_MSGS|MISSING_TAIL|STALL>10s |

Columns: msgs tbl = the primary-overlay `msgs` rows; XA exp = the distinct XA-family audioCmds + XA sfxCalls ids (the voiceline-coverage law), fired = the walk's own `[audio] dialogue XA` rows (audible + data-only; the standalone walk stages no XA payload, so lines fire data-only by design — the count is the coverage); PLAYER st rows = the cutscene_anim_status rows with a resolved status; sfx called = every `[sfx]`/`[audio]` dispatch row incl. REJECTs (BASE.VAB is not staged in the standalone walk — REJECTs are the staging surface, `fired` = the ones that keyed on).
