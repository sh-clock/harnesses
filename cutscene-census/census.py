#!/usr/bin/env python3
"""census.py — CENSUS_W207: THE ALL-CUTSCENE CENSUS HARNESS.

THE QUESTION (the owner's standing demand): "You must sequentially go
through all cutscenes in order, MANY still have missing content and
missing animations and sounds... ALL cutscenes need to be played exactly
how the ps1 would."  Which of the 44 disc cutscenes is missing what,
walked through THE PORT ITSELF (the port's own walk is the test subject)?

THE WALK SURFACE (the correction is load-bearing, verified empirically):
  The task's stated form was
      fog_poc --cutscene NAME --input <repo>/input --duration <DMS total>
              --shot t=0,file=/dev/null
  --shot t=0 does NOT walk: the deterministic stills path fast-forwards
  the playback session `while (tSim < shots[i].t - 1e-12)` (sh1_main.c in
  the PoC, the shots loop) — at t=0 ZERO ticks run (probed: 0
  [steptrace] rows, instant exit), and --duration is realtime/benchmark-
  only there (its own --help text: "auto-quit realtime/benchmark at track
  time S"; the shots loop never reads A.duration).  The harness therefore
  keeps the task's exact flag SHAPE — --duration <the DMS total seconds>
  AND --shot — but puts the walk budget in the SHOT TIME:
      fog_poc --cutscene NAME --input <input dir> --duration <DMS s @30>
              --shot t=<budget>,file=/dev/null
  which is the same engine-faithful deterministic fast-forward the PoC's
  own gates use (bgm_crossfade_test.py boots cutscenes with
  `--shot t=<secs>`).  Each whole tick advances the port's own DMS walk
  (playback_step -> the W181 per-step cadence grid), with no per-frame
  rendering (one /dev/null frame at the end) — a 1800-second session
  walks in ~1-5 wall seconds, so all 44 fit easily inside the task's
  per-cutscene timeout.

THE TRACE TOGGLES (every one documented with its source site):
  FOGPOC_STEPTRACE=1  the per-tick [steptrace] row
                     (src/sh1_dms.c, the semStep walk top: "step= fn=
                     timer= msgIdx= audioIdx="; the legacy walk's own
                     second site near the bottom).
  FOGPOC_CUTTRACE=1   the [cuttrace]/[cutscene] step prints' gate
                     (sh1_dms_step_trace(): verbose || FOGPOC_CUTTRACE,
                     src/sh1_dms.c ~:222) — the SetState prints, the
                     READ-PAST fire note, the player-status writes.
  FOGPOC_VERBOSE=1   the LOG_DBG tier (sh1_main.c g_verbose, the env
                     twin of --verbose) — WITHOUT it the
                     "[cutscene] msg N starts at step S" and the
                     "[audio] dialogue XA fires/no payload staged" rows
                     are NEVER printed (they are LOG_DBG, sh1_audio.c /
                     sh1_dms.c) and a census would falsely report every
                     cutscene as missing all dialogue.

THE VINTAGE (the sibling-checkout shield): the census COPIES the binary
+ input/ + the default room GLB into $WORK/vintage/ and runs everything
from that directory (cwd = the vintage, --input = the vintage's input).
The shared PoC checkout can be re-branched by sibling agents mid-run
(this happened while writing the harness); the census must not be
perturbed by it, and the report must name the exact binary it walked.
The vintage's input/anim is verified byte-identical to $RIP/ANIM (the
44-file corpus) before any walk.

THE ENGINE-SIDE TRUTH: tools/driver_semantics.json of the PoC checkout
(the decomp-derived tables).  Per cutscene the report puts the walk's
actuals beside the table's expecteds and the DIFF column is the census's
output.  Scoping: rows are filtered to the PRIMARY overlay (the
fnGroups[0] overlay — NURSE1's tables carry the map7_s01 walk plus its
map7_s02 twin; the standalone walk arms the primary), with the
out-of-scope twin count reported separately.

USAGE
  python3 census.py [--only NAME,...] [--out DIR] [--budget S]
                    [--budget2 S] [--timeout S] [--jobs N]
                    [--keep-vintage]
  Env: POC   (default /home/z/projects/SH/work/PoC)
       RIP   (default /home/z/projects/SH/work/sh1_assets)
       SEM   (default $POC/tools/driver_semantics.json)
       WORK  (default /tmp/census_w207; build artifacts, never committed)
Exit 0 = every cutscene walked and parsed (the GAPS themselves are the
census's finding, not a harness failure); 1 = a harness-level failure
(missing binary, bad vintage, a TIMEOUT/CRASH row, an unparseable walk).

Writes: $WORK/vintage/ (the snapshot), $WORK/logs/<NAME>.{probe,walk}.log,
        $WORK/census.json, $WORK/census.csv, $WORK/census_report.md.
"""
import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

# ---------------------------------------------------------------- env ----
POC = os.environ.get("POC", "/home/z/projects/SH/work/PoC")
RIP = os.environ.get("RIP", "/home/z/projects/SH/work/sh1_assets")
SEM = os.environ.get("SEM") or os.path.join(
    POC, "tools", "driver_semantics.json")
ANIM_TAB = os.path.join(POC, "tools", "cutscene_anim_status.json")
# W227: the W181 per-step cadence table — each walk's OWN vb grid (the
# 'NAME.fnGroup' rows carry the measured meanVB: the vblanks one tick
# consumes on the 60 Hz vb clock)
CADENCE_PATH = os.path.join(POC, "tools", "driver_cadence.json")
ROOM_TAB = os.path.join(POC, "tools", "room_cutscene_table.json")
WORK = os.environ.get("WORK", "/tmp/census_w207")

XA_MIN = 4096          # sd_call.c's XA play family floor (id >= 4096)
GSD_ROWS = 727         # gSDXATable row count — the read-past tail filter

# ------------------------------------------------------------ regexes ----
# the probe's DMS stats line (sh1_dms.c, the loader's staging print):
#   "[cutscene] input/anim/DWSTWY.DMS: 1 segments, 203 playback frames
#    (6.77 s @30), origin (...), camera 203 kf / 0 holds, 3 actors:
#    NAME(12 kf/3 holds) ..."
STAGE_RE = re.compile(
    r"\[cutscene\] (\S+): (\d+) segments, (\d+) playback frames "
    r"\(([0-9.]+) s @30\).*camera (\d+) kf / (\d+) holds, (\d+) actors?: ?(.*)")
ARMWALL_RE = re.compile(
    r"camera track active, rate \d+ playback frames / s "
    r"\(total ([0-9.]+) s wall\)")
STAGED_N_RE = re.compile(r"\[cutscene\] (\d+) cutscene\(s\) staged")
ACTOR_RE = re.compile(r"(\S+)\((\d+) kf/(\d+) holds\)")
SEMARMS_RE = re.compile(
    r"\[cutscene\] driver SEMANTICS armed(?: \(W122 walk:|\s+from the COMPILED"
    r" tables \()[^)]*\)")
NOAUDIOPROG_RE = re.compile(r"\[audio\] NO cutscene program for (\S+)")

# the walk's events
STEPTRACE_RE = re.compile(
    r"\[steptrace\] step=(-?\d+) fn=(-?\d+) timer=(-?[0-9.]+) "
    r"msgIdx=(-?\d+) audioIdx=(-?\d+)")
END_RE = re.compile(
    r"\[cutscene\] driver walk: the DEFAULT clause — the cutscene END "
    r"\(step (-?\d+)\)")
