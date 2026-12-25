# cutscene-row-residue

**Question it answers:** which statements inside the decomp's cutscene
driver `case` bodies does the port's semantic extractor NOT recognise —
i.e. which engine calls in the cutscene path are silently dropped?

## How

`tools/gen_driver_semantics.py` (PoC) walks every case body and turns the
recognised statements into rows. A statement that matches no
`CALL_PATTERNS` entry falls through the chain and vanishes. This harness
is that file with a residue recorder spliced into the fall-through tail of
`sweep_driver()`: every unmatched statement inside a `case` body is
appended to `RESIDUE` and dumped to JSON at the end of `main()`.

The splice is the ONLY difference from the shipped tool, so the
classification it reports is the shipped extractor's own.

## Run

```sh
cp gen_driver_semantics_residue.py <PoC>/tools/_audit_residue.py
cd <PoC> && python3 tools/_audit_residue.py \
    --decomp <silent-hill-decomp> --rip-root <sh1_assets> --out /tmp/ds.json
# the residue lands in /home/user/audit/residue.json (edit the path in
# dump_residue()/the main() hook); aggregate with:
python3 - <<'PY'
import json, re, collections
d = json.load(open('/home/user/audit/residue.json'))
c = collections.Counter(re.sub(r'\(.*', '(', r['stmt']) for r in d)
for k, v in c.most_common(40): print(v, k[:100])
PY
```

## What it found (W170, 2026-12-25)

1425 unmatched statements. The families that matter for the cutscene path,
with the corpus counts the run reported:

| family | count | meaning |
|---|---|---|
| `g_SysWork.lightIntensity = Q12(x)` | 89-102 | the world-light multiplier — **fixed** in PoC PR #830 |
| `LensFlare_LensFlareEnable/Disable()` | 39 | flare inhibit, per case body |
| `Event_CharaAnimCmdExecute(...)` | 32 | anim-state commands |
| `Game_TurnFlashlightOn()` | 22 | flashlight state |
| `Sfx_WithFlagsPlay(...)` | 23 | the forms the `sfxPos` pattern still rejects (a symbol/local/`NPC_CHARA(n).position` source, a bare-int volume, `Q8_CLAMPED`) |
| `Game_FlashlightAttribsSet()` | 20 | light attribs restore |
| `Particle_UfoSpawn(...)` | 19 | UFO particles |
| `WorldEnv_PresetsSet/TransitionStart(...)` | 25 | env/fog presets mid-cutscene |
| `WorldGfx_CharaModelTransparentSet(...)` | 10 | chara transparency |
| `Sd_SfxAttributesUpdate(...)`, `Sd_XaPreLoadAudioPreTaskAdd(...)` | 9 | live SFX attribute + XA preload |

Caution: a residue line is a *candidate*. Some families are handled by a
different stage (e.g. `Particle_UfoSpawn` rows are modelled by
`sh1_ufo.c`'s own per-driver table — not by the row extractor), so each
candidate must be traced to its consumer before it is called a defect.
