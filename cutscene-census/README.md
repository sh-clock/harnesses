# cutscene-census

**W207 — THE ALL-CUTSCENE CENSUS.** Walks **every cutscene of the 44-file corpus through the PoC's own engine-faithful walk** (the port's own deterministic DMS walk is the test subject) and emits a per-cutscene coverage report that makes missing content visible: the walk's actuals (END state, ticks vs. the DMS total, msg/voiceline/anim-status/sfx fires, the steps visited, the stalls) beside the decomp-derived tables' expecteds. **The DIFF column is the output** — which cutscenes are missing dialogue, which never end, which stall, which fire zero sfx.

The owner's standing demand this harness answers: *"You must sequentially go through all cutscenes in order, MANY still have missing content and missing animations and sounds... ALL cutscenes need to be played exactly how the ps1 would."* The tooling for that did not exist before W207.

## The walk surface

```
./fog_poc --cutscene NAME --input <vintage>/input --duration <the DMS total s @30> --shot t=<budget>,file=/dev/null
```

run with `FOGPOC_STEPTRACE=1 FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1`, a parallel pool of 8, and a per-cutscene timeout of 180 s (a loud FAIL row for timeouts/hangs — the owner's *"the cutscene will freeze for long periods of time"* complaint gets measured here).

**The `--shot t=0` correction (verified empirically, it is load-bearing):** the originally stated form put the DMS total in `--duration` and `t=0` in the shot. On the deterministic stills path `--duration` is **inert** (its own `--help` text: *"auto-quit realtime/benchmark at track time S"*; the shots loop never reads `A.duration` — sh1_main.c), and the fast-forward loop keys only on `shots[i].t` (`while (tSim < shots[i].t - 1e-12)`) — at `t=0` **zero ticks run** (probed: 0 `[steptrace]` rows, instant exit, no walk at all). The harness therefore keeps the task's flag *shape* — `--duration <the DMS total seconds>` is still passed, for documentation — but puts the walk budget in the **shot time**, the same engine-faithful deterministic fast-forward the PoC's own gates use (e.g. `tools/tests/bgm_crossfade_test.py` boots cutscenes with `--shot t=<secs>`). Each whole tick advances the port's own DMS walk (`playback_step` → the W181 per-step cadence grid), with no per-frame rendering (one `/dev/null` frame at the end), so a 1800-second session walks in ~1–5 wall seconds.

**The vintage (the sibling-checkout shield):** the shared PoC checkout gets re-branched by other agent sessions mid-run (observed twice while writing this harness). The census therefore builds a private vintage under `$WORK/vintage/` (the `fog_poc` binary + `input/` + the default room GLB), verifies `input/anim` md5-identical to `$RIP/ANIM` (the 44-file corpus) before any walk, records the binary md5 + the PoC HEAD in the report, and runs every walk cwd'd inside it. A census run is never perturbed by a sibling checkout.

## The trace toggles (documented with source cites)

| Toggle | What it gates (PoC source) |
|---|---|
| `FOGPOC_STEPTRACE=1` | the per-tick `[steptrace] step= fn= timer= msgIdx= audioIdx=` row (sh1_dms.c, both walk sites — the sem walk top and the legacy walk) — the tick census, the visited-steps set, the stall meter |
| `FOGPOC_CUTTRACE=1` | `sh1_dms_step_trace()` (sh1_dms.c: verbose **or** FOGPOC_CUTTRACE) — the `[cutscene] step N: TARGET SetState M` prints, the generated npcSetState rows, the READ-PAST fire note; also the `[cuttrace]` per-tick rows and the player-status writes |
| `FOGPOC_VERBOSE=1` | the `LOG_DBG` tier (the env twin of `--verbose`, sh1_main.c) — **without it the census is blind to dialogue**: `[cutscene] msg N starts at step S` (sh1_dms.c) and `[audio] dialogue XA fires: sfxId N` / `... no payload staged — data-only` (sh1_audio.c) are LOG_DBG-gated and never print |

No other `FOGPOC_*` toggle is used (the light/audio dump toggles are not needed: no pixel is kept — the shot goes to `/dev/null`).

## The engine-side truth

`$POC/tools/driver_semantics.json` + `$POC/tools/cutscene_anim_status.json` (the decomp-derived tables), scoped to the **primary overlay** (the `fnGroups[0]` overlay — NURSE1's tables carry the map7_s01 walk plus its map7_s02 twin; the standalone walk arms the primary). The twin-overlay counts ride along in the CSV (`msgsTableAll`, `sfxCallsAll`, `charaStatesAll`).

* **msgs** — table = the in-scope `msgs` rows; walk = the distinct `[cutscene] msg N starts at step S` pairs.
* **voicelines** — table = the distinct XA-family `audioCmds` ids + the XA-family `sfxCalls` ids (the voiceline-coverage law); walk = the walk's own `[audio] dialogue XA` rows. On this surface no XA payload is staged, so every line fires **data-only** — the fire completes silently (the engine's own task-pool arm) and the count is the coverage. Read-past fires (`[cuttrace] the READ-PAST fire: audioCmds[k] = id`) are reported separately.
* **anim-status writes** — table = `charaStates` (the SetState schedule), the `cutscene_anim_status.json` rows with a resolved status, and its `npcSetStates`; walk = the SetState prints (all four forms: `Chara_AnimStateSet`, the playback-end gate, the ARMED form, the generated npcSetState rows) + the distinct player-status writes (the arm chain's own boot write 52 at step ≤ 0 excluded) + the `ModelAnim_StatusInc/Decrement` rows.
* **sfx** — table = the in-scope `sfxCalls` rows; walk = every `[sfx]`/`[audio]` dispatch row **including REJECTs** (`sfxCalled`) with `sfxFired` = the ones that keyed on (BASE.VAB is not staged in the standalone walk — REJECTs there are the staging surface, not port defects; both columns are reported so neither class hides the other).
* **steps** — table = the union of the in-scope row steps (all 60+ row kinds) per fn group; walk = the `[steptrace]` (fn, step) pairs; **tailMissing** = table steps strictly above the walk's max visited step (the missing-tail detector, LAST5's class).
* **camera** — the DMS's own `camera N kf / M holds` from the loader's staging line, plus the table's `camSets`+`camShifts`+`boneCams` count.
* **the END** — `[cutscene] driver walk: the DEFAULT clause — the cutscene END (step N)`; a walk without it inside the budget gets one escalation walk at the bigger budget before being classed `NEVER_ENDS`.

## The verdict classes

`NEVER_ENDS` · `MISSING_DIALOGUE` (table XA ids that never fired) · `MISSING_MSGS` · `MISSING_ANIM` (SetState schedule / PLAYER status rows / npcSetStates gaps) · `ZERO_SFX` (a non-zero table with zero dispatches) · `MISSING_TAIL` · `STALL>10s` (the owner's freeze class — the longest run of consecutive ticks on one step) · `HANG/TIMEOUT` (the harness timeout) — or `CLEAN`.

## Running

```
python3 census.py [--only NAME,...] [--budget 1800] [--budget2 3500] [--timeout 180] [--jobs 8]
```

Env: `POC` (the PoC checkout), `RIP` (the game rip, for the md5 corpus check), `SEM`, `WORK` (default `/tmp/census_w207` — the vintage, the logs, the outputs; nothing committed from there except the report files copied into this folder).

Exit 0 = every cutscene walked and parsed (the gaps are findings, not failures); 1 = a harness-level failure (bad vintage, a TIMEOUT/CRASH row).

Outputs: `census.json` (raw), `census.csv` (one row per cutscene), `census_report.md` (the ranked findings + the full table). The committed `census_report.md`/`census.csv` are the **first full-corpus census** — its findings rank the next fix wave.

## Hand-checks (the parse verification the accuracy rule demands)

* **AMUSE1** — 9 table msg rows, the walk fires 9 (`msg 39/17/18/19/20/22/28/34/36` at steps 6/15/17/18/19/23/24/25/26); 22 expected XA ids, the walk fires them all in BIN order (23 fires incl. the 4652 repeat — the page-count law) plus the read-past excluded; 6 PLAYER SetStates (170/185/160/163/151/161 at steps 1/4/6/10/12/14) and their 6 status writes (134/137/123/129/120/125); 3 npcSetStates (8/5/6 at steps 1/6/18); 1 StatusIncrement.
* **NURSE1** — 13 XA (12 monologue + the 4664 direct) all fired data-only; 4 of 5 table msg rows (the 17@6 re-display row does not fire — an honest census diff); END at step 21.
* **UFO2** — the read-past (audioCmds[1] = 9315) is traced and excluded from the expected set (the 727-row gSDXATable law).
* **DWSTWY** — the boot write (status 52 at step ≤ 0) must not count as a driver row (probed: printing it flips the verdict falsely).