MSGSTART_RE = re.compile(r"\[cutscene\] msg (\d+) starts at step (-?\d+)")
XA_FIRE_RE = re.compile(r"\[audio\] dialogue XA fires: sfxId (\d+)")
XA_DATA_RE = re.compile(r"\[audio\] dialogue XA sfxId (\d+): no payload staged")
XA_READPAST_RE = re.compile(
    r"\[cuttrace\] the READ-PAST fire: audioCmds\[(\d+)\] = (\d+)")
SETSTATE_RE = re.compile(
    r"\[cutscene\] step (-?\d+): (\S+) SetState (\d+) \(Chara_AnimStateSet")
SETSTATE_ARMED_RE = re.compile(
    r"\[cutscene\] step (-?\d+): PLAYER SetState (\d+) ARMED")
SETSTATE_GATE_RE = re.compile(
    r"\[cutscene\] step (-?\d+): the playback-end gate PASSES "
    r"\(Player_AnimPlaybackStateGet\(\) == End\) — PLAYER SetState (\d+) fires")
NPCSETSTATE_RE = re.compile(
    r"\[cutscene\] t=[0-9.]+: NPC(\d+) SetState (\d+) \(the generated "
    r"npcSetState row")
PLSTATUS_RE = re.compile(
    r"\[cuttrace\] step (-?\d+): the player's status (\d+)")
STATUS_INCDEC_RE = re.compile(
    r"\[cutscene\] step (-?\d+): ModelAnim_Status(Increment|Decrement)"
    r"\(&NPC_CHARA\((\d+)\)")
SFX_FIRE_RE = re.compile(r"\[sfx\] (\d+) fires \(SdVoKeyOn")
SFX_DIRECT_RE = re.compile(r"\[sfx\] (\d+): the DIRECT radio form")
SFX_PITCH_RE = re.compile(r"\[sfx\] (\d+): the PITCH form")
SFX_REJECT_RE = re.compile(r"\[sfx\] (\d+) REJECT")
SFX_STOP_RE = re.compile(r"\[sfx\] SFX (\d+) stop:")
SDCALL_RE = re.compile(r"\[audio\] SD_Call\((\d+)\): the XA stop task arms")
SKIP_RESET_RE = re.compile(r"\[cutscene\] step (-?\d+): the SKIP")


def xa_family(i):
    """The XA play family: id >= 4096 with a live gSDXATable row (the
    read-past tail — e.g. UFO2's 9315, row 1123 of 727 — is excluded)."""
    return i is not None and i >= XA_MIN and (i & 0xFFF) < GSD_ROWS


