/* THE PROJECTION HOLD GATE — vcWork.geom_screen_dist must be a HOLD register
 * between the driver's camera feeds.
 *
 * The engine writes the cutscene projection in exactly one place, INSIDE the
 * driver's DMS feed block:
 *
 *     if (g_Cutscene_Timer >= Q12(0.0f))                       // map0_s00_2.c:225
 *     {
 *         Dms_CharacterTransformGet(...);                       // :227
 *         vcChangeProjectionValue(Dms_CameraTargetsGet(...));    // :230
 *         vcUserCamTarget(...); vcUserWatchTarget(...);          // :231-232
 *     }
 *
 * so every tick that block does NOT run leaves vcWork.geom_screen_dist
 * untouched — the last written value stands (A5 §4's hold law: "the camera
 * HOLDS the last set pose ... nothing moves them"). Two consequences are
 * checked here, per tick, over all 44 DMS files:
 *
 *   F1  HOLD: on a tick whose feed did not run, the carrier must not change.
 *   F2  NEVER-FEED: a driver with no camera feed tail at all (HIDDEN1,
 *       func_800DE1FC, map7_s02_2.c:1778-2085 — actor TRS only, no
 *       Dms_CameraTargetsGet) must never write the carrier, so it stays at
 *       SCREEN_GEOM_DIST for the whole scene.
 *
 * The border's no-flag 224->377 zoom (cutscene_border.c:179-182) is a SECOND,
 * legitimate writer that only runs while SysFlag_CutsceneActive is clear, so
 * the rows that boot flagless (NURSE2) are out of this gate's scope.
 *
 * Scope note: the post-END reset (vcReturnPreAutoCamWork, vc_main.c:269) is a
 * separate law with its own gate; this one stops at the ended edge.
 */

#define main fog_poc_main
#include PORT
#undef main
#include "paths.h"

#include <dirent.h>

#define SCREEN_GEOM_DIST 224   /* screen/data.h:49, NTSC gsScreenHeight */

static int run(const char *name) {
    static Sh1DmsPlayer player;
    memset(&player, 0, sizeof player);
    if (!sh1_dms_load(&player.dms, h_dms(name))) return -1;
    sh1_dms_player_init(&player, 1.0);
    sh1_dms_driver_attach(&player);
    /* the real arm: the per-cutscene letterbox class + the SysFlag_CutsceneActive
     * column that decides whether the border's zoom shares the carrier. */
    sh1_cutscene_presentation_boot(h_dms(name));
    int flag = sh1_cutscene_sysflag_active();

    CamOverrideFixed ovr;
    memset(&ovr, 0, sizeof ovr);
    ovr.useFixed = 1; ovr.fovDeg = 60.0f; ovr.cut = &player;

    Playback P; memset(&P, 0, sizeof P); P.speed = 1.0; P.fps = 30.0;
    CamTrack tr; memset(&tr, 0, sizeof tr);

    int f1 = 0, f2 = 0, ticks = 0, fed = 0;
    int prev = sh1_vcam_cutscene_projection();   /* 0: the vcam never booted */
    int firstF1 = -1, firstF2 = -1;

    for (int k = 0; k < 30000 && !player.ended; k++) {
        playback_step(&P, &tr, 1.0 / 30.0, 1.0, &ovr);
        static short pcm[2048];
        int m = g_audioRate / 30;
        while (m > 0) { int q = m > 1024 ? 1024 : m; mix_frame_at(pcm, q); m -= q; }
        /* the ended edge runs vcReturnPreAutoCamWork (vc_main.c:269) — its own
         * write, outside the hold law; stop before judging it. */
        if (player.ended) break;

        int32_t a[3], b[3], proj = 0;
        int feed = sh1_dms_camera_targets(&player, a, b, &proj);
        int got  = sh1_vcam_cutscene_projection();
        int bstate = sh1_cutscene_border_state();
        ticks++;
        if (feed == 1) fed++;

        if (!flag) { prev = got; continue; }        /* the border owns it */

        if (feed != 1) {
            /* F1 — the hold law */
            if (got != prev) {
                if (firstF1 < 0) firstF1 = k;
                f1++;
            }
            /* F2 — a never-feeding driver must not have written anything */
            if (!fed && got != 0 && got != SCREEN_GEOM_DIST) {
                if (firstF2 < 0) firstF2 = k;
                f2++;
            }
        }
        prev = got;
    }

    int bad = f1 + f2;
    fprintf(stderr, "%-9s flag=%d ticks=%5d fed=%5d  hold-violations=%4d  never-feed-writes=%4d%s\n",
            name, flag, ticks, fed, f1, f2, bad ? "  <-- DIVERGES" : "");
    if (bad)
        fprintf(stderr, "          first hold violation tick %d, first never-feed write tick %d\n",
                firstF1, firstF2);
    return bad;
}

int main(int argc, char **argv) {
    freopen("/dev/null", "w", stdout);
    int files = 0, bad = 0;
    if (argc > 1) {
        for (int i = 1; i < argc; i++) {
            int r = run(argv[i]);
            if (r < 0) { fprintf(stderr, "%s: load fail\n", argv[i]); continue; }
            files++; bad += r != 0;
        }
    } else {
        DIR *d = opendir(h_dir());
        struct dirent *e;
        if (!d) { fprintf(stderr, "no such dir %s\n", h_dir()); return 2; }
        while ((e = readdir(d))) {
            size_t L = strlen(e->d_name);
            if (L < 4 || strcmp(e->d_name + L - 4, ".DMS")) continue;
            char base[64];
            snprintf(base, sizeof base, "%.*s", (int)(L - 4), e->d_name);
            int r = run(base);
            if (r < 0) { fprintf(stderr, "%s: load fail\n", base); continue; }
            files++; bad += r != 0;
        }
        closedir(d);
    }
    fprintf(stderr, "== %d of %d cutscenes keep the projection HOLD law\n",
            files - bad, files);
    return bad != 0;
}
