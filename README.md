# Harnesses

Test programs that check the Silent Hill 1 recreations ([PoC](https://github.com/sh-clock/PoC), [wallpaper](https://github.com/sh-clock/wallpaper), [tools](https://github.com/sh-clock/tools)) against the original game. One folder per harness, each with its own README. Folders do not depend on each other.

| Folder | What it does | Needs |
|---|---|---|
| [`cutscene-emulator`](cutscene-emulator) | Runs the disc's own machine code for every cutscene and logs step, timer, camera, animations, fades, text, sounds and drive commands per game tick. Also traces the port in the same format and compares the two. | disc files, decomp, swanstation |
| [`cutscene-projection-carrier`](cutscene-projection-carrier) | Does the port leave `vcWork.geom_screen_dist` (the cutscene projection) where the engine leaves it — hold between feeds, untouched for a driver that never feeds the camera? Runs the port's own `playback_step` over all 44 disc DMS files. | PoC checkout, disc files, decomp |
| [`cutscene-walk`](cutscene-walk) | Links the port's own source into small programs that ask one question each (camera per tick, waits, scenes that never end, ...). `truth/` compiles the decomp's cutscene drivers for the host. | PoC checkout, decomp |
| [`cutscene-census`](cutscene-census) | **THE ALL-CUTSCENE CENSUS (W207)** — walks all 44 DMS cutscenes through the PoC's own engine-faithful walk (a private md5-verified vintage, sibling-checkout-proof) and diffs the per-cutscene coverage (END, ticks vs. DMS frames, msgs, voicelines, anim-status writes, sfx, steps visited, stalls — the stall seconds convert per each walk's OWN vb grid: the 1-vb/60Hz legs read 6.5s where the old ticks÷30 read 13.1s) against the decomp-derived tables. `census_report.md` is the first full-corpus census — the ranked findings drive the next fix wave. | PoC checkout, game rip |


| [`bgm-xa-duck`](bgm-xa-duck) | Steps the engine's own BGM master smoothing (the voice-line duck to 24/40 and the restore to 40/40) beside the port's shipped law and compares both the settling tick and the value. | PoC checkout (optional), a C compiler |
| [`voiceline-coverage`](voiceline-coverage) | Boots every cutscene of the corpus through the port's own headless walk and diffs the voicelines that fired against the ones the port's own tables say must fire (the message-gated `audioCmds` + every DMS-bearing `SD_Call` XA site), fresh-built from the rip or from a staged GLB vintage. NURSE1 and LAST5 get full E2E probes. | PoC checkout, game rip, decomp |
| [`dms-sampling`](dms-sampling) | Does the port's DMS sampling pipeline match the decomp's `Dms_*` sampling exactly on all 44 rip files at the engine 136-Q12 tick step? | PoC checkout, disc files |
| [`dms-light-aim`](dms-light-aim) | Is the cutscene light-aim magnitude `Math_Vector2MagCalcSafeQ6` (the decomp drivers' form) over the 25 rip files carrying LIGH+L_IN? | PoC checkout, disc files |

References, by environment variable:

| Variable | Meaning |
|---|---|
| `SH1_DECOMP` | checkout of [silent-hill-decomp](https://github.com/shdecompilations/silent-hill-decomp) (GPL) |
| `SWAN` | checkout of [swanstation](https://github.com/libretro/swanstation) (GPL-3.0) |
| `SEM` | `tools/driver_semantics.json` of the PoC checkout under test |
| `RIP` | folder with the files of the US disc (`1ST/`, `VIN/`, `ANIM/`, ...). No game data is stored here |

To add a harness: a new folder with a distinct name, a README that says what question it answers and how to run it, and a row in the table above.