# ------------------------------------------------------------- vintage ----
def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def git_head(path):
    try:
        return subprocess.run(
            ["git", "-C", path, "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=30
        ).stdout.strip()
    except Exception:                                    # noqa: BLE001
        return "unknown"


def build_vintage(work, log):
    """The snapshot: binary + input/ + the default room GLB, in its own
    directory.  Runs are cwd'd here so a sibling checkout of the shared
    PoC tree mid-run cannot perturb the census."""
    vin = os.path.join(work, "vintage")
    if os.path.isdir(os.path.join(vin, "fog_poc")):
        log("vintage already present (%s) — reusing" % vin)
        return vin
    os.makedirs(vin, exist_ok=True)
    t0 = time.time()
    shutil.copy2(os.path.join(POC, "fog_poc"), vin)
    shutil.copytree(os.path.join(POC, "input"),
                    os.path.join(vin, "input"),
                    ignore=shutil.ignore_patterns("SND"),
                    dirs_exist_ok=True)
    # the camdat default scene (the boot's models[0].file room GLB) —
    # the standalone walk boots the default room; without it the boot
    # has no scene to render its single /dev/null frame into
    for cand in ("THRF9FD.glb",):
        src = os.path.join(POC, cand)
        if os.path.isfile(src):
            shutil.copy2(src, vin)
    # the corpus cross-check: the vintage's anim == the rip's ANIM
    rip = sorted(f for f in os.listdir(os.path.join(RIP, "ANIM"))
                 if f.endswith(".DMS"))
    vint = sorted(f for f in os.listdir(os.path.join(vin, "input", "anim"))
                  if f.endswith(".DMS"))
    if rip != vint:
        raise SystemExit("FATAL: vintage input/anim != $RIP/ANIM "
                         "(%d vs %d files)" % (len(vint), len(rip)))
    bad = [f for f in rip
           if md5(os.path.join(RIP, "ANIM", f)) !=
           md5(os.path.join(vin, "input", "anim", f))]
    if bad:
        raise SystemExit("FATAL: vintage DMS md5 mismatch vs the rip: %s"
                         % ", ".join(bad))
    log("vintage built in %.1fs (binary md5 %s, 44 DMS == the rip, "
        "PoC HEAD %s)" % (time.time() - t0, md5(os.path.join(vin, "fog_poc"))
                          [:12], git_head(POC)))
    return vin


# ---------------------------------------------------------- the tables ----
def load_truth():
    """The engine-side truth per cutscene, from the PoC's own
    decomp-derived tables (driver_semantics.json + the anim-status table
    + the room table for context)."""
    sem = json.load(open(SEM))
    anims = json.load(open(ANIM_TAB))
    rooms = json.load(open(ROOM_TAB))
    truth = {}
    for name, a in sem["drivers"].items():
        fgs = a.get("fnGroups") or []
        primary = (fgs[0].get("overlay") if fgs and
                   fgs[0].get("overlay") else
                   ((a.get("overlays") or ["?"])[0]))
        def in_scope(rows):
            return [r for r in (rows or [])
                    if (r.get("overlay") or primary) == primary]
        msgs_all = a.get("msgs") or []
        msgs = in_scope(msgs_all)
        # W233: THE EXPECTED-SET LAW (the honest voiceline frontier).
        # (1) FN-GROUP SCOPE: the default boot arms the FIRST fn group;
        # a later group walks only when its dispatch is 'sequential'
        # (the chain/hand-off class). An EVENT-dispatched non-first
        # group (AQRM's fg1 = func_800D3420, eventParam 5 — the
        # map-event row [17] arm) has NO default walk surface: its rows
        # are reported OUT OF SCOPE (the msgsOutOfScope precedent), and
        # the port's own knob/E-SPLIT E2E covers them
        # (tools/tests/w233_aqrm_machine2_test.py).
        fgs_disp = [(g.get("dispatch") or "")
                    for g in (a.get("fnGroups") or [])]

        def group_walked(gi):
            if gi == 0:
                return True
            return gi < len(fgs_disp) and fgs_disp[gi] == "sequential"

        msgs_walked = [m for m in msgs
                       if group_walked(m.get("fnGroup", 0))]
        msgs_arm_scope_skipped = len(msgs) - len(msgs_walked)
        # W236: THE EXPECTED-SET LAW EXTENSION (the W234p census's three
        # artifact classes, sample-verified per the AQSH1 lesson — the
        # per-row verdicts in download/W236_census_class_verification.md):
        # (1b) THE CHAIN-BRANCH SCOPE (the #1287 law): a fn group whose
        # fn is the TRUE side of the master dispatcher's own flag branch
        # (LAST12: `if (Savegame_EventFlagGet(EventFlag_449))
        # func_800E3F30(); else { D_800F4805++; func_800E4714(); }`,
        # map7_s03_3.c:5325-5339 — the driver's chain.branches[] rows)
        # has NO default-walk surface: every savegame flag replays FALSE
        # and the default walk runs the ELSE callee.
        chain = a.get("chain") or {}
        branch_true_fns = set()
        for b in (chain.get("branches") or []):
            if b.get("flag") and b.get("true"):
                branch_true_fns.add(str(b["true"]).split(":")[-1])
        def row_fn_short(r):
            return (r.get("fn") or "").split(":")[-1]
        def branch_in_scope(r):
            return row_fn_short(r) not in branch_true_fns
        # (1c) THE SAME-FN BRANCH-PAIR LAW (the W183-F4 law, sh1_dms.c
        # sem_msg_at): two msg rows at one (fnGroup, step) in the SAME
        # driver fn are one case body's if/else sites (GARAGE1 case 28,
        # map5_s03_2.c:510-522 — the corpus's ONLY pair): the flags-FALSE
        # default fires exactly ONE — the ELSE side, the LAST row.
        by_pair = {}
        for m in msgs_walked:
            k = (m.get("fnGroup", 0), m.get("step"), row_fn_short(m))
            by_pair.setdefault(k, []).append(m)
        # (1d) THE GUARDED-STEPSET SKIP: a stepSet whose guard fires on
        # the flags-FALSE side (the `!Savegame_EventFlagGet` form,
        # map5_s03_2.c:374-381; or the else-of form, map7_s03_3.c:6845-
        # 6853) jumps its open (step, target) range on the default walk
        # — the steps between are never visited.  A POSITIVE-flag guard
        # (UFO5 case 10, map6_s02_2.c func_800CFC34) is the opposite:
        # the target is the flag-TRUE seam, unreachable by default.
        skip_steps = set()          # (fnGroup, step) never walked
        flag_tail = {}              # fnGroup -> first flag-TRUE step
        for r in (a.get("stepSet") or []):
            guard = r.get("guard") or ""
            if "EventFlag" not in guard:
                continue
            st, tg, fg = r.get("step"), r.get("target"), r.get("fnGroup", 0)
            if not isinstance(st, int) or not isinstance(tg, int):
                continue
            if ("!" in guard and "EventFlag" in guard) or "else (of" in guard:
                for s in range(st + 1, tg):
                    skip_steps.add((fg, s))
            elif tg > st:
                flag_tail[fg] = min(flag_tail.get(fg, tg), tg)
        msgs_exp = []
        for m in msgs_walked:
            if not branch_in_scope(m):
                continue
            k = (m.get("fnGroup", 0), m.get("step"), row_fn_short(m))
            grp = by_pair.get(k) or [m]
            if len(grp) > 1 and m is not grp[-1]:
                continue           # the if-side row: the ELSE covers it
            if (m.get("fnGroup", 0), m.get("step")) in skip_steps:
                continue
            msgs_exp.append(m)
        walked_groups = {gi for gi in range(max(len(fgs), 1))
                         if group_walked(gi)}
        # (2) THE PAGE-CONSUMPTION PREFIX (events_util.c:564-578 +
        # map_msg.c:118-120/:277-283): one audioCmd fire per Finish
        # return — the INIT + one per page advance into a NON-~J2
        # successor (the ~J2/VoiceStream advance returns Idle BEFORE
        # the fire, map_msg.c:271-275) — so the engine consumes exactly
        # sum(pages) - ~J2-successor positions of each shared array;
        # the positions past that are data the engine never plays (the
        # old union-of-the-whole-array law expected all of them).
        # (2b) THE LIVE-INSTANCE RE-DISPLAY LAW (map_msg.c:74-77): a
        # msg row re-calling a msgIdx whose prior display is STILL LIVE
        # at the re-call contributes NO pages — `if (activeMapMsgIdx !=
        # mapMsgIdx) isMsgStringSet = false` leaves the instance
        # running. VERIFIED CASE (the W227 handoff's open question,
        # computed): AQSH1's msg18@15 — the step-13 display's page 1
        # carries ~J0(2.8) = 2.8 s while the case-13 timer window is
        # (56-29)/16 = 1.6875 s (Event_CutsceneTimerAdvance.h:20-42),
        # so the auto-advance to case 15 lands MID-PAGE-1: the engine
        # CONTINUES the live instance (no re-INIT, no extra fire; the
        # port's own walk shows the same law — census_w226 logs/AQSH1.
        # log: msgIdx=18 live from step 13 through 15). The re-display
        # rows of the 15-cutscene family (NURSE1 17@6, HSPTL2 28@24,
        # CHRC 29@13/15/17, ...) are the same class (the W207
        # hand-checks). The OPPOSITE (fresh re-INIT) class exists only
        # when the prior display FINISHES before the re-call
        # (map_msg.c:305-310 clears isMsgStringSet at SelectEntry0) —
        # AMUSE2's msg47@4/@9 (the 1-page ~J0(1.0) finishes at ~1.7 s,
        # before the case-7 re-call at 3.8 s — sh1_dms.c's W197
        # sem_boot_audio_seed banner documents the same law), which is
        # why AMUSE2's re-display row KEEPS its pages here. The
        # per-case timing wave (the W222 class) replaces this table.
        LIVE_CARRY_REDISPLAY = {("AQSH1", 18)}
        seen_msgidx = set()
        fires_by_arr = {}
        for m in msgs_walked:
            arr = m.get("audioArr")
            if not arr:
                continue
            key = (m.get("fnGroup", 0), m.get("msgIdx"))
            pages = m.get("pages") or []
            n = len(pages)
            for g in range(1, len(pages)):
                if "~J2" in (pages[g] or ""):
                    n -= 1       # the VoiceStream advance: no fire
            if (name, m.get("msgIdx")) in LIVE_CARRY_REDISPLAY \
                    and key in seen_msgidx:
                n = 0           # the live-carried re-display: no pages
            seen_msgidx.add(key)
            fires_by_arr[arr] = fires_by_arr.get(arr, 0) + n
        arrays = a.get("arrays") or {}
        # (4) THE SPLIT-SECOND-HALF CONTINUATION SEED (the W197 law,
        # sh1_dms.c's sem_boot_audio_seed — pinned by
        # tools/tests/w197_amuse2_chain_test.py): AMUSE2B's standalone
        # boot seeds the ONE machine cursor (&D_800EBA64) at 13 — the
        # AMUSE2 half's 13 fires carry (the engine's single cursor
        # never resets at the swap, map6_s04_2.c:2752) — so the
        # expected positions are seed..seed+fires-1, not 0..fires-1.
        SPLIT_SECOND_HALF_SEED = {"AMUSE2B": 13}
        seed0 = SPLIT_SECOND_HALF_SEED.get(name, 0)
        exp_xa = []
        for arr, fires in sorted(fires_by_arr.items()):
            vals = (arrays.get(arr) or {}).get("values") or []
            for c in vals[seed0:seed0 + fires]:
                if xa_family(c):
                    exp_xa.append(c)
        # (3) THE animTimers' OWN XA (the KITCHEN1 4731 class,
        # map7_s02_2.c:1551 — the cap-if's SD_Call is a real engine
        # fire the old msg/sfx-only law never expected)
        for r in in_scope(a.get("animTimers")):
            i = r.get("sfxId", -1)
            if xa_family(i):
                exp_xa.append(i)
        sfx = in_scope(a.get("sfxCalls"))
        xasfx = []
        for s in sfx:
            i = s.get("sfxId", 0)
            if xa_family(i) and i not in xasfx:
                xasfx.append(i)
        exp_xa += xasfx
        # the steps the driver's switch owns (in-scope rows, steps >= 0)
        steps = set()
        for k in ("msgs", "sfxCalls", "charaStates", "animFlags",
                  "stepInc", "stepSet", "stepReset", "fades", "spawns",
                  "spawns2", "timerSteps", "waits", "crossfades",
                  "flagWrites", "lightIntensities", "lensFlares",
                  "timerC6s", "lightOrbits", "smokeStages", "falls",
                  "dmsReads", "vibPlays", "rumbles", "machineSets",
                  "worldEnvPairs", "newSongs", "songChanges", "ufoSpawns",
                  "fireStarts", "fireKills", "heroRotYs", "humLoops",
                  "lookAtPointAlts", "lightSets", "lightOrbitParams",
                  "charaMaterialSets", "charaTransparents", "charaClears",
                  "bloodSplashes", "bloodPools", "bloodClears",
                  "sfxPoses", "dmsLoads", "dmsIndexWrites", "fxFlags",
                  "awaitAnims", "audioGates", "timerSets", "animTimers",
                  "gaps", "loadBranches", "weathers", "boneCams",
                  "camSets", "camShifts"):
            for r in in_scope(a.get(k)):
                s = r.get("step")
                if isinstance(s, int) and s >= 0:
                    steps.add((r.get("fnGroup", 0), s))
        # the skip-gate target steps join the owned range (the skip
        # itself walks them on a press; the headless walk never presses,
        # but the RANGE is the driver's own)
        for r in in_scope(a.get("skipGates")):
            for s in (r.get("stepLo"), r.get("stepHi"),
                     r.get("target")):
                if isinstance(s, int) and s >= 0:
                    steps.add((r.get("fnGroup", 0), s))
        at = anims.get(name) or {}
        arows = [r for r in (at.get("rows") or [])
                 if r.get("status", -1) is not None and r["status"] >= 0]
        # W236: THE ANIM-SIDE SCOPING (the same laws as the msgs): the
        # charaStates rows by fn-group walk + the chain-branch + the
        # guarded-skip steps.  OPEN is the W99 special — the compiled
        # full driver + sub-machine own the walk and the generator
        # itself skips OPEN (gen_cutscene_drivers.py `if name == "OPEN":
        # continue`); its sem rows live outside the sub-machine's step
        # space (the walk visits [4,6..13], the rows sit at 3/5).
        states_all = in_scope(a.get("charaStates"))
        if name == "OPEN":
            states_exp = []
        else:
            states_exp = [r for r in states_all
                          if group_walked(r.get("fnGroup", 0)) and
                          branch_in_scope(r) and
                          (r.get("fnGroup", 0), r.get("step"))
                          not in skip_steps]
        oos_states = ({r.get("state") for r in states_all
                       if r not in states_exp} -
                      {r.get("state") for r in states_exp})
        # the PLAYER schedule rows: a row whose state belongs ONLY to
        # out-of-scope charaState rows inherits that scope (AQRM's 142 =
        # the knob machine's, PARK's 168/167/162 = the other groups');
        # the Good-path PLAYER rows with no charaState twin are the
        # verified carve-out (LAST12's state 70, func_800E3F30's own
        # EventFlag_449 branch — the same hand-verified-set precedent
        # as LIVE_CARRY_REDISPLAY below).
        ANIM_FLAG_SCOPE = {("LAST12", 70)}
        anim_exp = [r for r in arows
                    if r.get("state") not in oos_states and
                    (name, r.get("state")) not in ANIM_FLAG_SCOPE]
        # the NPC side: the anim table's npcSetStates are the SAME
        # engine writes the charaStates carry (the two views) — resolve
        # each row's target through its charaState twin, scope by the
        # same laws + the container split (AMUSE2B: the second half's
        # rows start at case 45 — the W197/W214 split, map6_s04_2.c:3018;
        # cases 2/5/12/27 are the AMUSE2 half's, fired by AMUSE2's own
        # walk), then dedupe to DISTINCT (target, state) pairs — the
        # walk side counts distinct pairs, so the table's legitimate
        # re-fires of one pair must collapse on the expected side too.
        SPLIT_NPC_CASE = {"AMUSE2B": 45}
        tgt_by_step_state = {(r.get("step"), r.get("state")):
                             r.get("target") for r in states_all}
        npc_exp_pairs = set()
        for r in (at.get("npcSetStates") or []):
            try:
                case = int(r.get("case"))
            except (TypeError, ValueError):
                continue
            if case < SPLIT_NPC_CASE.get(name, 0):
                continue
            if any((fg, case) in skip_steps for fg in range(len(fgs))):
                continue
            tgt = tgt_by_step_state.get((case, r.get("state")))
            if tgt is None:
                m2 = re.search(r"NPC_CHARA\((\d+)\)", r.get("chara") or "")
                tgt = "NPC%s" % m2.group(1) if m2 else None
            if tgt:
                npc_exp_pairs.add((tgt, r.get("state")))
        truth[name] = {
            "primaryOverlay": primary,
            "overlays": a.get("overlays") or [],
            "msgsAll": len(msgs_all),
            "msgs": len(msgs_exp),
            "msgsOutOfScope": len(msgs_all) - len(msgs),
            "msgRows": [(m.get("msgIdx"), m.get("step"),
                         len(m.get("pages") or [])) for m in msgs_exp],
            "pages": sum(len(m.get("pages") or []) for m in msgs),
            "expXa": exp_xa,
            "sfxCalls": [(s.get("sfxId"), s.get("form"))
                         for s in sfx],
            "sfxCallsAll": len(a.get("sfxCalls") or []),
            "charaStates": len(states_exp),
            "charaStatesAll": len(a.get("charaStates") or []),
            "animRows": len(anim_exp),
            "npcSetStates": len(npc_exp_pairs),
            "camRows": (len(in_scope(a.get("camSets"))) +
                        len(in_scope(a.get("camShifts"))) +
                        len(in_scope(a.get("boneCams")))),
            "endMarkers": len(in_scope(a.get("stepReset"))),
            "fnGroups": len(fgs),
            "walkedGroups": sorted(walked_groups),
            "skipGates": [(r.get("stepLo"), r.get("stepHi"),
                           r.get("target"))
                          for r in in_scope(a.get("skipGates"))],
            "flagTail": flag_tail,
            "truthSteps": sorted(steps),
        }
    # the authored-room context (room_cutscene_table.json)
    for ov, rows in (rooms.get("overlays") or {}).items():
        if isinstance(rows, dict):
            rows = list(rows.values())
        for r in rows or []:
            n = (r.get("dms") or "").replace(".DMS", "")
            if n in truth and "room" not in truth[n]:
                truth[n]["room"] = ov
    return truth


# ------------------------------------------------------------- walking ----
def run_one(binpath, cwd, name, dms_s, shot_t, timeout):
    """One fog_poc invocation.  Returns (rc, stdout, stderr, timed_out)."""
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    env["FOGPOC_VERBOSE"] = "1"
    env.pop("FOGPOC_CUTSKIP", None)
    cmd = [binpath, "--cutscene", name, "--input", "input",
           "--duration", ("%.2f" % dms_s) if dms_s else "0",
           "--shot", "t=%d,file=/dev/null" % shot_t]
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout,
                           capture_output=True, text=True,
                           errors="replace")
        return p.returncode, p.stdout or "", p.stderr or "", False
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"")
        err = (e.stderr or b"")
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return None, out, err, True


