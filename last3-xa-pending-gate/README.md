# last3-xa-pending-gate

Standalone C runtime harness that `#include`s `PoC/src/fog_poc.c` and executes `LAST3` (`func_800E514C`, `map7_s03_3.c:6313-6366`) steps 30..36 with a synthetic staged `Sfx_XaAudio606` (4702, `audioLength=477` + 32 tail = 509 ticks @ 60 Hz) payload.

Verifies the W166 `Sd_AudioStreamingCheck` ladder (sd_call.c:151-186) across `case 30 -> 31 -> 32 -> 33 -> 36`: the fire's SYNCHRONOUS `xaAudioIdx` set (sd_call.c:840) — `XaPlaying` on the fire tick itself; the queued stop task's `Cleanup` clearing it (:1127) — `case 31` passes there; the 8-state load walk; `EnableAudio` (:968) re-setting it — `case 33`'s VFX fires there:
- `main` (pre-fix): `case 31` (`!= XaPlaying`) conflated with `== None`, holding 255 ticks (8.50 s) until 4702 finished; `case 32` stalled 1.00 s on fallback; `case 33` fired 285 ticks (9.50 s) late with `xa_active=0`; `case 36` held 0 ticks.
- Fixed (`audit/w166-xa-check-twin`): `case 31` opens at the stop walk's Cleanup tick (~3 with the fresh fire's standing vol 0), `case 32` holds the load-gap classes (`XaLoadPending`/`AudioTaskPending`) until `EnableAudio`, `case 33` fires ~11 ticks (the teardown+load window) with `xa_active=1`, `case 36` holds ~224 ticks (`7.47 s`) until 4702 ends and the auto-stop's Cleanup drains the pool to `None`.

Build & run:
```sh
cc -O2 -std=c99 -Wno-unused-parameter -I/path/to/PoC/src harness.c -lm -o last3_xa_gate
./last3_xa_gate
```
