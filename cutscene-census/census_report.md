# The first full-corpus cutscene census (W207)

* walked: **44/44** cutscenes through the port's own deterministic walk
* vintage: PoC `05c6460a20d81bf71cd5f2d40b3cc4ef57f4740f` (fog_poc md5 `43a9469db7e2`), input/anim == the rip's 44 ANIM/DMS (md5-verified)
* walk: `--cutscene NAME --input input --duration <DMS s @30> --shot t=<budget>,file=/dev/null`, budget 1800 s (escalation 3500 s for non-enders), per-cutscene timeout 180 s, FOGPOC_STEPTRACE=1 FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1
* the engine-side truth: `tools/driver_semantics.json` + `tools/cutscene_anim_status.json` (scoped to the primary overlay; the twin-overlay row counts are in the CSV's msgsTableAll/charaStatesAll columns)

## The findings, ranked

* **31 of 44 walked cutscenes carry at least one gap** (13 clean)
* **never reach the walk END**: OPEN
* **missing dialogue (XA lines the tables own that never fired)**: AMUSE2B (13), AQRM (4), AQSH1 (7), GARAGE1 (4), LAST12 (10), LAST3 (2), LAST4 (1)
* **missing message rows**: AMUSE2B (2), AQRM (4), AQSH1 (1), CHRC (4), GARAGE1 (2), HALLWAY (2), HP1F03 (3), HSPTL2 (1), HSPTL3 (1), HSPTL6 (2), LAST12 (4), NURSE1 (1), OPEN (3), PARK (1), SIP (3)
* **missing anim-status writes** (SetState schedule / PLAYER status rows / npcSetStates): AMUSE2B, AQRM, AQSH1, CAFE, ENDAA, HSPTL2, LAST12, LAST4, OPEN, PARK, POOL1, SIP
* **zero sfx dispatched of a non-zero table**: none
* **steps the table owns that the walk never visited** (the missing-tail class): AQRM, AQSH1, CAFE, GARAGE1, HALLWAY, HIDDEN1, NURSE1, PARK, POOL1, SQSU
* **stalls >= 10 s at one step** (the owner's "freeze for long periods of time" class): HIDDEN1 (step 3, 46.5 s), LAST12 (step 12, 40.4 s), LAST5 (step 12, 40.4 s), SIP (step 21, 34.9 s), HSPTL6 (step 5, 32.3 s), AMUSE2 (step 53, 28.7 s), AMUSE2B (step 53, 28.7 s), AQSH1 (step 36, 27.2 s), HSPTL2 (step 18, 24.5 s), HP1F03 (step 18, 24.2 s), CAFE (step 14, 24.0 s), HSPTL3 (step 13, 23.9 s), HSPTL5 (step 16, 23.8 s), AMUSE1 (step 23, 23.6 s), RSU (step 18, 23.4 s), POOL1 (step 26, 22.0 s), HSPTL4 (step 10, 21.6 s), HALLWAY (step 9, 20.8 s), NURSE1 (step 9, 19.8 s), LAST3 (step 15, 17.1 s), ENDC (step 12, 15.2 s), LAST4 (step 4, 15.1 s), ENDBA (step 9, 13.1 s), UFO5 (step 11, 13.1 s), GARAGE1 (step 28, 12.4 s), CHRC (step 17, 11.9 s), SQSU (step 8, 11.3 s), AQRM (step 9, 10.7 s)
* **harness timeouts (a real hang)**: none

## The per-cutscene table

| cutscene | room | DMS seg/frames/s | walk END | ticks (x frames) | msgs tbl/fired | XA exp/fired/aud | SetState tbl/fired | PLAYER st rows/fired | sfx tbl/called/fired | steps own/visit | max stall s | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AMUSE1 | MAP6_S04 | 7/244/8.13 | yes@29 | 6036 (24.74x) | 9/9 | 22/46/0 | 9/9 | 6/6 | 7/100/0 | 29/29 | 23.6 @23 | STALL>10s |
| AMUSE2 | MAP6_S04 | 12/456/15.2 | yes@67 | 2872 (6.3x) | 8/14 | 34/34/0 | 12/21 | 10/10 | 8/74/4 | 48/48 | 28.7 @53 | STALL>10s |
| AMUSE2B | MAP6_S04 | 3/146/4.87 | yes@67 | 2506 (17.16x) | 9/7 | 34/21/0 | 8/8 | 10/2 | 2/45/0 | 24/24 | 28.7 @53 | MISSING_DIALOGUE|MISSING_MSGS|MISSING_ANIM|STALL>10s |
| AQRM | MAP4_S01 | 10/260/8.67 | yes@11 | 521 (2.0x) | 5/1 | 7/3/0 | 8/4 | 3/4 | 4/7/0 | 42/11 | 10.7 @9 | MISSING_DIALOGUE|MISSING_MSGS|MISSING_ANIM|MISSING_TAIL|STALL>10s |
| AQSH1 | MAP4_S01 | 12/166/5.53 | yes@-1 | 5136 (30.94x) | 17/16 | 83/76/0 | 13/15 | 8/10 | 1/153/0 | 45/43 | 27.2 @36 | MISSING_DIALOGUE|MISSING_MSGS|MISSING_ANIM|MISSING_TAIL|STALL>10s |
| CAFE | MAP0_S01 | 15/309/10.3 | yes@51 | 3575 (11.57x) | 15/15 | 44/44/0 | 20/20 | 10/10 | 3/90/1 | 54/52 | 24.0 @14 | MISSING_ANIM|MISSING_TAIL|STALL>10s |
| CAFE2 | MAP0_S01 | 1/155/5.17 | yes@22 | 394 (2.54x) | 2/2 | 2/2/0 | 4/4 | 4/4 | 2/7/2 | 22/22 | 3.4 @7 | CLEAN |
| CHRC | MAP2_S01 | 5/254/8.47 | yes@32 | 1741 (6.85x) | 12/8 | 20/20/0 | 8/8 | 3/5 | 1/44/2 | 32/32 | 11.9 @17 | MISSING_MSGS|STALL>10s |
| DRIVR | MAP7_S01 | 1/33/1.1 | yes@5 | 126 (3.82x) | 0/0 | 0/0/0 | 1/1 | 1/2 | 0/1/0 | 5/5 | 3.1 @1 | CLEAN |
| DWSTWY | MAP3_S02 | 1/203/6.77 | yes@5 | 190 (0.94x) | 0/0 | 0/0/0 | 1/1 | 0/0 | 0/1/0 | 5/5 | 5.0 @2 | CLEAN |
| ENDAA | MAP7_S03 | 6/341/11.37 | yes@36 | 1531 (4.49x) | 0/0 | 1/1/0 | 11/18 | 4/8 | 8/11/6 | 25/25 | 6.9 @21 | MISSING_ANIM |
| ENDAB | MAP7_S03 | 2/142/4.73 | yes@31 | 1012 (7.13x) | 0/0 | 0/0/0 | 7/7 | 0/2 | 2/3/1 | 11/11 | 6.0 @18 | CLEAN |
| ENDBA | MAP7_S03 | 3/292/9.73 | yes@12 | 1111 (3.8x) | 0/0 | 0/0/0 | 2/4 | 2/3 | 3/4/0 | 8/8 | 13.1 @9 | STALL>10s |
| ENDBB | MAP7_S03 | 1/61/2.03 | yes@8 | 321 (5.26x) | 0/0 | 0/0/0 | 2/2 | 1/1 | 3/4/0 | 4/4 | 6.0 @5 | CLEAN |
| ENDC | MAP7_S03 | 7/401/13.37 | yes@13 | 1264 (3.15x) | 1/1 | 2/2/0 | 5/5 | 0/2 | 3/8/0 | 13/13 | 15.2 @12 | STALL>10s |
| GARAGE1 | MAP5_S03 | 8/123/4.1 | yes@31 | 3381 (27.49x) | 10/8 | 15/22/0 | 7/8 | 3/3 | 1/54/8 | 34/31 | 12.4 @28 | MISSING_DIALOGUE|MISSING_MSGS|MISSING_TAIL|STALL>10s |
| HALLWAY | MAP7_S02 | 4/62/2.07 | yes@-1 | 1692 (27.29x) | 6/4 | 14/14/0 | 7/7 | 1/1 | 1/29/0 | 13/11 | 20.8 @9 | MISSING_MSGS|MISSING_TAIL|STALL>10s |
| HIDDEN1 | MAP7_S02 | 1/2/0.07 | yes@-1 | 1517 (758.5x) | 1/1 | 15/15/0 | 5/5 | 1/1 | 1/31/0 | 11/9 | 46.5 @3 | MISSING_TAIL|STALL>10s |
| HP1F03 | MAP3_S00 | 8/244/8.13 | yes@38 | 2413 (9.89x) | 11/8 | 32/32/0 | 11/11 | 4/4 | 1/66/1 | 38/38 | 24.2 @18 | MISSING_MSGS|STALL>10s |
| HSPTL2 | MAP3_S06 | 6/245/8.17 | yes@33 | 2498 (10.2x) | 9/8 | 19/19/0 | 9/9 | 3/4 | 2/40/0 | 33/33 | 24.5 @18 | MISSING_MSGS|MISSING_ANIM|STALL>10s |
| HSPTL3 | MAP3_S04 | 4/140/4.67 | yes@26 | 3159 (22.56x) | 12/11 | 32/32/0 | 6/6 | 2/2 | 2/66/1 | 26/26 | 23.9 @13 | MISSING_MSGS|STALL>10s |
| HSPTL4 | MAP4_S04 | 1/47/1.57 | yes@15 | 2890 (61.49x) | 6/6 | 33/33/0 | 3/4 | 2/2 | 1/67/0 | 15/15 | 21.6 @10 | STALL>10s |
| HSPTL5 | MAP4_S04 | 7/201/6.7 | yes@27 | 3277 (16.3x) | 8/8 | 32/32/0 | 11/11 | 6/6 | 1/68/3 | 27/27 | 23.8 @16 | STALL>10s |
| HSPTL6 | MAP7_S00 | 3/244/8.13 | yes@29 | 2388 (9.79x) | 10/8 | 23/27/0 | 10/10 | 5/6 | 2/60/3 | 29/29 | 32.3 @5 | MISSING_MSGS|STALL>10s |
| KITCHEN1 | MAP7_S02 | 3/107/3.57 | yes@10 | 221 (2.07x) | 0/0 | 0/0/0 | 1/1 | 1/1 | 1/5/2 | 10/10 | 2.0 @9 | CLEAN |
| LAST12 | MAP7_S03 | 37/342/11.4 | yes@31 | 3786 (11.07x) | 10/6 | 37/27/0 | 19/13 | 5/4 | 2/54/0 | 49/31 | 40.4 @12 | MISSING_DIALOGUE|MISSING_MSGS|MISSING_ANIM|STALL>10s |
| LAST3 | MAP7_S03 | 23/731/24.37 | yes@64 | 4212 (5.76x) | 7/7 | 22/20/0 | 19/21 | 4/4 | 1/40/0 | 64/64 | 17.1 @15 | MISSING_DIALOGUE|STALL>10s |
| LAST4 | MAP7_S03 | 17/1123/37.43 | yes@42 | 3029 (2.7x) | 0/0 | 2/1/0 | 17/15 | 7/7 | 7/6/2 | 42/38 | 15.1 @4 | MISSING_DIALOGUE|MISSING_ANIM|STALL>10s |
| LAST5 | MAP7_S03 | 8/302/10.07 | yes@31 | 6531 (21.63x) | 9/15 | 16/43/0 | 5/17 | 3/6 | 2/85/0 | 21/21 | 40.4 @12 | STALL>10s |
| LOCKER | MAP1_S01 | 4/122/4.07 | yes@21 | 421 (3.45x) | 1/1 | 0/0/0 | 2/2 | 2/2 | 0/12/6 | 21/21 | 3.0 @19 | CLEAN |
| LOOKAR | MAP6_S04 | 2/34/1.13 | yes@8 | 136 (4.0x) | 0/0 | 0/0/0 | 2/2 | 2/2 | 0/1/0 | 8/8 | 2.0 @4 | CLEAN |
| NURSE1 | MAP7_S01 | 4/158/5.27 | yes@21 | 1450 (9.18x) | 5/4 | 13/13/0 | 7/7 | 4/4 | 2/26/0 | 25/22 | 19.8 @9 | MISSING_MSGS|MISSING_TAIL|STALL>10s |
| NURSE2 | MAP7_S01 | 5/153/5.1 | yes@20 | 969 (6.33x) | 0/0 | 1/1/0 | 4/4 | 3/3 | 2/2/0 | 20/18 | 8.1 @13 | CLEAN |
| OPEN | MAP0_S00 | 1/73/2.43 | **NO** | 599 (8.21x) | 3/0 | 0/0/0 | 2/0 | 0/0 | 0/0/0 | 14/9 | 6.7 @9 | NEVER_ENDS|MISSING_MSGS|MISSING_ANIM |
| PARK | MAP6_S04 | 5/196/6.53 | yes@4 | 74 (0.38x) | 1/0 | 0/0/0 | 9/2 | 2/2 | 4/1/0 | 24/4 | 1.9 @2 | MISSING_MSGS|MISSING_ANIM|MISSING_TAIL |
| POOL1 | MAP5_S02 | 12/317/10.57 | yes@42 | 1466 (4.62x) | 5/5 | 16/16/0 | 17/18 | 8/10 | 1/35/2 | 47/43 | 22.0 @26 | MISSING_ANIM|MISSING_TAIL|STALL>10s |
| RSU | MAP6_S00 | 5/144/4.8 | yes@20 | 1131 (7.85x) | 5/5 | 4/4/0 | 6/6 | 6/6 | 5/14/2 | 20/20 | 23.4 @18 | STALL>10s |
| SIP | MAP6_S01 | 15/170/5.67 | yes@55 | 6303 (37.08x) | 18/15 | 69/69/0 | 19/20 | 11/13 | 1/169/15 | 55/55 | 34.9 @21 | MISSING_MSGS|MISSING_ANIM|STALL>10s |
| SQSU | MAP4_S01 | 3/229/7.63 | yes@13 | 1205 (5.26x) | 4/4 | 2/2/0 | 2/2 | 2/3 | 1/5/0 | 15/14 | 11.3 @8 | MISSING_TAIL|STALL>10s |
| UFO1 | MAP1_S03 | 1/31/1.03 | yes@11 | 593 (19.13x) | 2/2 | 1/1/0 | 0/0 | 0/0 | 2/6/1 | 11/11 | 6.0 @9 | CLEAN |
| UFO2 | MAP4_S05 | 1/31/1.03 | yes@11 | 583 (18.81x) | 2/2 | 1/1/0 | 0/0 | 0/0 | 1/5/1 | 11/11 | 6.0 @9 | CLEAN |
| UFO3 | MAP5_S01 | 1/31/1.03 | yes@11 | 466 (15.03x) | 2/2 | 1/1/0 | 0/0 | 0/0 | 2/6/1 | 11/11 | 5.0 @8 | CLEAN |
| UFO4 | MAP6_S01 | 1/31/1.03 | yes@11 | 467 (15.06x) | 2/2 | 1/1/0 | 0/0 | 0/0 | 2/6/1 | 11/11 | 5.0 @8 | CLEAN |
| UFO5 | MAP6_S02 | 1/31/1.03 | yes@3 | 2791 (90.03x) | 2/2 | 3/3/0 | 0/0 | 0/0 | 10/14/4 | 42/40 | 13.1 @11 | STALL>10s |

Columns: msgs tbl = the primary-overlay `msgs` rows; XA exp = the distinct XA-family audioCmds + XA sfxCalls ids (the voiceline-coverage law), fired = the walk's own `[audio] dialogue XA` rows (audible + data-only; the standalone walk stages no XA payload, so lines fire data-only by design — the count is the coverage); PLAYER st rows = the cutscene_anim_status rows with a resolved status; sfx called = every `[sfx]`/`[audio]` dispatch row incl. REJECTs (BASE.VAB is not staged in the standalone walk — REJECTs are the staging surface, `fired` = the ones that keyed on).