def parse_probe(out, name):
    d = {}
    for m in STAGE_RE.finditer(out):
        dms_path = m.group(1)
        stem = re.sub(r"\.(DMS|dms)$", "",
                      os.path.basename(dms_path).split("/")[-1])
        if stem.upper() != name.upper():
            continue                      # a chain swap's staging line
        d["dmsFile"] = dms_path
        d["segments"] = int(m.group(2))
        d["frames"] = int(m.group(3))
        d["dmsS"] = float(m.group(4))
        d["camKf"] = int(m.group(5))
        d["camHolds"] = int(m.group(6))
        d["actorCount"] = int(m.group(7))
        d["actors"] = ACTOR_RE.findall(m.group(8))
    m = ARMWALL_RE.search(out)
    d["armWallS"] = float(m.group(1)) if m else None
    m = STAGED_N_RE.search(out)
    d["stagedCount"] = int(m.group(1)) if m else None
    d["noAudioProgram"] = bool(NOAUDIOPROG_RE.search(out))
    return d


def parse_walk(out, err):
    """The walk's events — every count from the walk's OWN trace rows."""
    # W233: PER-PASS COUNTING — the `--shot t=<budget>` fast-forward
    # REPLAYS the cutscene after its END within the budget (probed:
    # census_w226 logs/AMUSE1.log has TWO complete passes, END at
    # :5729 and :8300), so the fire/msg/message counts inflate ~2x for
    # early-enders. Slice the stdout at the FIRST walk END: every
    # count below is the FIRST PASS, the engine's own single play
    # (AMUSE1 46->23, LAST5 43->~21, GARAGE1 22->11).
    m_end = END_RE.search(out)
    if m_end:
        out = out[:m_end.end()]
    steps = []                        # (step, fn) per tick, in order
    live_msg = {}          # W236: step -> the msgIdx LIVE there (the
    for m in STEPTRACE_RE.finditer(err):   # steptrace's own msgIdx col)
        st = int(m.group(1))
        steps.append((st, int(m.group(2))))
        mi = int(m.group(4))
        if st >= 0 and mi >= 0:
            live_msg.setdefault(st, set()).add(mi)
    ended = None
    end_step = None
    for m in END_RE.finditer(out):
        ended = True
        end_step = int(m.group(1))
    # dedup (msgIdx, step): a re-armed walk (the arm chain runs twice on
    # this surface — the boot arm + the shot re-arm) prints each msg row
    # once per arm; the COVERAGE is the distinct pairs
    msgs = sorted({(int(a), int(b))
                   for a, b in MSGSTART_RE.findall(out)})
    xa_fired = [int(a) for a in XA_FIRE_RE.findall(out)]
    xa_data = [int(a) for a in XA_DATA_RE.findall(out)]
    readpast = [(int(a), int(b)) for a, b in XA_READPAST_RE.findall(out)]
    setstates = []
    for m in SETSTATE_RE.finditer(out):
        setstates.append((int(m.group(1)), m.group(2), int(m.group(3))))
    setstates += [(int(a), "PLAYER", int(b))
                  for a, b in SETSTATE_ARMED_RE.findall(out)]
    setstates += [(int(a), "PLAYER", int(b))
                  for a, b in SETSTATE_GATE_RE.findall(out)]
    npcsetstates = [(int(a), int(b)) for a, b in
                    NPCSETSTATE_RE.findall(out)]
    plstatus = [(int(a), int(b)) for a, b in PLSTATUS_RE.findall(out)]
    incdec = STATUS_INCDEC_RE.findall(out)
    sfx_fires = ([int(a) for a in SFX_FIRE_RE.findall(out)] +
                 [int(a) for a in SFX_DIRECT_RE.findall(out)] +
                 [int(a) for a in SFX_PITCH_RE.findall(out)])
    sfx_rejects = [int(a) for a in SFX_REJECT_RE.findall(out)]
    sfx_stops = [int(a) for a in SFX_STOP_RE.findall(out)]
    sd_calls = [int(a) for a in SDCALL_RE.findall(out)]
    # the stall meter: the longest run of consecutive ticks on one step
    # (W227: the run's fn group too — the stall seconds convert on the
    # owning fn leg's own vb grid, walk_tick_hz below)
    best = (0, None, None)
    run = 0
    cur = object()
    for st, fn in steps:
        if st == cur:
            run += 1
        else:
            cur, run = st, 1
        if run > best[0]:
            best = (run, st, fn)
    distinct_steps = sorted({(fn, st) for st, fn in steps if st >= 0})
    msgidx_seen = sorted({int(m.group(4)) for m in
                          STEPTRACE_RE.finditer(err)
                          if int(m.group(4)) >= 0})
    return {
        "nTicks": len(steps),
        "ended": bool(ended),
        "endStep": end_step,
        "visitedSteps": distinct_steps,
        "maxStep": max((st for st, _ in steps), default=None),
        "maxFn": max((fn for _, fn in steps), default=None),
        "maxStallTicks": best[0],
        "maxStallStep": best[1],
        "maxStallFn": best[2],
        "msgs": msgs,
        "msgIdxSeen": msgidx_seen,
        "liveMsgAt": live_msg,
        "xaFired": xa_fired,
        "xaDataOnly": xa_data,
        "readPast": readpast,
        "setStates": setstates,
        "npcSetStates": npcsetstates,
        "plStatus": plstatus,
        "statusIncDec": [list(x) for x in incdec],
        "sfxFires": sfx_fires,
        "sfxRejects": sfx_rejects,
        "sfxStops": sfx_stops,
        "sdCalls": sd_calls,
    }


