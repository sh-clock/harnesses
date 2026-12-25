# lens-flare-inhibit

**Question it answers:** which cutscene drivers turn the lens flare (and the
water shimmer) OFF for their cutscene, which turn it back on, and which never
do — i.e. the `LensFlare_LensFlareDisable()` / `LensFlare_LensFlareEnable()`
case-body census, plus the recipe for measuring the PoC's flare flag.

## The engine law

```c
/* silent-hill-decomp src/bodyprog/fx/lens_flare.c:36-44 */
void LensFlare_LensFlareDisable(void) { g_LensFlareWork.flare_inhibit_f = true;  }
void LensFlare_LensFlareEnable(void)  { g_LensFlareWork.flare_inhibit_f = false; }
```

* `lens_flare.c:50-52` — the exec's first gate after the call gate:
  `if (!g_LensFlareWork.flare_inhibit_f)`. The SAME flag gates the
  water-shimmer zone walk, so both effects are held off together.
* `lens_flare.c:28-35` — `shLensFlareInit` (map load) is the only other writer;
  nothing clears the flag inside the cutscene path itself.

## census.py

Walks every corpus driver function (the `driverFns` list in
`<PoC>/tools/driver_semantics.json`), finds the two calls inside `case` bodies
and reports the per-driver shape (paired / disable-only / enable-only). Needs
only the decomp:

```sh
python3 census.py --decomp <silent-hill-decomp> \
    --sem <PoC>/tools/driver_semantics.json
```

## Two-sided measurement recipe (the PoC's flare flag)

The flag reaches the frame through `src/sh1_fx_pass.c`'s exec gate; a
revertable print at that gate is the clean A/B:

1. in the tree under test add, immediately above `int flareExecF = ...`,
   ```c
   if (getenv("FOGPOC_W171LF"))
       fprintf(stderr, "[w171lf] fx_pass: flareInhibit=%d\n",
               g_flaresys.flareInhibit);
   ```
2. `make -j2`; run the same room + the same command on both trees:
   ```sh
   FOGPOC_W171LF=1 ./fog_poc --glb APUFFFF.glb --cutscene-mode AMUSE2 \
       --shot t=2,file=/tmp/x.png
   ```
3. `git checkout src/sh1_fx_pass.c` in BOTH trees when done.

Measured 2026-12-25 (W171): `main` @ `147d70c` → `flareInhibit=0` (the pre-fix
walk never disables) vs the fix branch → `flareInhibit=1` (AMUSE2 case 0
`map6_s04_2.c:2767`, re-enabled by its default clause `:3164`). The flare must
be embedded in the GLB from the tree under test (`cp <room>.glb glbs_test/ &&
python3 tools/glb_dms_embed.py --glb-dir glbs_test --rooms <ROOM>`) or the run
measures the old container.

`census.py`'s own count reads **38 hits / 18 drivers** = 36 distinct sites
(AMUSE2 and AMUSE2B share one fn, counted twice) + NURSE2's twin fns; the
`file:line` it prints is FUNCTION-relative, so quote the extractor's absolute
cites for anything else.

Census result (W171): 36 sites / 18 driver fns / 0 guarded; 12 drivers
disable-at-first-case + enable-in-default, GARAGE1 and NURSE2 toggle
mid-cutscene, and AQRM (`map4_s01_2.c:856`) + HSPTL4 (`map4_s04_2.c:326`)
disable and NEVER enable — the flag stays set until the next map load.
