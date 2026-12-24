#!/usr/bin/env python3
"""voiceline_coverage.py — W149: THE VOICELINE COVERAGE HARNESS.

THE QUESTION (the owner's standing demand, "ensure the fixes work for ALL
CUTSCENES!!"): does EVERY cutscene of the corpus play its FULL voiceline
set when run through the PoC's own headless cutscene walk?

THE LAW (silent-hill-decomp, the W122 walk's own citations):
  Event_DisplayMapMsgWithAudio (src/bodyprog/events/events_util.c:564-576)
  blocks each driver step on its message; every FINISHED message page fires
  the NEXT audioCmds[] XA voiceline (SD_Call(audioCmds[*audioIdx]),
  *audioIdx += 1 — events_util.c:577-578).  The cutscene's DMS-bearing
  SD_Call sites (Sfx_XaAudio*, the tools/chara_voice_table.json sweep)
  fire their own lines at the driver's own steps.  A cutscene plays its
  full set iff EVERY expected id FIRES in the walk (the sh1_audio.c
  "[audio] dialogue XA fires: sfxId N" line — a line with no staged
  payload prints "no payload staged — data-only" instead and does NOT
  fire).

THE HARNESS (the invocation laws of tools/tests/cutscene_dialogue_test.py
:84-92 and tools/tests/bgm_crossfade_test.py:103-116, followed exactly):
  1. ENUMERATE the corpus from the PoC's own tables —
     tools/room_cutscene_table.json (51 rows / 44 distinct DMS),
     tools/cutscene_audio_table.json (the authored room per cutscene) and
     tools/driver_semantics.json (the expected voicelines: every
     msgs[].audioCmds[] BIN-array id + every sfxCalls[] id of the XA play
     family).  XA family = id >= 4096 with a live gSDXATable row
     ((id & 0xFFF) < 727); the read-past tail ids (UFO2's 9315 — index
     1123, past the table's end) are excluded and reported as anomalies.
  2. BUILD the FRESH corpus locally from the rip (the local staged GLB
     vintages are STALE — never reused): the chara factory
     (tools/ilm2gltf.py --all-chara <RIP>) + the room emission
     (tools/ipd2gltf.py --input <RIP> --audio all --rooms ...) + the
     two post-steps (tools/glb_rowanims_embed.py --hero ... HERO.glb,
     tools/glb_dms_embed.py --glb-dir ...).  XA must be COMPLETE under
     <RIP>/XA (the stitch needs the whole contiguous region; a 2-file
     XA staging fails the stitch — stage_game_rip.sh is the stager).
  3. WALK every cutscene headless through the PoC's own binary:
     fog_poc --glb <authored-room>.glb --cutscene NAME --audio-dump ...
     --audio-seconds <cap-derived budget>, FOGPOC_STEPTRACE=1 +
     FOGPOC_CUTTRACE=1 (the print gate: sh1_dms.c:211-216 gates the
     SetState/lightning-hook prints on CUTTRACE, not STEPTRACE), the corpus
     dir as CWD (FONT16.TIM + camdat.json beside the GLBs — the boot's
     cwd-relative lookup).  The process is stopped at the walk's own END
     marker (the DEFAULT clause print) so the wall time is the walk's,
     not the full dump render's.
  4. COMPARE fired vs expected (sequence-aware: the audioCmds fire in
     BIN order, one per finished page) + the animation coverage (the
     walk's SetState rows vs tools/cutscene_anim_status.json).
  5. The two NAMED E2E probes: NURSE1 (map7_s01, ERFBFC — the Lisa
     monologue) and LAST5 (ER03FD — the 3-segment chain
     LAST12->LAST5 fn0->fn1, ending with the god-birth slot spawn and
     the lightning storyboard hooks).

USAGE
  python3 voiceline_coverage.py [--skip-build] [--skip-walk]
                                [--only NAME[,NAME...]] [--e2e-only]
                                [--out DIR]
Env: POC (the PoC checkout), RIP (the game rip), SEM
     (tools/driver_semantics.json — default $POC/tools/...),
     SH1_DECOMP (the decomp checkout, the XA stitch's filetable),
     BIN (fog_poc — default $POC/fog_poc),
     WORK (the corpus+log dir — default /home/z/my-project/voicelinecov;
     build artifacts + dumps, never committed).
Exit 0 = every probed cutscene fired its full set; 1 = any gap.

Writes: $WORK/coverage.json + $WORK/coverage.md (the full table), the
per-cutscene walk logs under $WORK/logs/.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- env ----
def _default_poc():
    for c in (os.environ.get("POC"),
              "/home/z/my-project/agentwork/PoC",
              os.path.abspath(os.path.join(HERE, "..", "..", "PoC")),
              "/home/z/my-project/PoC"):
        if c and os.path.isfile(os.path.join(c, "tools",
                                             "driver_semantics.json")):
            return c
    return None


POC = _default_poc()
RIP = os.environ.get("RIP", "/home/z/my-project/sh1_assets")
SEM = os.environ.get("SEM") or (POC and os.path.join(POC, "tools",
                                                     "driver_semantics.json"))
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/agentwork/decomp")
BIN = os.environ.get("BIN") or (POC and os.path.join(POC, "fog_poc"))

FIRED_RE = re.compile(r"dialogue XA fires: sfxId (\d+)")
DATAONLY_RE = re.compile(r"dialogue XA sfxId (\d+): no payload staged")
STEP_RE = re.compile(r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([0-9.]+)")
SETSTATE_RE = re.compile(
    r"step (-?\d+): (\S+)(?: \([^)]*\))? SetState (\d+)")
MSGSTART_RE = re.compile(r"msg (\d+) starts at step (\d+)")
END_RE = re.compile(r"the DEFAULT clause — the cutscene END")
LNHOOK_RE = re.compile(r"the lightning hook \(act (\d+), arg (\d+)")
SPAWN_RE = re.compile(r"slot spawn (\S+):")
XA_NOGLB_RE = re.compile(r"glbs_chara/(\S+)\.glb\) — skipped")

XA_MIN = 4096          # sd_call.c:105-149 — the XA play family floor
GSD_ROWS = 727         # s_XaItemData gSDXATable[727] (sd_dat.c)
MAX_DUMP_S = 599.0     # fog_poc rejects --audio-seconds > 600
                        # (sh1_main.c:3538-3542: "bad --audio-seconds")

# the known direct-XA fire rows (chara_voices_test.py MATRIX, :538-570:
# cutscene, authored room, sfxId, at, the dump length that crosses it) —
# the budget floor for the sites with no voice-table row of their own
KNOWN_SITE_FLOOR = {
    "CAFE": 161.0, "KITCHEN1": 97.0, "NURSE1": 98.0, "NURSE2": 105.0,
    "LAST12": 209.0, "LAST3": 315.0, "LAST4": 30.0, "LAST5": 200.0,
    "ENDAA": 70.0,
}
# the CHAINED walk floor: LAST5 rides LAST12's own ~70 s FIRST (the
# container re-arms LAST5 — chara_voices_test.py:561-565), and
# bgm_crossfade_test.py:124 boots it with 400 s — floor + margin.
CHAIN_FLOOR = {"LAST5": 420.0}


# ------------------------------------------------------------- tables ----
def load_tables():
    sem = json.load(open(SEM))
    tools = os.path.dirname(SEM)
    rooms = json.load(open(os.path.join(tools, "room_cutscene_table.json")))
    audio = json.load(open(os.path.join(tools, "cutscene_audio_table.json")))
    anims = json.load(open(os.path.join(tools, "cutscene_anim_status.json")))
    voice = json.load(open(os.path.join(tools, "chara_voice_table.json")))
    return sem, rooms, audio, anims, voice


def xa_family(id_):
    """id >= 4096 with a live gSDXATable row (the read-past tail
    excluded — e.g. UFO2's 9315, row index 1123 of a 727-row table)."""
    return XA_MIN <= id_ and (id_ & 0xFFF) < GSD_ROWS


def voice_floor(voice, dms):
    """The latest engine DMS-t a line of this cutscene fires (the
    chara_voice_table sites' own at seconds) — the budget floor.
    The table's cutscene keys are @-qualified for the multi-overlay
    DMS boots (NURSE1@MAP7_S01 / NURSE1@MAP7_S02 — the same DMS from
    two overlays), so both the plain and the @-prefixed forms match."""
    ats = []
    for ch in (voice.get("charas") or {}).values():
        for line in ch.get("lines", []):
            for site in line.get("sites", []):
                cs = site.get("cutscene")
                if isinstance(cs, str) and \
                        (cs == dms or cs.startswith(dms + "@")) and \
                        isinstance(site.get("at"), (int, float)):
                    ats.append(site["at"])
    return max(ats) if ats else 0


def corpus(sem, rooms, audio, voice):
    """Every distinct DMS cutscene + its authored room + expected ids.

    expected: the audioCmds BIN array (dedup across the msgs rows, order
    kept) + the XA sfxCalls (their step order).
    """
    out = {}
    for name, rec in audio["cutscenes"].items():
        dms = rec["dms"].replace(".DMS", "")
        rms = rec.get("rooms") or []
        if dms not in out and rms:
            out[dms] = {"room": rms[0], "overlay": rec.get("overlay"),
                        "audioRow": name}
    # the overlays where the DMS boots (the room_cutscene_table rows)
    for ov, v in rooms["overlays"].items():
        rows = v if isinstance(v, list) else (v.get("cutscenes") or [])
        if isinstance(rows, dict):
            rows = list(rows.values())
        for r in rows:
            dms = r["dms"].replace(".DMS", "")
            if dms in out:
                ovv = out[dms].setdefault("overlays", [])
                if ov not in ovv:
                    ovv.append(ov)
    # expected ids + timer caps (the rates rows' cap literal is a
    # g_Cutscene_Timer cap in DMS seconds — the decomp's Q12 arg)
    for dms, info in out.items():
        info["name"] = dms
        drv = sem["drivers"].get(dms) or {}
        cmds = []
        for m in drv.get("msgs", []):
            for c in m.get("audioCmds", []):
                if c not in cmds:
                    cmds.append(c)
        xasfx = []
        for s in drv.get("sfxCalls", []):
            i = s.get("sfxId", 0)
            if i not in xasfx:
                xasfx.append(i)
        info["cmdsAll"] = cmds
        info["expected"] = [c for c in cmds if xa_family(c)] + \
                           [c for c in xasfx if xa_family(c)]
        info["nonxa"] = [c for c in cmds + xasfx if not xa_family(c)]
        steps = ([r.get("step", -2) for r in drv.get("msgs", [])] +
                 [r.get("step", -2) for r in drv.get("sfxCalls", [])] +
                 [r.get("step", -2) for r in drv.get("charaStates", [])] +
                 [r.get("step", -2) for r in drv.get("stepInc", [])])
        info["maxStep"] = max(steps) if steps else 0
        caps = []
        for ov in info.get("overlays", []):
            v = rooms["overlays"].get(ov) or {}
            rows = v if isinstance(v, list) else (v.get("cutscenes") or [])
            if isinstance(rows, dict):
                rows = list(rows.values())
            for r in rows:
                if r["dms"].replace(".DMS", "") != dms:
                    continue
                caps += [rr.get("cap", 0)
                         for rr in (r.get("rates") or [])]
        info["capS"] = max(caps) if caps else 0
        # a floor from the audio rows (the events' at seconds)
        bed = audio["cutscenes"].get(info.get("audioRow", ""), {}) or {}
        ats = [e.get("at") for e in bed.get("events", [])
               if isinstance(e.get("at"), (int, float))]
        ats += [b.get("at") for b in bed.get("bed", [])
                if isinstance(b.get("at"), (int, float))]
        info["floorS"] = max(max(ats) if ats else 0,
                               voice_floor(voice, dms))
        # W149: the MESSAGE-PAGE hold — the engine's message gates hold the
        # steps for the SUM of the page ~J timers (Event_DisplayMapMsgWithAudio
        # blocks the step while the page lives, events_util.c:564-576; the
        # page duration IS its own ~J(n.n) timer, map_msg.c:159-187 +
        # text_draw.c:802-841), INDEPENDENT of the DMS cutscene timer cap:
        # the capS floor never covers the dialogue wall (the E2E proof:
        # HSPTL4 cap 46 s vs ~104 s of page timers — the walk truncated at
        # 85 s with 6 lines "missing"; HIDDEN1 capS 0 vs ~59.5 s of pages
        # + a 1.5 s Event_WaitTimer; LAST12 37/43 at 60 s -> 43/43 at 300 s).
        # The budget must cover BOTH clocks — the DMS timeline AND the
        # message-gated dialogue wall.
        pageS = 0.0
        for m in drv.get("msgs", []):
            for pg in (m.get("pages") or []):
                mm = re.search(r"~J[012]\((\d+(?:\.\d+)?)\)", pg)
                if mm:
                    pageS += float(mm.group(1))
        info["pageS"] = pageS
    return out


def budget_seconds(info):
    """--audio-seconds: the cap-derived DMS timeline (the room table's
    g_Cutscene_Timer cap literals are DMS seconds — the decomp's own Q12
    args, e.g. map7_s01_2.c:314's Q12(97.0f) == the table's cap 97)
    * 1.2 + the message hold margin, floored at 60 s (the msg-gated
    wall law), the audio/voice
    events' own latest second + 20, the known direct-XA fire rows
    (chara_voices_test.py MATRIX) + 20, and the chained-walk floor
    (LAST5: bgm_crossfade_test.py:124's 400 s) — clamped under the
    binary's 600-s limit."""
    b = max(info.get("capS", 0) * 1.2 + 30.0, 60.0)
    # W149: the message-gated dialogue wall — the pages' own ~J timers
    # (the engine's two independent clocks: the DMS timer cap never
    # bounds the message holds — see the enumeration cite above)
    b = max(b, info.get("pageS", 0.0) + 30.0)
    b = max(b, info.get("floorS", 0) + 20.0)
    b = max(b, KNOWN_SITE_FLOOR.get(info.get("name", ""), 0) + 20.0)
    b = max(b, CHAIN_FLOOR.get(info.get("name", ""), 0))
    return int(min(b, MAX_DUMP_S))


# -------------------------------------------------------------- build ----
def _n_glbs(d):
    try:
        return len([f for f in os.listdir(d) if f.endswith(".glb")])
    except OSError:
        return 0


def build(rooms_needed, logf):
    """The FRESH factory run (the local staged vintages are stale — the
    harness NEVER reuses a vintage it did not build itself)."""
    os.makedirs(WORK, exist_ok=True)
    glbs_chara = os.path.join(WORK, "glbs_chara")
    os.makedirs(glbs_chara, exist_ok=True)  # the emitters never mkdir
                                             # their own outdir
    env = dict(os.environ)
    env["SH1_DECOMP"] = DECOMP
    if _n_glbs(glbs_chara) < 38:
        logf.write("building the chara corpus (ilm2gltf --all-chara) ...\n"); logf.flush()
        subprocess.check_call(
            [sys.executable, os.path.join(POC, "tools/ilm2gltf.py"),
             "--all-chara", RIP, "--outdir", glbs_chara],
            env=env, stdout=logf, stderr=subprocess.STDOUT, cwd=POC)
    # the room GLBs live at the WORK ROOT itself — the walk's own
    # cwd/--input root (the dialogue-test corpus layout: <room>.glb +
    # glbs_chara/ + FONT16.TIM + camdat.json side by side)
    missing = [r for r in rooms_needed
               if not os.path.isfile(os.path.join(WORK, r + ".glb"))]
    if missing:
        logf.write("building %d room GLB(s) (ipd2gltf --audio all) ...\n" % len(missing)); logf.flush()
        subprocess.check_call(
            [sys.executable, os.path.join(POC, "tools/ipd2gltf.py"),
             "--input", RIP, "--output", WORK, "--audio", "all",
             "--rooms", ",".join(sorted(missing))],
            env=env, stdout=logf, stderr=subprocess.STDOUT, cwd=POC)
    hero = os.path.join(glbs_chara, "HERO.glb")
    logf.write("rowanims embed ...\n"); logf.flush()
    subprocess.check_call(
        [sys.executable, os.path.join(POC, "tools/glb_rowanims_embed.py"),
         WORK, "--hero", hero, "--write"],
        env=env, stdout=logf, stderr=subprocess.STDOUT, cwd=POC)
    logf.write("dms embed ...\n"); logf.flush()
    subprocess.check_call(
        [sys.executable, os.path.join(POC, "tools/glb_dms_embed.py"),
         "--glb-dir", WORK],
        env=env, stdout=logf, stderr=subprocess.STDOUT, cwd=POC)
    # the boot's cwd-relative lookups (the dialogue-test law, :119-124)
    import shutil
    for aux in ("FONT16.TIM", "camdat.json"):
        src = os.path.join(POC, "input", aux)
        dst = os.path.join(WORK, aux)
        if os.path.isfile(src) and not os.path.isfile(dst):
            shutil.copy(src, dst)


# --------------------------------------------------------------- walk ----
GLB_ROOT = None   # a foreign corpus dir (--glb-dir): the walks run IN
                  # it (cwd + --input + the glbs_chara/FONT16/camdat
                  # cwd-relative lookups) — the stale-vintage mode


def walk(name, room, seconds, logpath):
    """One headless cutscene walk.  Returns the parse dict; the process
    is stopped at the walk's own END (the DEFAULT-clause print + a 3 s
    grace for trailing prints) so the wall time is the walk's own.
    With --glb-dir the walk boots the FOREIGN corpus dir (a staged
    vintage) exactly like the built one: cwd = the dir, --input = the
    dir, the room GLB straight from it."""
    root = GLB_ROOT or WORK
    glb = os.path.join(root, room + ".glb")
    wav = os.path.join(WORK, "logs", "dlg_%s.wav" % name)
    cmd = [BIN, "--glb", glb, "--input", root, "--cutscene", name,
           "--audio-dump", wav, "--audio-seconds", str(seconds)]
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    # the cutscene print gate: the SetState / lightning-hook / step
    # prints the e2e checks read are gated by sh1_dms_step_trace()
    # (src/sh1_dms.c:211-216: verbose || FOGPOC_CUTTRACE) — STEPTRACE
    # alone yields only the stderr steptrace ticks.
    env["FOGPOC_CUTTRACE"] = "1"
    env["SH1_DECOMP"] = DECOMP
    p = subprocess.Popen(cmd, cwd=root, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, errors="replace")
    res = {"rc": None, "out": [], "err": []}

    def drain(pipe, key):
        for line in pipe:
            res[key].append(line.rstrip("\n"))
    t_out = threading.Thread(target=drain, args=(p.stdout, "out"))
    t_err = threading.Thread(target=drain, args=(p.stderr, "err"))
    t_out.daemon = t_err.daemon = True
    t_out.start(); t_err.start()
    ended = None
    deadline = time.time() + seconds + 900.0
    try:
        while time.time() < deadline:
            if ended is None and any(END_RE.search(l) for l in res["out"]):
                ended = time.time()
            if ended is not None and time.time() - ended > 3.0:
                break
            if p.poll() is not None:
                break
            time.sleep(0.25)
        if p.poll() is None:
            p.kill()
        p.wait()
        t_out.join(timeout=5); t_err.join(timeout=5)
        res["rc"] = p.returncode
    finally:
        if p.poll() is None:
            p.kill(); p.wait()
    with open(logpath, "w") as f:
        f.write("\n".join(res["out"]) + "\n=== STDERR ===\n" +
                "\n".join(res["err"]) + "\n")
    return res


def parse_walk(res):
    out = "\n".join(res["out"])
    err = "\n".join(res["err"])
    fired = [int(m) for m in FIRED_RE.findall(out)]
    dataonly = [int(m) for m in DATAONLY_RE.findall(out)]
    steps = [(int(a), int(b), float(c))
             for a, b, c in STEP_RE.findall(err)]
    setstates = SETSTATE_RE.findall(out)
    return {
        "fired": fired, "dataOnly": dataonly, "nTicks": len(steps),
        "maxStep": max([s[0] for s in steps], default=None),
        "maxFn": max([s[1] for s in steps], default=None),
        "maxTimer": max([s[2] for s in steps], default=None),
        "setstates": ["%s:%s" % (t, s) for _, t, s in setstates],
        "msgStarts": MSGSTART_RE.findall(out),
        "ended": bool(END_RE.search(out)),
        "lnHooks": LNHOOK_RE.findall(out),
        "spawns": SPAWN_RE.findall(out),
        "skippedChara": sorted(set(XA_NOGLB_RE.findall(out))),
        "rc": res["rc"],
    }


# --------------------------------------------------------------- e2e ----
def e2e_nurse1(pr):
    """The NURSE1 probe (map7_s01, ERFBFC): the W122 dialogue gate's own
    law (cutscene_dialogue_test.py:129-157) — the message starts (17/18/
    24/27 at steps 4/9/10/12), the 12 Lisa monologue lines in BIN order,
    the charaStates (PLAYER 51/72/155 + NPC0 5/17/18), the 4664 direct
    XA, the walk END + the message-gated wall."""
    w = pr["walks"].get("NURSE1")
    checks = []
    if not w:
        return checks
    for step_, idx in ((4, 17), (9, 18), (10, 24), (12, 27)):
        checks.append(("msg %d starts at step %d" % (idx, step_),
                       (str(idx), str(step_)) in w["msgStarts"]))
    want = [4690, 4677, 4686, 4670, 4669, 4685, 4679, 4689,
            4672, 4673, 4682, 4671]
    fired = w["fired"]
    checks.append(("the 12 monologue audioCmds fire in BIN order",
                   fired[:len(want)] == want))
    for tgt, st in (("PLAYER", 51), ("PLAYER", 72), ("PLAYER", 155),
                    ("NPC0", 5), ("NPC0", 17), ("NPC0", 18)):
        checks.append(("%s SetState %d fires" % (tgt, st),
                       "%s:%d" % (tgt, st) in w["setstates"]))
    checks.append(("the 4664 direct XA fires (map7_s01_2.c:326)",
                   4664 in fired))
    checks.append(("the walk reaches its END", w["ended"]))
    checks.append(("the walk passes step 20",
                   w["maxStep"] is not None and w["maxStep"] >= 20))
    checks.append(("the wall length > 20 s (msg-gated)",
                   w["nTicks"] > 20 * 30))
    return checks


def e2e_last5(pr):
    """The LAST5 probe (ER03FD): the 3-segment chain LAST12 -> LAST5
    fn0 -> fn1, ending with the god-birth slot spawn + the lightning
    storyboard hooks (k_semLnHooks, src/sh1_dms.c:4111-4129)."""
    w = pr["walks"].get("LAST5")
    checks = []
    if not w:
        return checks
    checks.append(("the chain reaches fn1 (the 2nd fn group)",
                   w["maxFn"] is not None and w["maxFn"] >= 1))
    checks.append(("the LAST12 4696 line fires inside the chain",
                   4696 in w["fired"]))
    checks.append(("the LAST5 4698 line fires", 4698 in w["fired"]))
    # the god-birth: the Chara_Incubator slot spawn (map7_s03_3.c:6007)
    god = [s for s in w["spawns"] if s.endswith("Incubator")]
    checks.append(("the god-birth slot spawn fires "
                   "(func_800E9444 Chara_Incubator)", bool(god)))
    # the lightning storyboard: the god barrage (E21+E25), the death
    # strikes + the epilogue dolly (E36/E37), the conversation strikes
    # (E20) and the birth flash (E14, the LAST12 fn1 prelude)
    acts = set((a, b) for a, b in w["lnHooks"])
    checks.append(("the lightning storyboard hooks fire (E14/E16/E20/"
                   "E21/E25/E36/E37)",
                   ({("0", "1"), ("2", "1"), ("0", "4"), ("0", "5"),
                     ("1", "1"), ("0", "7"), ("0", "8"), ("3", "1")}
                    <= acts)))
    checks.append(("the walk reaches its END", w["ended"]))
    return checks


# ---------------------------------------------------------------- main --
def main():
    ap = argparse.ArgumentParser(
        description="voiceline coverage: does every cutscene fire its "
                    "full voiceline set through the PoC's own walk?")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-walk", action="store_true")
    ap.add_argument("--only", default="",
                    help="comma-separated cutscene names (the probe set)")
    ap.add_argument("--e2e-only", action="store_true",
                    help="the two named E2E probes only")
    ap.add_argument("--out", default="",
                    help="the work dir (default: $WORK or "
                         "/home/z/my-project/voicelinecov)")
    ap.add_argument("--keep-dump", action="store_true",
                    help="keep the .wav dumps (default: delete after walk)")
    ap.add_argument("--glb-dir", default="",
                    help="a FOREIGN corpus dir to walk instead of building "
                         "(a staged GLB vintage: <room>.glb + glbs_chara/ "
                         "+ FONT16.TIM + camdat.json) — the stale-vintage "
                         "run; implies --skip-build")
    args = ap.parse_args()
    global WORK, GLB_ROOT
    WORK = args.out or os.environ.get(
        "WORK", "/home/z/my-project/voicelinecov")
    if args.glb_dir:
        GLB_ROOT = os.path.abspath(args.glb_dir)
        args.skip_build = True          # never build into a foreign vintage
        for aux in ("FONT16.TIM", "camdat.json"):
            if not os.path.isfile(os.path.join(GLB_ROOT, aux)):
                print("FATAL: --glb-dir %s lacks %s (the boot's cwd-relative "
                      "lookup)" % (GLB_ROOT, aux))
                return 2
    os.makedirs(os.path.join(WORK, "logs"), exist_ok=True)
    logf = open(os.path.join(WORK, "build.log"), "a")

    def log(msg):
        print(msg)
        logf.write(msg + "\n")
        logf.flush()

    for k, v in (("POC", POC), ("RIP", RIP), ("SEM", SEM),
                 ("SH1_DECOMP", DECOMP), ("BIN", BIN)):
        if not v or (k in ("POC", "SEM", "BIN") and not os.path.exists(v)):
            print("FATAL: env %s not resolved (%r)" % (k, v))
            return 2
    if not os.path.isdir(RIP):
        print("FATAL: RIP %s is not a directory" % RIP)
        return 2

    sem, rooms, audio, anims, voice = load_tables()
    cs = corpus(sem, rooms, audio, voice)
    log("corpus: %d distinct DMS cutscenes (%d with expected voicelines)"
        % (len(cs), sum(1 for i in cs.values() if i["expected"])))

    only = [s for s in args.only.split(",") if s]
    names = only or sorted(cs)
    if args.e2e_only:
        names = [n for n in names if n in ("NURSE1", "LAST5")]

    if not args.skip_build:
        rooms_needed = set(cs[n]["room"] for n in names if n in cs)
        try:
            build(rooms_needed, logf)
        except subprocess.CalledProcessError as e:
            print("BUILD FAILED at rc=%d — see %s" % (e.returncode, logf.name))
            return 2
    else:
        log("build skipped (--skip-build)")

    pr = {"walks": {}, "corpus": []}
    if not args.skip_walk:
        for n in names:
            info = cs.get(n)
            if not info:
                log("SKIP %s: not in the corpus tables" % n)
                continue
            secs = budget_seconds(info)
            log("walk %-9s room=%-8s budget=%d s ..."
                % (n, info["room"], secs))
            t0 = time.time()
            try:
                res = walk(n, info["room"], secs,
                           os.path.join(WORK, "logs", "%s.log" % n))
            except Exception as e:               # noqa: BLE001
                pr["walks"][n] = {"error": str(e)}
                log("  WALK ERROR: %s" % e)
                continue
            w = parse_walk(res)
            w["wallS"] = round(time.time() - t0, 1)
            pr["walks"][n] = w
            exp, fired = info["expected"], w["fired"]
            miss = [i for i in exp if fired.count(i) < exp.count(i)]
            log("  fired %d/%d expected%s  dataOnly=%d  END=%s  wall=%.1fs"
                % (len([i for i in fired if i in exp]), len(exp),
                   ("" if not miss else " MISSING %s" % miss),
                   len(w["dataOnly"]), w["ended"], w["wallS"]))
            if not args.keep_dump:
                wav = os.path.join(WORK, "logs", "dlg_%s.wav" % n)
                if os.path.isfile(wav):
                    os.remove(wav)
    else:
        covp = os.path.join(WORK, "coverage.json")
        if os.path.isfile(covp):
            prior = json.load(open(covp))
            pr["walks"] = prior.get("walks", {})

    # ---- the coverage table + verdicts --------------------------------
    rows = []
    for n in names:
        info = cs.get(n)
        w = pr["walks"].get(n)
        if not info or not w:
            continue
        if "error" in w:
            rows.append({"name": n, "room": info["room"],
                         "expected": info["expected"], "fired": [],
                         "missing": info["expected"], "extra": [],
                         "dataOnly": [], "ended": False,
                         "error": w["error"],
                         "animRowsExpected": len(anims.get(n, {})
                                                  .get("rows", [])),
                         "setstatesFired": 0})
            continue
        exp, fired = info["expected"], w["fired"]
        miss = [i for i in exp if fired.count(i) < exp.count(i)]
        extra = [i for i in fired if i not in exp]
        rows.append({
            "name": n, "room": info["room"], "overlay": info.get("overlay"),
            "expected": exp, "fired": fired, "missing": miss,
            "extra": extra, "dataOnly": w["dataOnly"],
            "nonXaAnomalies": info["nonxa"], "ended": w["ended"],
            "maxStep": w["maxStep"], "maxFn": w["maxFn"],
            "nTicks": w["nTicks"], "wallS": w["wallS"], "rc": w["rc"],
            "animRowsExpected": len(anims.get(n, {}).get("rows", [])),
            "setstatesFired": len(w["setstates"]),
            "setstates": w["setstates"],
            "msgStarts": [list(m) for m in w["msgStarts"]],
            "skippedChara": w.get("skippedChara"),
        })
    full = [r for r in rows if r.get("expected")]
    bad = [r for r in full
           if r["missing"] or not r["ended"] or r.get("error")]
    pr["corpus"] = rows
    pr["summary"] = {
        "probed": len(rows), "withExpected": len(full),
        "fullCoverage": len(full) - len([r for r in full if r["missing"]]),
        "gaps": len([r for r in full if r["missing"]]),
        "notEnded": len([r for r in full if not r.get("ended")]),
        "firedTotal": sum(len(r["fired"]) for r in full),
        "expectedTotal": sum(len(r["expected"]) for r in full),
        "dataOnlyTotal": sum(len(r["dataOnly"]) for r in full),
    }
    e2e = {"NURSE1": e2e_nurse1(pr), "LAST5": e2e_last5(pr)}
    pr["e2e"] = {k: v for k, v in e2e.items()}

    json.dump(pr, open(os.path.join(WORK, "coverage.json"), "w"), indent=1)
    write_md(pr, os.path.join(WORK, "coverage.md"))

    # ---- console summary ------------------------------------------------
    print()
    print("== voiceline coverage: %d cutscene(s) probed, %d with expected "
          "voicelines ==" % (len(rows), len(full)))
    hdr = "%-9s %-8s %5s %5s %5s  %-4s %s"
    print(hdr % ("cutscene", "room", "exp", "fire", "miss", "END",
                 "missing ids"))
    for r in rows:
        print(hdr % (r["name"], r["room"], len(r["expected"]),
                     len(r["fired"]), len(r["missing"]),
                     "yes" if r.get("ended") else "NO",
                     ",".join(str(m) for m in r["missing"]) or "-"))
    for k, v in e2e.items():
        print("\n== E2E %s ==" % k)
        for n, ok in v:
            print("  [%s] %s" % ("PASS" if ok else "FAIL", n))
    print()
    if bad:
        print("VOICELINE COVERAGE GAPS: %d cutscene(s): %s"
              % (len(bad), ", ".join(r["name"] for r in bad)))
        return 1
    if any(not ok for v in e2e.values() for _, ok in v):
        print("E2E PROBE FAILURES (see above)")
        return 1
    print("ALL PROBED CUTSCENES FIRE THEIR FULL VOICELINE SETS")
    return 0


def write_md(pr, path):
    """coverage.md — the report table (per cutscene: expected / fired /
    missing + the animation rows + the END)."""
    s = pr["summary"]
    lines = ["# voiceline-coverage run", "",
             "* probed: %d cutscenes; with expected voicelines: %d"
             % (s["probed"], s["withExpected"]),
             "* fired %d of %d expected voiceline fires; %d data-only "
               "(no staged payload); %d cutscene(s) with gaps; %d never "
               "reached the walk END"
               % (s["firedTotal"], s["expectedTotal"], s["dataOnlyTotal"],
                  s["gaps"], s["notEnded"]), "",
             "| cutscene | room | expected | fired | missing | END | "
             "SetState/anim rows |",
             "|---|---|---|---|---|---|---|"]
    for r in pr["corpus"]:
        lines.append("| %s | %s | %d | %d | %s | %s | %d/%d |" % (
            r["name"], r["room"], len(r["expected"]), len(r["fired"]),
            ",".join(str(m) for m in r["missing"]) or "—",
            "yes" if r.get("ended") else "**NO**",
            r.get("setstatesFired", 0), r.get("animRowsExpected", 0)))
    lines += ["", "## E2E probes", ""]
    for k, v in pr["e2e"].items():
        lines.append("### %s" % k)
        for n, ok in v:
            lines.append("* %s %s" % ("PASS" if ok else "**FAIL**", n))
        lines.append("")
    open(path, "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
