# the two-sided light measurement (W170)

The `g_SysWork.lightIntensity` fix (PoC PR #830) was proven with a
throw-away print of the POST-multiply light in `sh1_billboard.c`
(`sh_env_update_pose`, right after the engine's `Q12_MULT`) — never
committed:

```c
    { static int on = -1; if (on < 0) on = getenv("FOGPOC_W170LIGHT") != NULL;
      if (on) fprintf(stderr, "W170LIGHT intensity=%d flickerQ12=%d\n",
                      env->light.intensity, (int)(g_sh1xLightFlicker*4096.0f)); }
```

Run in BOTH trees (a `git worktree add` of `main` beside the branch),
same command both sides:

```sh
FOGPOC_W170LIGHT=1 ./fog_poc --glb /tmp/glbs/APU0002.glb \
    --cutscene-mode AMUSE1 --shot t=5,file=/tmp/a.png     # step 0
FOGPOC_W170LIGHT=1 ./fog_poc --glb /tmp/glbs/APU0002.glb \
    --cutscene-mode AMUSE1 --shot t=45,file=/tmp/b.png    # step 21
```

| tree | t=5 | t=45 |
|---|---|---|
| main `afa18da` | 5324 | 5324 |
| PR #830 branch | 2662 (= 0.5 × 5324) | 1913 (= 0.3594 × 5324) |

The GLB must be re-embedded from the tree under test (the W163 rule):
`python3 tools/glb_dms_embed.py --glb-dir /tmp/glbs --rooms APU0002` —
APU0002 is the room the DMS→room law binds AMUSE1 to
(`glb_dms_embed.dms_room_map()`).
