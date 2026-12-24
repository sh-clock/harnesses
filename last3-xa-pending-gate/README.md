# last3-xa-pending-gate

Standalone C runtime harness that `#include`s `PoC/src/fog_poc.c` and executes `LAST3` (`func_800E514C`, `map7_s03_3.c:6313-6366`) steps 30..36 with a synthetic staged `Sfx_XaAudio606` (4702, `audioLength=477` + 32 tail = 509 ticks @ 60 Hz) payload.

Verifies the `sd_call.c:155-171, 828-835` `g_Sd_XaTaskPending` state transition across `case 30 -> 31 -> 32 -> 33 -> 36`:
- `main` (pre-fix): `case 31` (`!= XaPlaying`) conflated with `== None`, holding 255 ticks (8.50 s) until 4702 finished; `case 32` stalled 1.00 s on fallback; `case 33` fired 285 ticks (9.50 s) late with `xa_active=0`; `case 36` held 0 ticks.
- Fixed (`audit/last3-xa-pending-gate`): `case 31` opens on tick 0 (`XaLoadPending != XaPlaying`), `case 32` waits 1 tick for `XaPlaying`, `case 33` fires at tick 1 (`0.033 s`) with `xa_active=1`, `case 36` holds 224 ticks (`7.47 s`) until 4702 ends.

Build & run:
```sh
cc -O2 -std=c99 -Wno-unused-parameter -I/path/to/PoC/src harness.c -lm -o last3_xa_gate
./last3_xa_gate
```
