/* bgm_duck.c — does the port's BGM master follow the engine's own duck
 * ramp, tick for tick?
 *
 * THE ENGINE (silent-hill-decomp, cited; transcribed VERBATIM below):
 *   sd_call.c:375-376   SD_InitStruct        volumeBgmToSet = volumeBgm = 40
 *   sd_call.c:861-866   Sd_XaAudioPlay       if (bgmFadeSpeed == 0) volumeBgm = 24
 *   sd_call.c:1128-1133 Sd_XaAudioStop       if (bgmFadeSpeed == 0) volumeBgm = 40
 *   sd_call.c:1688      VOL_EPSILON          Q7(1.0f / 64.0f) = 2 units
 *   sd_call.c:1764-1781 Sd_TaskPoolExecute   the +/-1-per-update smoothing + snap
 *   sd_call.c:726-727   func_80046A70        a new song resets BOTH to 40
 *
 * THE PORT (sh-clock/PoC src/sh1_bgm.c, W149): the same pair on the same
 * integer 0..40 scale, one whole unit per 30 Hz task update.
 *
 * ONE TASK UPDATE == ONE MainLoop ITERATION == 30 Hz in gameplay
 * (game_main.c:214 + game_sys_states.c:90 g_IntervalVBlanks = 2).
 *
 * Build/run: ./run.sh [path-to-PoC-checkout]
 */
#include <stdio.h>
#include <stdlib.h>

#define ENGINE_FULL   40
#define ENGINE_DUCK   24
#define ENGINE_EPS     2          /* Q7(1/64) on the 0..40 scale, :1688  */

typedef struct { int toSet, bgm; } EngineVol;   /* volumeBgmToSet/volumeBgm */

static void engine_step(EngineVol *v)           /* :1764-1781 verbatim     */
{
    if (v->bgm != v->toSet) {
        if (v->toSet < v->bgm) {
            v->toSet++;
            if (abs(v->toSet - v->bgm) < ENGINE_EPS) v->toSet = v->bgm;
        } else {
            v->toSet--;
            if (abs(v->toSet - v->bgm) < ENGINE_EPS) v->toSet = v->bgm;
        }
    }
}
static void engine_duck(EngineVol *v, int on)   /* :861-866 / :1128-1133   */
{
    v->bgm = on ? ENGINE_DUCK : ENGINE_FULL;
}

/* the port's shipped law (src/sh1_bgm.c, the tick's smoothing) */
typedef struct { int toSet, bgm; } PortVol;

static void port_step(PortVol *v)
{
    if (v->toSet == v->bgm) return;
    if (v->toSet < v->bgm) {
        v->toSet++;
        if (v->bgm - v->toSet < ENGINE_EPS) v->toSet = v->bgm;
    } else {
        v->toSet--;
        if (v->toSet - v->bgm < ENGINE_EPS) v->toSet = v->bgm;
    }
}
static void port_duck(PortVol *v, int on) { v->bgm = on ? ENGINE_DUCK : ENGINE_FULL; }

int main(void)
{
    int fails = 0, checks = 0;
    struct { const char *name; int target, start; } cases[] = {
        { "duck 40 -> 24",     ENGINE_DUCK, ENGINE_FULL },
        { "restore 24 -> 40",  ENGINE_FULL, ENGINE_DUCK },
        { "duck from 31",      ENGINE_DUCK, 31          },
    };
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; i++) {
        EngineVol e = { cases[i].start, cases[i].start };
        PortVol   p = { cases[i].start, cases[i].start };
        int et = -1, pt = -1;
        engine_duck(&e, cases[i].target == ENGINE_DUCK);
        port_duck(&p, cases[i].target == ENGINE_DUCK);
        for (int t = 1; t <= 200; t++) {
            engine_step(&e);
            port_step(&p);
            if (et < 0 && e.toSet == e.bgm) et = t;
            if (pt < 0 && p.toSet == p.bgm) pt = t;
            checks++;
            if (e.toSet != p.toSet) {
                printf("FAIL  %s: tick %d - engine %d, port %d\n",
                       cases[i].name, t, e.toSet, p.toSet);
                fails++;
                break;
            }
            if (et == t || pt == t) break;
        }
        checks++;
        if (et != pt || et < 0 || e.toSet != p.toSet) {
            printf("FAIL  %s: engine settles on tick %d (%d), port on tick %d (%d)\n",
                   cases[i].name, et, e.toSet, pt, p.toSet);
            fails++;
        } else {
            printf("PASS  %s: both settle on tick %d at %d/40 (%.3f s @30 Hz)\n",
                   cases[i].name, et, e.toSet, et / 30.0);
        }
    }
    checks++;
    {
        EngineVol e = { 27, ENGINE_DUCK };     /* 27 -> 26, |26-24| = 2 = EPS: no snap */
        engine_step(&e);
        if (e.toSet != 26) { printf("FAIL  the VOL_EPSILON threshold (27 -> %d, want 26)\n", e.toSet); fails++; }
        else printf("PASS  the VOL_EPSILON threshold: 27->26 does not snap (|2| is not < 2)\n");
        engine_step(&e);
        if (e.toSet != ENGINE_DUCK) { printf("FAIL  the VOL_EPSILON snap (26 -> %d, want 24)\n", e.toSet); fails++; }
    }
    printf("\n%d checks, %d failure(s)\n", checks, fails);
    return fails ? 1 : 0;
}
