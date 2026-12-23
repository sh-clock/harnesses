# Cutscene emulator (W137)

Runs the game's original machine code, not a rewrite of it: the main loop, the map overlay's event functions, text, sound tasks, animation and camera. A cutscene is started the way the game starts it, and every game tick is logged. The result is the reference the port has to match.

```
export SH1_DECOMP=... SWAN=... RIP=... EMU=/var/tmp/emu
bash setup.sh $EMU                                  # links the main program, builds the emulator (about a minute)
$EMU/emu MAP2_S01 func_800CED88 9000 chrc.txt       # one event function, at most 9000 ticks
python3 events.py MAP2_S01                          # the events of a map, with flags and map point
python3 all.py OUTDIR [NAME...]                     # every cutscene; SEM=path of PoC/tools/driver_semantics.json
```

## What a log holds

| Line | Content |
|---|---|
| `T` | tick, step before, step after (0 after the end), substep, cutscene timer (Q12), then the calls of that tick: files, `SD_Call`, `sfx`, `sfxstop`, `bgm`, drive commands with seek times |
| `C` | camera matrix, `V` vblanks, `cyc` CPU cycles and `gpu` draw cycles of the tick, projection, fade, border, light |
| `P` | per actor (-1 = Harry): character, state, animation status, keyframe, blend, time, position, rotation; `x` = Harry's upper body |

## Settings

| Variable | Meaning |
|---|---|
| `E_VB` | vblanks per tick. `2` (default) is the port's fixed rate. `0` lets the original take the time it needs |
| `E_PRE` | events that run first in the same boot, `f,g`. Some scenes use files or characters an earlier one loaded |
| `E_FLAGS` | event flags to set, `n,n`. The finale picks its ending from them |
| `E_YES=1` | answer questions with the first choice (AQSH1); `all.py` sets it |
| `TICKS` | longest run of `all.py`, default 15000 |
| `E_CD=0` | the drive answers at once |
| `E_POINT`, `E_NPCS=1`, `E_WARM`, `E_TIMER`, `E_CALLS=f,g`, `E_ATTR=1` | map point, keep the map's enemies, ticks of play before the event, timer symbol, trace calls, log volume changes |

**The rate matters.** During an event the main loop waits for one vblank only (`game_main.c`, `MainLoop`), so the tick rate follows the load. HSPTL6 runs at 3 vblanks per tick until step 14. Forced to 2, its message 30 ends before the timer does, is shown twice and the scene hangs.

## Against the port

```
bash port_state.sh /path/to/PoC $EMU/port                       # the port's own program with the same trace added
cd RUNDIR && E_STATE=out.txt $EMU/port --glb ROOM.glb --cutscene CHRC --audio-dump /dev/null --audio-seconds 90
python3 cmpanim.py chrc.txt out.txt [-v]                        # animation statuses, step by step
python3 cmpanim2.py chrc.txt out.txt [CHARA_ID]                 # the same per actor over the whole scene, whatever step a change falls in
RUN=RUNDIR ENG=OUTDIR bash port_all.sh $EMU/port OUTDIR2 [NAME...]   # every cutscene in its own room (SECS = length)
```

## What is original and what is not

- Original code: everything the overlays, `BODYPROG.BIN` and the main program contain.
- GTE: swanstation's `gte.cpp`, unchanged. CPU, GPU, DMA and drive **times** follow its `bus.cpp`, `gpu.h`, `gpu_commands.cpp`, `dma.cpp` and `cdrom.cpp`.
- Replaced: PSY-Q library calls that talk to hardware (GPU, CD, pads, memory card). Files are read from `RIP` at once. Nothing is drawn; sound registers are written but not played.
- `SLUS_007.07` is not needed: `link_main.py` links the main program from the decomp's PSY-Q objects.
- Texts without a voice line wait for the player. The emulator confirms them after 30 ticks.