def census_one(name, vin, truth, budget, budget2, timeout, keep_logs):
    """probe + walk (+ the escalation walk for a non-ender).  Pure: no
    prints, everything lands in the returned dict."""
    logs = {}
    rc, out, err, to = run_one("./fog_poc", vin, name, 0, 0, timeout)
    logs["probe"] = (rc, out, err, to)
    if to:
        return {"name": name, "fatal": "probe TIMEOUT"}
    if rc not in (0, None):
        return {"name": name, "fatal": "probe rc=%s" % rc}
    probe = parse_probe(out, name)
    dms_s = probe.get("dmsS") or 0.0
    t0 = time.time()
    rc, out, err, to = run_one("./fog_poc", vin, name, dms_s, budget,
                              timeout)
    wallS = round(time.time() - t0, 2)
    walk = parse_walk(out, err) if not to else None
    logs["walk"] = (rc, out, err, to)
    res = {"name": name, "probe": probe, "walk": walk, "wallS": wallS,
           "budget": budget, "timedOut": to, "rc": rc}
    if to:
        res["fatal"] = "walk TIMEOUT (budget %ds)" % budget
    # the escalation: a non-ender at the normal budget gets ONE bigger
    # shot (CLI_T_MAX_S = 3600 caps --shot t)
    if not to and walk and not walk["ended"] and budget2 > budget:
        t0 = time.time()
        rc2, out2, err2, to2 = run_one("./fog_poc", vin, name, dms_s,
                                      budget2, timeout)
        if not to2:
            walk2 = parse_walk(out2, err2)
            res["walk2"] = {k: walk2[k] for k in
                            ("nTicks", "ended", "endStep", "maxStallTicks",
                             "maxStallStep")}
            res["wallS"] = round(res["wallS"] + time.time() - t0, 2)
            if walk2["ended"]:
                # the escalated walk is the authoritative one
                res["walk"] = walk2
                res["budget"] = budget2
                res["escalated"] = True
                logs["walk2"] = (rc2, out2, err2, False)
            else:
                logs["walk2"] = (rc2, out2, err2, False)
        else:
            res["fatal"] = ("escalation walk TIMEOUT (budget %ds)"
                            % budget2)
    if keep_logs:
        logs["walk"] = logs.get("walk") or (rc, out, err, to)
    res["_logs"] = logs
    return res


