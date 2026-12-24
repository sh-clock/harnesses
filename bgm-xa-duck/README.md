# bgm-xa-duck

**The question:** does the port's BGM master follow the engine's own
voice-line duck — the same value, on the same game tick?

The engine drops its whole BGM master (`volumeBgm`, a 0..40 quantity) to
**24** for the life of every XA voice line, and restores it to **40** when
the XA stop task reaches its cleanup. The master is not stepped instantly:
`Sd_TaskPoolExecute`'s tail walks `volumeBgmToSet` toward `volumeBgm` **one
whole unit per task update** (30 Hz in gameplay) and snaps once the gap is
under `VOL_EPSILON`.

`bgm_duck.c` transcribes the engine's smoothing loop verbatim from the
decomp, runs the port's shipped integer law beside it, and compares **both
the tick on which each settles and the value it settles on**.

| engine site | law |
|---|---|
| `src/bodyprog/sound/sd_call.c:375-376` | `volumeBgmToSet = volumeBgm = 40` (the full scale) |
| `sd_call.c:861-866` | `Sd_XaAudioPlay` / `XaLoadState_Initialize`: `if (bgmFadeSpeed == 0) volumeBgm = 24;` |
| `sd_call.c:1128-1133` | `Sd_XaAudioStop` / `XaStopState_Cleanup`: `if (bgmFadeSpeed == 0) volumeBgm = 40;` |
| `sd_call.c:1688` | `VOL_EPSILON Q7(1.0f / 64.0f)` = 2 units |
| `sd_call.c:1764-1781` | the ±1-per-update smoothing and the snap |
| `sd_call.c:726-727` | `func_80046A70` (new song) resets both to 40 |

The port's half is `sh-clock/PoC` `src/sh1_bgm.c` (the `g_bgmVolSet` /
`g_bgmVolTarget` pair, the `dt * 30.0` update accumulator, `BGM_VOL_EPS`),
with the arms in `src/sh1_audio.c`'s dialogue fire/stop and the matching
static gate `tools/tests/xa_bgm_duck_gate.py` (which also reads the decomp
live and fails on a tree without the law).

## Run

```sh
./run.sh /path/to/PoC        # POC=/path/to/PoC ./run.sh also works
```

Needs only a C compiler. When a PoC checkout is given, the script prints the
shipped constants it is exercising (and says so loudly when the law is
absent, as it is on any pre-W149 tree).

## What a pass looks like

```
PASS  duck 40 -> 24: both settle on tick 15 at 24/40 (0.500 s @30 Hz)
PASS  restore 24 -> 40: both settle on tick 15 at 40/40 (0.500 s @30 Hz)
PASS  duck from 31: both settle on tick 6 at 24/40 (0.200 s @30 Hz)
PASS  the VOL_EPSILON threshold: 27->26 does not snap (|2| is not < 2)
40 checks, 0 failure(s)
```

A float `1/40` accumulator (the first form of the W149 fix) settles one
update early — 14 ticks instead of 15 — which this harness reports as a
tick-count failure; that is exactly why the shipped law works in the
engine's integer domain.
