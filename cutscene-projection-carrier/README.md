# Cutscene projection carrier (W151)

Answers one question: **does the port leave `vcWork.geom_screen_dist` where the engine leaves it?**

The engine writes the cutscene projection in exactly one place — inside the driver's
DMS feed block — and that block is gated on the timer:

```c
// src/maps/map0_s00/map0_s00_2.c:225-233
if (g_Cutscene_Timer >= Q12(0.0f))
{
    Dms_CharacterTransformGet(...);                       // :227
    vcChangeProjectionValue(Dms_CameraTargetsGet(...));   // :230
    vcUserCamTarget(...); vcUserWatchTarget(...);         // :231-232
}
```

So the carrier is a **hold register**: it takes the DMS sample on the feed's ticks and keeps the
previous value on every other tick (A5 §4's hold law). The END restores it —
`vcReturnPreAutoCamWork` sets `vcWork.geom_screen_dist = SCREEN_GEOM_DIST` (`vc_main.c:269`),
which is `g_GameWork.gsScreenHeight` = 224 NTSC (`include/bodyprog/screen/data.h:47-49`).

```
make PORT=/path/to/PoC/src/fog_poc.c
DMS_DIR=/path/to/anim ./carrier            # all *.DMS in DMS_DIR
DMS_DIR=/path/to/anim ./carrier GARAGE1    # one file
```

The program `#include`s the port's unity TU, so it drives the **real** `playback_step`: it loads a
DMS, arms it, runs the per-cutscene presentation boot (the letterbox class + the
`SysFlag_CutsceneActive` column), then steps until the ended edge, reading
`sh1_vcam_cutscene_projection()` — the live carrier the render path consumes — every tick.

| Check | Law |
|---|---|
| **F1 hold** | on a tick whose feed did not run, the carrier must not change |
| **F2 never-feed** | a driver with no camera feed tail at all (`HIDDEN1`, `func_800DE1FC`, `map7_s02_2.c:1778-2085` — actor TRS only, no `Dms_CameraTargetsGet`) must never write the carrier |

Rows that boot **flagless** (`NURSE2`) are skipped: there the border's own 224→377 zoom
(`cutscene_border.c:179-182`) is a second, legitimate writer.

Exit code is non-zero if any cutscene diverges.

## Result

```
== 44 of 44 cutscenes keep the projection HOLD law     # PoC #718 / wallpaper #304
== 36 of 44 cutscenes keep the projection HOLD law     # CONTROL, pristine PoC main
   GARAGE1 130, HIDDEN1 1832, KITCHEN1 30, UFO1-5 30/30/63/30/30 never-feed writes
```

The first tick of a boot also matters: `GARAGE1` opens at `timerQ12 = -1` (the `NO_VALUE`
off-window), where the pre-fix port wrote the keyframe-0 sample (263) over the engine's 224.

**Not in this gate:** the post-END reset is a separate law with its own gate; this one stops at the
ended edge. A carrier left at 0 before the first `vcam` tick reads as 224, because
`sh1_vcam_cutscene_projection_fov()` maps `proj <= 0` to the 53.1301° NTSC default.