# ------------------------------------------------------------- diffing ----
def walk_tick_hz(name, w):
    """W227: each walk's OWN vb grid — the stall-seconds conversion.

    The old metric divided ticks by a hardcoded 30 Hz, but the tick grid
    is per walk: one tick consumes `meanVB` vblanks on the 60 Hz vb
    clock is carried by the W181 cadence table (driver_cadence.json's
    'NAME.fnGroup' rows): a leg WITH a row ticks at the triage-validated
    30 Hz law; a fn leg with NO cadence row runs the 1-vb/60 Hz grid —
    the W226 stall
    correction's class: UFO5's fn1 wait measured 392 ticks = ONE 6.5 s
    pass of the authored Q12(6.5) (map6_s02_2.c:714-718), which the old
    ticks/30 read as a phantom 13.1 s "doubled wait" (refuted:
    work/notes/STALL_triage.md + download/W226_stall_triage.md). A
    driver with no cadence rows at all keeps the old nominal 30 Hz."""
    try:
        with open(CADENCE_PATH) as f:
            cad = json.load(f)
    except (OSError, ValueError):
        return 30.0
    row = cad.get("%s.%s" % (name, w.get("maxStallFn")))
    if row is not None:
        # the leg HAS a measured cadence row: the triage-validated 30 Hz
        # law (every msg-hold row of the W226 stall table reconciled
        # against its authored ~J page-timer sum at ticks/30, ±3 s) —
        # the meanVB field is NOT a straight tick-rate converter and
        # MUST NOT be divided into 60 (it would shift the verified rows)
        return 30.0
    if any(k.split(".")[0] == name for k in cad):
        return 60.0            # this fn leg has no row: the 1-vb grid
    return 30.0                # no cadence data at all: the old nominal


def diff_row(name, truth, res):
    """The census's per-cutscene row: the walk's actuals beside the
    tables' expecteds.  THE DIFF IS THE OUTPUT."""
    t = truth.get(name) or {}
    w = res.get("walk") or {}
    p = res.get("probe") or {}
    fired_xa = w.get("xaFired", []) + w.get("xaDataOnly", [])
    exp_xa = t.get("expXa", [])
    miss_xa = [i for i in exp_xa
               if fired_xa.count(i) < exp_xa.count(i)]
    extra_xa = [i for i in fired_xa if i not in exp_xa]
    msgs = w.get("msgs", [])
    exp_msgs = t.get("msgRows", [])
    fired_pairs = [(a, b) for a, b in msgs]
    # W236: THE LIVE-CARRY RE-DISPLAY CLASSIFICATION (map_msg.c:74-77 —
    # the same msgIdx re-called while its display is STILL LIVE
    # continues the instance: no re-INIT, no "msg N starts at step S"
    # print; the W233 AQSH1-18 computed verification is the precedent,
    # the W207 hand-checks named the 20-row family).  Evidence: the step
    # VISITED and the walk's own steptrace shows that msgIdx LIVE there
    # after an earlier start — the engine's own law, not a walk gap.
    live = w.get("liveMsgAt") or {}
    started = {a for a, _b in msgs}
    carry_rows = [r for r in exp_msgs
                  if (r[0], r[1]) not in fired_pairs
                  and r[0] in started
                  and r[0] in live.get(r[1], ())]
    miss_msgs = [r for r in exp_msgs
                 if (r[0], r[1]) not in fired_pairs
                 and r not in carry_rows]
    # the anim-status coverage: the PLAYER schedule table rows vs the
    # walk's distinct (step, status) writes.  The arm chain's own boot
    # write (status 52 at step <= 0, printed once per arm) is the boot
    # row, not a driver row — excluded (probed: AMUSE1 step-0/step--1
    # writes of 52; the driver's own rows are all step >= 1)
    plst = sorted({(s, v) for s, v in w.get("plStatus", [])
                   if not (s <= 0 and v == 52)})
    setst = w.get("setStates", [])
    sfx_called = (w.get("sfxFires", []) + w.get("sfxRejects", []) +
                  w.get("sfxStops", []) + w.get("sdCalls", []) +
                  fired_xa)
    visited = set(w.get("visitedSteps", []))
    tsteps = set(map(tuple, t.get("truthSteps", [])))
    maxvis = max((s for _f, s in visited), default=None)
    # W236: THE TAIL CLASSES — a step past the walk's END is NOT a gap
    # when the ENGINE's own default walk cannot reach it: the Pad-skip
    # gate's target range (the gate's [stepLo, stepHi) window was armed
    # during the walk — maxvis >= stepLo — and the headless walk never
    # presses; the truthSteps note above already admits the range is
    # press-only), a savegame-flag seam (the positive-flag stepSet
    # target, UFO5 case 10), or a non-walked fn group (the W233 law).
    skip_tgts = [tg for (lo, _hi, tg) in (t.get("skipGates") or [])
                 if maxvis is not None and maxvis >= lo and
                 isinstance(tg, int) and tg > maxvis]
    flag_t = t.get("flagTail") or {}
    walked = set(t.get("walkedGroups") or [])
    tail_skip_l, tail_flag_l, tail_missing = [], [], []
    for _f, s in tsteps:
        if maxvis is None or s <= maxvis:
            continue
        if any(tg <= s for tg in skip_tgts):
            tail_skip_l.append(s)
        elif _f not in walked:
            tail_flag_l.append(s)
        elif _f in flag_t and s >= flag_t[_f]:
            tail_flag_l.append(s)
        else:
            tail_missing.append(s)
    tail_skip = sorted(set(tail_skip_l))
    tail_flag = sorted(set(tail_flag_l))
    tail_missing = sorted(set(tail_missing))
    unfired_steps = sorted({s for _f, s in tsteps - visited})
    row = {
        "name": name,
        "room": t.get("room", "?"),
        "overlay": t.get("primaryOverlay", "?"),
        # the DMS's own stats (the probe's staging line)
        "segments": p.get("segments"),
        "frames": p.get("frames"),
        "dmsS": p.get("dmsS"),
        "camKf": p.get("camKf"),
        "camHolds": p.get("camHolds"),
        "actors": p.get("actors") or [],
        "armWallS": p.get("armWallS"),
        "stagedCount": p.get("stagedCount"),
        "noAudioProgram": p.get("noAudioProgram"),
        # the walk's END state
        "ended": w.get("ended"),
        "endStep": w.get("endStep"),
        "nTicks": w.get("nTicks"),
        "ticksPerFrame": (round(w["nTicks"] / p["frames"], 2)
                          if w.get("nTicks") and p.get("frames")
                          else None),
        "maxFn": w.get("maxFn"),
        "maxStallTicks": w.get("maxStallTicks"),
        "maxStallStep": w.get("maxStallStep"),
        "maxStallS": (round(w["maxStallTicks"] / walk_tick_hz(name, w), 1)
                      if w.get("maxStallTicks") is not None else None),
        "wallS": res.get("wallS"),
        "budget": res.get("budget"),
        "escalated": res.get("escalated", False),
        "timedOut": res.get("timedOut", False),
        "fatal": res.get("fatal"),
        # dialogue: msgs + voicelines
        "msgsTable": t.get("msgs"),
        "msgsTableAll": t.get("msgsAll"),
        "msgsFired": len(msgs),
        "msgsMissing": len(miss_msgs),
        "msgsMissingRows": miss_msgs,
        "msgsCarryRows": carry_rows,
        "xaExpected": len(exp_xa),
        "xaFired": len(fired_xa),
        "xaAudible": len(w.get("xaFired", [])),
        "xaDataOnly": len(w.get("xaDataOnly", [])),
        "xaMissing": miss_xa,
        "xaExtra": [i for i in set(extra_xa)],
        "readPast": w.get("readPast", []),
        # the animation-status writes
        "setStatesTable": t.get("charaStates"),
        "setStatesFired": len(set((s, tg, v) for s, tg, v in setst)),
        "animRowsTable": t.get("animRows"),
        "plStatusFired": len(plst),
        "npcSetStatesTable": t.get("npcSetStates"),
        # the npcSetStates table rows are the NPC side of the SAME
        # driver SetState rows the charaStates table carries (the
        # cutscene_anim_status.json view of them) — the walk fires
        # them through the Chara_AnimStateSet prints (target NPCn) and
        # the generated npcSetState rows; count BOTH forms' distinct
        # (target, state) pairs so the two views are not double-booked
        "npcSetStatesFired": len(
            {(tg, v) for _s, tg, v in setst if tg.startswith("NPC")} |
            {("NPC%d" % n, st)
             for n, st in w.get("npcSetStates", [])}),
        "statusIncDecFired": len(w.get("statusIncDec", [])),
        # the sound surface
        "sfxCallsTable": len(t.get("sfxCalls", [])),
        "sfxCalled": len(sfx_called),
        "sfxFired": len(w.get("sfxFires", [])),
        "sfxRejected": len(w.get("sfxRejects", [])),
        "sfxStops": len(w.get("sfxStops", [])),
        "sdCalls": len(w.get("sdCalls", [])),
        # the camera surface (DMS-side)
        "camRowsTable": t.get("camRows"),
        # the steps
        "stepsOwned": len(tsteps),
        "stepsVisited": len(visited & tsteps),
        "stepsUnfired": unfired_steps,
        "tailSkip": tail_skip,
        "tailFlag": tail_flag,
        "tailMissing": tail_missing,
        "fnGroups": t.get("fnGroups"),
        "endMarkers": t.get("endMarkers"),
    }
    return row


