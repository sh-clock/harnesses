#!/bin/bash
# port_state.sh TREE OUTBIN : the port's own program with one line per actor and tick after dump_cs_tick's character update (E_STATE=file)
set -e; T=$1; O=$2; B=$(mktemp -d /var/tmp/ps.XXXX); cp -r $T/src $B/src; cp $(dirname $0)/port_state.inc $B/src/
python3 - $B/src/sh1_main.c <<'PY'
import sys
p=sys.argv[1]; s=open(p).read(); a='        sh1_chara_tick(1.0 / 30.0, &g_cutPlayer);\n'; assert s.count(a)==1; s=s.replace(a,'        h_anim();\n'+a+'        h_state();\n')
# the player's animation script of the live loop (playback_step), copied verbatim
q=open(sys.argv[1].replace('sh1_main.c','sh1_playback_selfview.c')).read(); m1='sh1_perf_enter(SH1_PERF_ANIM_SCRIPT);'; m2='sh1_perf_exit();   /* W128-F: ANIM_SCRIPT */'
blk=q[q.index(m1)+len(m1):q.index(m2)] if m1 in q and 'void sh1_cutscene_anim_script_tick(Sh1DmsPlayer' not in q else ''   # newer trees run it in dump_cs_tick themselves
open(sys.argv[1].replace('sh1_main.c','port_anim.inc'),'w').write('static void h_anim(void) { struct { Sh1DmsPlayer *cut; } o = { &g_cutPlayer }, *ovr = &o; (void)ovr;\n'+blk+'\n}\n')
b='        sh1_dms_player_step(&g_cutPlayer, 1.0 / 30.0);\n'; assert s.count(b)==1; s=s.replace(b,'        h_in = g_cutPlayer.semStep; h_fn = g_cutPlayer.semFnIdx;\n'+b)
i=s.index('static void dump_cs_tick('); s=s[:i]+'#include "port_state.inc"\n#include "port_anim.inc"\n'+s[i:]; open(p,'w').write(s)
# sound calls: logged at the head of the port's own functions
import re
q=sys.argv[1].replace('sh1_main.c','sh1_audio.c'); a=open(q).read()
def head(sig,code):
    global a
    n=a.count(sig+' {\n'); assert n==1,(sig,n); a=a.replace(sig+' {\n',sig+' {\n    '+code+'\n')
head('void sh1_audio_sd_call(int task)','h_ev(" SD_Call(%d)", task);')
head('int sh1_audio_dialogue_xa_fire(int sfxId)','if (h_nest++ == 0) h_ev(" SD_Call(%d)", sfxId); h_nest = 0;')
head('void sh1_audio_dialogue_xa_stop(void)','h_ev(" stop");')
head('int sh1_audio_sfx_play(int sfxId, int sdVol, int balance)','h_ev(" sfx(%d,%d,%d)", sfxId, balance, sdVol);')
head('void sh1_audio_sfx_stop(int sfxId)','h_ev(" sfxstop(%d)", sfxId);')
head('static void cs_fire_row(int i)','h_ev(" row(%s)", g_bed[i].sfx);')
head('void sh1_audio_bgm_track_switch(const char *track, int law)','h_ev(" bgm(%s)", track ? track : "-");')
open(q,'w').write(a)
u=sys.argv[1].replace('sh1_main.c','fog_poc.c'); b=open(u).read(); i=b.index('#include "sh1_platform.c"\n')+len('#include "sh1_platform.c"\n'); b=b[:i]+'#include <stdarg.h>\nstatic char h_evb[4000]; static int h_nest; static void h_ev(const char *f, ...) { va_list v; va_start(v, f); size_t n = strlen(h_evb); vsnprintf(h_evb + n, sizeof h_evb - n, f, v); va_end(v); }\n'+b[i:]; open(u,'w').write(b)
PY
cc -O2 -std=c99 -w -o $O $B/src/fog_poc.c -lm; rm -rf $B
