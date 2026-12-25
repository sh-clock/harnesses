#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <string.h>
#define main fog_poc_orig_main
#include "fog_poc.c"
#undef main

static int g_obs_fire = -1, g_obs_32 = -1, g_obs_33 = -1, g_obs_36 = -1, g_obs_37 = -1;
static int g_obs_xa_at_33 = -1;
static double g_obs_t_at_33 = -1.0;

int main(void) {
    /* Register a synthetic staged XA line 4702 (Sfx_XaAudio606, audioLength=477 ticks @ 60Hz) */
    g_disabled = 0;
    g_xaCount = 1;
    memset(&g_xa[0], 0, sizeof(g_xa[0]));
    g_xa[0].sfxId = 4702;
    g_xa[0].audioLength = 477;
    /* Give it a tiny dummy PCM voice so sh1_audio_dialogue_xa_fire takes the real payload path */
    g_voiceCount = 1;
    static int16_t dummy_pcm[64];
    memset(&g_voices[0], 0, sizeof(g_voices[0]));
    g_voices[0].pcm = dummy_pcm;
    g_voices[0].frames = 64;
    g_voices[0].rate = 44100;
    g_dlgBindCount = 1;
    g_dlgBind[0].sfxId = 4702;
    g_dlgBind[0].voiceIdx = 0;

    /* Find LAST3 compiled driver entry */
    const Sh1SemCDriver *cd = NULL;
    for (int i = 0; k_semCDrivers[i].name; i++) {
        if (!strcmp(k_semCDrivers[i].name, "LAST3")) { cd = &k_semCDrivers[i]; break; }
    }
    if (!cd) { fprintf(stderr, "FATAL: LAST3 not found\n"); return 2; }

    Sh1DmsPlayer p;
    memset(&p, 0, sizeof(p));
    sh1_dms_sem_load_compiled(&p, cd);
    p.semFnIdx = 0;
    p.semStep = 30;
    p.semAtStep = 29;
    p.timerQ12 = 313 * 4096;
    /* Prevent the walk from auto-re-entering earlier sem_end logic */

    for (int tick = 0; tick < 500; tick++) {
        sh1_dms_sem_walk(&p, 1.0 / 30.0);
        if (g_obs_fire < 0 && g_dlgStreamGen > 0) g_obs_fire = tick;
        if (g_obs_32 < 0 && p.semStep >= 32) g_obs_32 = tick;
        if (g_obs_33 < 0 && p.semStep >= 33) {
            g_obs_33 = tick;
            g_obs_xa_at_33 = sh1_audio_dialogue_xa_active();
            g_obs_t_at_33 = (double)p.timerQ12 / 4096.0;
        }
        if (g_obs_36 < 0 && p.semStep >= 36) g_obs_36 = tick;
        if (g_obs_37 < 0 && p.semStep >= 37) { g_obs_37 = tick; break; }
    }
    printf("tick_fire=%d tick_32=%d tick_33=%d (xa_active=%d timer=%.2f) tick_36=%d tick_37=%d\n",
           g_obs_fire, g_obs_32, g_obs_33, g_obs_xa_at_33, g_obs_t_at_33, g_obs_36, g_obs_37);
    int fails = 0;
    /* W166: the ENGINE's own window — the VFX fires at the load walk's
     * EnableAudio (sd_call.c:965-976), NOT at the fire: the fire's SYNC
     * xaAudioIdx set (:840) closes at the queued stop walk's Cleanup
     * (:1127; fade+Mute+PauseDisc+Cleanup), then the 8-state load walk
     * (Initialize..EnableAudio) re-opens it — 11..16 ticks after the
     * SD_Call. The 1-tick "pending" model was the reviewer-pinned
     * approximation; the pre-fix 285-tick (8.5 s) hold was the bug. */
    {
        int delay = g_obs_33 - g_obs_fire;
        if (delay < 11 || delay > 16) {
            printf("[FAIL] case 33 VFX delayed %d ticks (%.2f s) after "
                   "SD_Call(4702) — outside the engine's teardown+load "
                   "window (11..16)\n", delay, delay / 30.0);
            fails++;
        } else {
            printf("[PASS] case 33 VFX fired %d ticks (%.3f s) after "
                   "SD_Call(4702) — inside the engine's teardown+load "
                   "window\n", delay, delay / 30.0);
        }
    }
    if (g_obs_xa_at_33 != 1) {
        printf("[FAIL] 4702 NOT active when case 33 VFX fires!\n");
        fails++;
    } else {
        printf("[PASS] 4702 IS active when case 33 VFX fires\n");
    }
    if (g_obs_37 - g_obs_36 < 100) {
        printf("[FAIL] case 36 held only %d ticks (%.2f s) — did not wait for 4702 end!\n",
               g_obs_37 - g_obs_36, (g_obs_37 - g_obs_36) / 30.0);
        fails++;
    } else {
        printf("[PASS] case 36 waited %d ticks (%.2f s) for 4702 to finish\n",
               g_obs_37 - g_obs_36, (g_obs_37 - g_obs_36) / 30.0);
    }
    return fails ? 1 : 0;
}