# --------------------------------------------------------- verdicts ------
def verdict(r):
    """The ranked verdict classes (the census's headline per row)."""
    v = []
    if r.get("fatal"):
        v.append("FATAL")
        return v
    if r.get("timedOut"):
        v.append("HANG/TIMEOUT")
    if not r.get("ended"):
        v.append("NEVER_ENDS")
    if r.get("xaExpected", 0) and r["xaMissing"]:
        v.append("MISSING_DIALOGUE")
    if r["msgsFired"] < (r.get("msgsTable") or 0):
        v.append("MISSING_MSGS")
    if ((r.get("setStatesTable") or 0) > r.get("setStatesFired", 0) or
            (r.get("animRowsTable") or 0) > r.get("plStatusFired", 0) or
            (r.get("npcSetStatesTable") or 0) > r.get(
                "npcSetStatesFired", 0)):
        v.append("MISSING_ANIM")
    if (r.get("sfxCallsTable") or 0) and not r.get("sfxCalled"):
        v.append("ZERO_SFX")
    if r.get("tailMissing"):
        v.append("MISSING_TAIL")
    if (r.get("maxStallS") or 0) >= 10.0:
        v.append("STALL>10s")
    if (r.get("readPast")):
        v.append("READ_PAST")
    return v or ["CLEAN"]


# ------------------------------------------------------------- report ----
CSV_COLS = [
    "name", "room", "overlay", "segments", "frames", "dmsS", "camKf",
    "camHolds", "actors", "armWallS", "stagedCount", "ended", "endStep",
    "nTicks", "ticksPerFrame", "maxFn", "maxStallTicks", "maxStallStep",
    "maxStallS", "wallS", "budget", "escalated", "timedOut", "fatal",
    "msgsTable", "msgsFired", "msgsMissing", "xaExpected", "xaFired",
    "xaAudible", "xaDataOnly", "setStatesTable", "setStatesFired",
    "animRowsTable", "plStatusFired", "npcSetStatesTable",
    "npcSetStatesFired", "statusIncDecFired", "sfxCallsTable",
    "sfxCalled", "sfxFired", "sfxRejected", "sfxStops", "sdCalls",
    "camRowsTable", "stepsOwned", "stepsVisited", "fnGroups",
    "endMarkers", "verdict",
]


def write_csv(rows, path):
    with open(path, "w", newline="") as f:
        wtr = csv.writer(f)
        wtr.writerow(CSV_COLS)
        for r in rows:
            out = []
            for c in CSV_COLS:
                v = (r.get(c) if c != "verdict" else
                     "|".join(verdict(r)))
                if isinstance(v, (list, tuple)):
                    v = ";".join(str(x) for x in v)
                out.append(v)
            wtr.writerow(out)


