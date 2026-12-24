# DMS light aim (W152)

Answers one question: **is the cutscene light-aim magnitude the form the
decomp drivers use?**

Every decomp driver that writes `g_SysWork.lightRotation` from the
LIGH/L_INT DMS pair passes the XZ delta through
`Math_Vector2MagCalcSafeQ6` (18/18 sites, e.g. `map7_s01_2.c:452`,
`map3_s02_2.c:385`, `map7_s03_3.c:5247`):

```
Q6_TO_Q12(SquareRoot0(SQUARE(Q12_TO_Q6(x)) + SQUARE(Q12_TO_Q6(z))))
```

(`math.h:184-185`; `Q12_TO_Q6 >>6` `fixed_point.h:391-392`; `SQUARE`
`arithmetic.h:9-10`; `SquareRoot0` GTE floor sqrt `libgte.h:429`;
`Q6_TO_Q12 <<6` `fixed_point.h:343-344`.)

The harness builds from the verbatim PoC lines (`dms_vec2_mag`,
`dms_ratan2_light`, `sh1_dms_light_aim` in `src/sh1_dms.c`, extracted by
marker span in `build.sh`), feeds it every `(dx,dy,dz)` sampled from the
25 rip DMS files carrying LIGH+L_IN at the engine's 136-Q12 tick step,
and compares magnitude/pitch/yaw against the decomp forms in `check.py`
(the project's atan2-trunc policy is shared by both sides; only the
magnitude term is under audit).

```
./build.sh /path/to/PoC ./light_aim_harness
python3 check.py ./light_aim_harness [ANIM_DIR]    # else $RIP/ANIM
```

## Result

```
CONTROL (pristine PoC main):
pairs=202795 mag_mismatch=178215 max|dMag|=128 pitch_mismatch=112694 max|dPitch|=22 yaw_mismatch=0  RESULT FAIL
FIXED (PoC #725 / wallpaper #309):
pairs=202795 mag_mismatch=0 max|dMag|=0 pitch_mismatch=0 max|dPitch|=0 yaw_mismatch=0  RESULT PASS
```

The pristine double-`sqrt()+0.5` form rounded the full-precision
magnitude and diverged on 87.9% of pairs (pitch up to 22 Q12 units =
1.93°); yaw never differed, isolating the defect to the magnitude term.
Bounds: the rip's Q6 square-sum peaks at 710,573 (AMUSE2), < 2^31 even
under the Ending-state <2× extrapolation, so no wrap is reachable.

No game data is stored here; point `ANIM_DIR`/`RIP` at your rip.
