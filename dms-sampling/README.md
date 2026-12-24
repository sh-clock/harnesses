# DMS sampling (W152)

Answers one question: **does the port's DMS sampling pipeline match the
decomp's `Dms_*` sampling (`src/bodyprog/chara/dms.c:54-323`) exactly, on
every rip cutscene, at the engine's own timer step?**

The harness builds from the **verbatim** PoC lines (mechanically
extracted by `build.sh` by function-name span — the Q12 macros and view
types, `dms_fits`/`dms_entry_view_init`, `sh1_dms_parse_buf`,
`sh1_dms_free`, and the whole sampling pipeline
`dms_keyframe_idx_get` … `dms_character_transform_get`), runs them over
every `*.DMS` in the rip's ANIM folder, and prints the camera target +
projection and every actor's TRS at every 136-Q12 engine tick
(`526*1063>>12`, `game_main.c`), `check.py` compares each row against an
independent Python model of the decomp forms — including the s16 field
stores (`formats/dms.h` `SVECTOR3`) and the i32 wrap on the origin add
(`Q8_TO_Q12(f + origin)`, `dms.c:115-117` / `:164-171`).

```
./build.sh /path/to/PoC ./sampling_harness
python3 check.py ./sampling_harness [ANIM_DIR]     # else $RIP/ANIM
```

## Result

```
files=44 checked=1558303 mismatches=0
RESULT PASS
```

Clean bill at the W152 audit (PoC main `40022ec`): the segment-state /
hold-range walk, the Ending-state extrapolation (alpha up to 8191), the
shortest-arc `Dms_AngleLerp`, and `Q12_MULT_PRECISE` are all exact on the
full rip corpus. Data facts re-verified alongside: all 44 files have
contiguous segments starting at 0 with counts ≥ 1, ≤ 10 character
entries, ≤ 37 segments, and camera `projectionDistance` ∈ [127, 387]
(never ≤ 0). `Dms_FovScaleGet`/`Dms_RotationsCompare` are `@unused` with
no decomp callers, so their absence in the port is not a divergence.

No game data is stored here; point `ANIM_DIR`/`RIP` at your rip.