def write_md(rows, meta, path, full=True):
    """census_report.md — the full-corpus table + the ranked findings."""
    L = []
    L.append("# The first full-corpus cutscene census (W207)")
    L.append("")
    L.append("* walked: **%d/44** cutscenes through the port's own "
              "deterministic walk" % len(rows))
    L.append("* vintage: PoC `%s` (fog_poc md5 `%s`), input/anim "
              "== the rip's 44 ANIM/DMS (md5-verified)" %
              (meta.get("head", "?"), meta.get("binmd5", "?")[:12]))
    L.append("* walk: `--cutscene NAME --input input --duration <DMS s "
              "@30> --shot t=<budget>,file=/dev/null`, budget %d s%s, "
              "per-cutscene timeout %d s, FOGPOC_STEPTRACE=1 "
              "FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1" %
              (meta.get("budget", 0),
               " (escalation %d s for non-enders)" % meta.get("budget2", 0)
               if meta.get("budget2") else "",
               meta.get("timeout", 0)))
    L.append("* the engine-side truth: `tools/driver_semantics.json` + "
              "`tools/cutscene_anim_status.json` (scoped to the primary "
              "overlay; the twin-overlay row counts are in the CSV's "
              "msgsTableAll/charaStatesAll columns)")
    L.append("")
    # the ranked findings
    bad = [r for r in rows if verdict(r) != ["CLEAN"]]
    never = [r for r in rows if "NEVER_ENDS" in verdict(r)]
    miss_d = [r for r in rows if "MISSING_DIALOGUE" in verdict(r)]
    miss_m = [r for r in rows if "MISSING_MSGS" in verdict(r)]
    miss_a = [r for r in rows if "MISSING_ANIM" in verdict(r)]
    zero_s = [r for r in rows if "ZERO_SFX" in verdict(r)]
    stall = sorted([r for r in rows if "STALL>10s" in verdict(r)],
                   key=lambda r: -(r.get("maxStallS") or 0))
    tail = [r for r in rows if "MISSING_TAIL" in verdict(r)]
    hang = [r for r in rows if "HANG/TIMEOUT" in verdict(r)]
    L.append("## The findings, ranked")
    L.append("")
    L.append("* **%d of %d walked cutscenes carry at least one gap** "
             "(%d clean)" % (len(bad), len(rows), len(rows) - len(bad)))
    L.append("* **never reach the walk END**: %s" %
              (", ".join(r["name"] for r in never) or "none"))
    L.append("* **missing dialogue (XA lines the tables own that never "
              "fired)**: %s" %
              (", ".join("%s (%d)" % (r["name"], len(r["xaMissing"]))
                         for r in miss_d) or "none"))
    L.append("* **missing message rows**: %s" %
              (", ".join("%s (%d)" % (r["name"], r["msgsMissing"])
                         for r in miss_m) or "none"))
    L.append("* **missing anim-status writes** (SetState schedule / "
              "PLAYER status rows / npcSetStates): %s" %
              (", ".join(r["name"] for r in miss_a) or "none"))
    L.append("* **zero sfx dispatched of a non-zero table**: %s" %
              (", ".join(r["name"] for r in zero_s) or "none"))
    L.append("* **steps the table owns that the walk never visited** "
              "(the missing-tail class): %s" %
              (", ".join(r["name"] for r in tail) or "none"))
    L.append("* **stalls >= 10 s at one step** (the owner's \"freeze "
              "for long periods of time\" class): %s" %
              (", ".join("%s (step %s, %.1f s)"
                         % (r["name"], r["maxStallStep"],
                            r["maxStallS"]) for r in stall) or "none"))
    L.append("* **harness timeouts (a real hang)**: %s" %
              (", ".join(r["name"] for r in hang) or "none"))
    L.append("")
    L.append("## The per-cutscene table")
    L.append("")
    hdr = ("| cutscene | room | DMS seg/frames/s | walk END | ticks "
           "(x frames) | msgs tbl/fired | XA exp/fired/aud | SetState "
           "tbl/fired | PLAYER st rows/fired | sfx tbl/called/fired | "
           "steps own/visit | max stall s | verdict |")
    L.append(hdr)
    L.append("|" + "---|" * 13)
    for r in rows:
        v = verdict(r)
        L.append(
            "| %s | %s | %s/%s/%s | %s%s | %s (%sx) | %s/%s | %s/%s/%s | "
            "%s/%s | %s/%s | %s/%s/%s | %s/%s | %s @%s | %s |" % (
                r["name"], r["room"],
                r.get("segments"), r.get("frames"), r.get("dmsS"),
                "yes" if r.get("ended") else "**NO**",
                ("@%s" % r["endStep"]) if r.get("ended") else "",
                r.get("nTicks"), r.get("ticksPerFrame"),
                r.get("msgsTable"), r["msgsFired"],
                r["xaExpected"], r["xaFired"], r["xaAudible"],
                r.get("setStatesTable"), r["setStatesFired"],
                r.get("animRowsTable"), r["plStatusFired"],
                r.get("sfxCallsTable"), r["sfxCalled"], r["sfxFired"],
                r["stepsOwned"], r["stepsVisited"],
                r.get("maxStallS"), r.get("maxStallStep"),
                "|".join(v)))
    L.append("")
    L.append("Columns: msgs tbl = the primary-overlay `msgs` rows; XA "
             "exp = the distinct XA-family audioCmds + XA sfxCalls ids "
             "(the voiceline-coverage law), fired = the walk's own "
             "`[audio] dialogue XA` rows (audible + data-only; the "
             "standalone walk stages no XA payload, so lines fire "
             "data-only by design — the count is the coverage); "
             "PLAYER st rows = the cutscene_anim_status rows with a "
             "resolved status; sfx called = every `[sfx]`/`[audio]` "
             "dispatch row incl. REJECTs (BASE.VAB is not staged in the "
             "standalone walk — REJECTs are the staging surface, "
             "`fired` = the ones that keyed on).")
    open(path, "w").write("\n".join(L) + "\n")


# ---------------------------------------------------------------- main --
def main():
    ap = argparse.ArgumentParser(
        description="the all-cutscene census: walk every DMS cutscene "
                    "through the port itself and diff the coverage "
                    "against the decomp-derived tables")
    ap.add_argument("--only", default="",
                    help="comma-separated cutscene names (default: all 44)")
    ap.add_argument("--out", default="",
                    help="the work dir (default $WORK)")
    ap.add_argument("--budget", type=int, default=1800,
                    help="the --shot t= seconds budget (default 1800)")
    ap.add_argument("--budget2", type=int, default=3500,
                    help="the escalation budget for non-enders "
                         "(default 3500; 0 = off)")
    ap.add_argument("--timeout", type=int, default=180,
                    help="the per-cutscene wall timeout (default 180 s)")
    ap.add_argument("--jobs", type=int, default=8,
                    help="the parallel pool width (default 8)")
    ap.add_argument("--keep-logs", action="store_true",
                    help="keep the raw probe/walk logs under $WORK/logs "
                         "(default: keep them — they are small)")
    args = ap.parse_args()

    work = args.out or WORK
    os.makedirs(os.path.join(work, "logs"), exist_ok=True)

    def log(msg):
        print(msg, flush=True)

    for k, v in (("POC", POC), ("SEM", SEM)):
        if not v or not os.path.exists(v):
            print("FATAL: %s not resolved (%r)" % (k, v))
            return 1
    if not os.path.isfile(os.path.join(POC, "fog_poc")):
        print("FATAL: %s/fog_poc missing" % POC)
        return 1

    vin = build_vintage(work, log)
    truth = load_truth()
    names = sorted(truth)
    if args.only:
        keep = [s.strip().upper() for s in args.only.split(",")]
        names = [n for n in names if n in keep]
    log("census: %d cutscene(s) from %s" % (len(names), SEM))

    results = {}
    t_start = time.time()
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(census_one, n, vin, truth, args.budget,
                          args.budget2, args.timeout,
                          True): n for n in names}
        done = 0
        for fut in cf.as_completed(futs):
            n = futs[fut]
            try:
                res = fut.result()
            except Exception as e:                   # noqa: BLE001
                res = {"name": n, "fatal": "harness error: %s" % e}
            results[n] = res
            done += 1
            # the per-cutscene logs land on disk
            lp = os.path.join(work, "logs", "%s.log" % n)
            with open(lp, "w") as f:
                for tag, (rc, out, err, to) in (res.pop("_logs")
                                               or {}).items():
                    f.write("=== %s rc=%s timeout=%s ===\n" % (tag, rc, to))
                    f.write(out)
                    f.write("\n=== STDERR ===\n")
                    f.write(err)
            r = diff_row(n, truth, res)
            results[n]["row"] = r
            log("[%2d/%2d] %-9s %s" % (
                done, len(names), n, "|".join(verdict(r)) +
                (" ticks=%s" % r["nTicks"] if r.get("nTicks") else "")))
    log("walked %d cutscene(s) in %.1f s" % (
        len(results), time.time() - t_start))

    rows = [results[n]["row"] for n in names]
    meta = {
        "head": git_head(POC),
        "binmd5": md5(os.path.join(vin, "fog_poc")),
        "budget": args.budget,
        "budget2": args.budget2 if args.budget2 > args.budget else 0,
        "timeout": args.timeout,
        "n": len(rows),
    }
    json.dump({"meta": meta, "rows": rows},
              open(os.path.join(work, "census.json"), "w"), indent=1)
    write_csv(rows, os.path.join(work, "census.csv"))
    write_md(rows, meta, os.path.join(work, "census_report.md"))

    # the console verdict table
    print()
    print("== THE CENSUS: %d walked, %d clean, %d with gaps ==" % (
        len(rows), sum(1 for r in rows if verdict(r) == ["CLEAN"]),
        sum(1 for r in rows if verdict(r) != ["CLEAN"])))
    for r in sorted(rows, key=lambda r: -len(verdict(r))):
        v = verdict(r)
        if v == ["CLEAN"]:
            continue
        print("  %-9s %s" % (r["name"], "|".join(v)))
    if any(r.get("fatal") or r.get("timedOut") for r in rows):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
