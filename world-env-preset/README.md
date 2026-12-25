# world-env-preset

**Question it answers:** which cutscene drivers swap the whole world
environment from their case bodies, with what preset indices, and which of those
calls are portable as one-shot rows (INSTANT) vs which still need a per-tick
progress carrier (RAMPED)?

## The engine law

```c
/* silent-hill-decomp src/bodyprog/world/effects.c:301-305 */
void WorldEnv_PresetsSet(s32 idx0, s32 idx1)
{
    WorldEnv_TransitionStart(idx0, idx1, PrimitiveType_None, NULL, 0, 0);
    WorldEnv_Update();
}
```

`WorldEnv_TransitionStartFromPresets` (effects.c:340-374) snapshots the current
state as `transitionFrom[0..1]` and seeds `transitionTo[0..1]` from
`MAP_EFFECTS_INFOS[idx0]`/`[idx1]` via `WorldEnv_StateFromPreset`
(effects.c:376-400) — fog mode/distance/colour, world light intensity, tints,
brightness and the lens-flare/brightness enables. With `PrimitiveType_None` the
progress is already at its end, so the swap is IMMEDIATE.

`WorldEnv_TransitionStart(a, b, PrimitiveType_S32, &var, 0, Q12(100.0f))` is the
RAMPED sibling: the state blends as the per-map script variable `var` runs from
0 to 100 (the `func_8003F6F0` progress law), and the same driver advances `var`
every tick (`D_800D5B00 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 12.0f)` …). No
`var` carrier in the port ⇒ the call cannot be fired faithfully.

## Run

```sh
python3 census.py --decomp <silent-hill-decomp> \
    --sem <PoC>/tools/driver_semantics.json
```

W172 result: **12 INSTANT sites over 7 driver fns, 0 guarded** (AQRM case 9
(7,4); DWSTWY case 0 (16,16) + default (2,2); ENDAA `func_800E787C` case 23/31
(9,9); ENDBA `func_800E86BC` case 8 (17,17) then (9,9); HSPTL4 case 0 (15,15);
SIP case 0 (16,16) + default (7,4); SQSU case 0 (14,14) + default (7,4)) and
**5 RAMPED sites over 4 driver fns** (AQRM case 0 (11,11) `D_800D5B00`; DWSTWY
default (7,7) `D_800D1FBC`; ENDAA case 20/31 and ENDBA case 8 (17,17)
`D_800F483C`).

## Two-sided measurement recipe

The port carries the instant rows through a one-slot request queue in
`src/sh1_env.c` drained by `sh_env_sync_live` (`src/sh1_billboard.c`). The clean
A/B is the runtime trace plus a raster compare:

```sh
# both trees, same GLB (re-embedded from the tree under test):
FOGPOC_CUTTRACE=1 ./fog_poc --glb ERFF01.glb --cutscene-mode SIP --shot t=1,file=/tmp/x.png
```

Fixed tree prints `[cutscene] step 0: WorldEnv_PresetsSet(16, 16)` and
`[env] WorldEnv_PresetsSet(16, 16) … spot 5734 wLI 204 fog OFF 163840`; `main`
prints neither. Decoded-raster byte compare of the two PNGs: **84.9 %** of the
bytes differ (SIP's boot pair is {7,4}, fog 9.3 m; case 0 switches to preset 16,
fog off). At the END the default-clause row fires: `step -1:
WorldEnv_PresetsSet(7, 4)` (`map6_s01_2.c:557`).
