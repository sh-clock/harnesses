# voiceline-coverage (W149)

**The question:** does every cutscene in the corpus play its **full
voiceline set** when run through the PoC's own headless cutscene walk?

The owner's standing demand is "ensure the fixes work for ALL CUTSCENES!!"
— not specific-case fixes. This harness answers it with hard data for the
whole 44-DMS corpus: for every cutscene, the voicelines the engine's own
law says must fire (the `audioCmds` BIN arrays of the message-gated
dialogue — one XA line per finished message page, `events_util.c:564-578`
— plus every DMS-bearing `SD_Call` XA site), the voicelines that actually
fired in the walk (the `[audio] dialogue XA fires: sfxId N` lines of
`src/sh1_audio.c:4292`), and the diff.

## How it works

1. **Enumerate** the corpus from the PoC's own tables:
   `tools/room_cutscene_table.json` (51 rows / 44 distinct DMS),
   `tools/cutscene_audio_table.json` (the authored room per cutscene),
   `tools/driver_semantics.json` (`msgs[].audioCmds` + `sfxCalls` — the
   expected set; XA family = id ≥ 4096 with a live `gSDXATable` row).
2. **Build the FRESH corpus** from the rip — the chara factory
   (`tools/ilm2gltf.py --all-chara $RIP`), the room emission
   (`tools/ipd2gltf.py --input $RIP --audio all --rooms …`) and the two
   post-steps (`tools/glb_rowanims_embed.py`, `tools/glb_dms_embed.py`).
   Locally staged GLB vintages are **stale and never reused**. The rip's
   `XA/` must be the **complete** 30-file set — the XA stitch needs the
   whole contiguous region (a 2-file XA staging fails the stitch; the
   missing files are fetchable with `tools/stage_game_rip.sh`).
3. **Walk** each cutscene through the PoC's own binary, following the
   invocation law of `tools/tests/cutscene_dialogue_test.py:84-92`:
   `fog_poc --glb <authored-room>.glb --input <corpus-dir> --cutscene NAME
   --audio-dump … --audio-seconds <budget>` with `FOGPOC_STEPTRACE=1`, the
   corpus dir as CWD (`FONT16.TIM` + `camdat.json` + `glbs_chara/` beside
   the GLBs — the boot's cwd-relative lookups). The process is stopped at
   the walk's own END marker so the wall time is the walk's. The budget
   is derived from the PoC's own tables (all clamped under the binary's
   600-s `--audio-seconds` limit, `sh1_main.c:3538-3542`): the room
   table's `g_Cutscene_Timer` cap literals (DMS seconds — the decomp's own
   `Q12(97.0f)`-style args, e.g. map7_s01_2.c:314), the `cutscene_audio_table`
   + `chara_voice_table` latest fire seconds, the known direct-XA rows
   of `tools/tests/chara_voices_test.py`'s MATRIX (:538-570) and the
   chained-walk floor (`bgm_crossfade_test.py:124` boots LAST5 with
   400 s).
   **The stale-vintage mode** (`--glb-dir DIR`) walks a pre-staged
   corpus dir instead of building one (e.g. an old `ER03FD.glb` +
   `ERFBFC.glb` vintage with its `glbs_chara/`) — it answers "what does
   the currently shipped corpus do" and never builds into it.
4. **Compare** fired vs expected, plus the animation coverage (the walk's
   `SetState` rows vs `tools/cutscene_anim_status.json`) and the two named
   E2E probes: **NURSE1** (ERFBFC — the Lisa monologue: 12 lines in BIN
   order + the 4664 direct XA + the message-gated wall) and **LAST5**
   (ER03FD — the 3-segment chain LAST12→LAST5 fn0→fn1, ending with the
   god-birth slot spawn and the lightning storyboard hooks).

## How to run

```sh
export POC=/path/to/PoC           # the PoC checkout (fog_poc + tools/)
export RIP=/path/to/game-rip      # the US disc rip (BG/ CHARA/ SND/ XA/ …)
export SH1_DECOMP=/path/to/silent-hill-decomp   # the XA stitch filetable
export WORK=/path/to/workdir      # build artifacts + logs (never committed)
python3 voiceline_coverage.py                 # the whole 44-cutscene corpus
python3 voiceline_coverage.py --e2e-only      # just NURSE1 + LAST5
python3 voiceline_coverage.py --only NURSE1,LAST5
python3 voiceline_coverage.py --skip-build    # reuse $WORK's prior build
python3 voiceline_coverage.py --glb-dir /path/to/last5e2e \
       --only NURSE1,LAST12,LAST3,LAST4,LAST5   # the STALE-vintage run
```

`SEM` (defaults to `$POC/tools/driver_semantics.json`) and `BIN`
(defaults to `$POC/fog_poc`) can be overridden. Output: the per-cutscene
table on the console, `$WORK/coverage.json`, `$WORK/coverage.md`, the
per-cutscene logs under `$WORK/logs/`. Exit 0 = every probed cutscene
fired its full set; exit 1 = gaps (missing ids / a walk that never ends).

**Needs:** a built PoC (`fog_poc`), the game rip with a **complete `XA/`
dir**, the decomp checkout, and disk for the corpus (≈1.5 GB of GLBs +
dumps). No game data is committed to this repo — everything is read from
`RIP` and built into `WORK`.
