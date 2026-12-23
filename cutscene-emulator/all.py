#!/usr/bin/env python3
"""all.py OUTDIR [NAME...] : every cutscene driver on the original code, one log each (NAME.GROUP.txt). Env: RIP, SH1_DECOMP, EMU, SEM = driver_semantics.json"""
import json,os,re,subprocess,sys,events
D=os.environ['SH1_DECOMP']; J=json.load(open(os.environ['SEM']))['drivers']; O=sys.argv[1]; os.makedirs(O,exist_ok=True); only=sys.argv[2:]
def timer(m,f,fn):
    t=open(f'{D}/src/maps/{m.lower()}/{f}').read(); k=re.search(r'^\w[\w ]*\b'+fn+r'\(void\)[^\n]*\n\{',t,re.M)
    if not k: return ''
    t=t[k.end():]; t=t[:t.index('\n}')]; c={}
    for x in re.findall(r'\bg_Cutscene_Timer\w*\b',t): c[x]=c.get(x,0)+1
    return max(c,key=c.get) if c else ''
# events that load the files or characters a scene uses, and therefore run first in the same boot
PRE={('CAFE2',0):'MapEvent_CafeCutscene',('NURSE2',0):'func_800D725C',('AMUSE2',0):'func_800E558C',('AMUSE2B',0):'func_800E558C',('AQRM',0):'func_800D1FF0,func_800D2408',('AQRM',1):'func_800D1FF0,func_800D2408,func_800D2F74',('AQSH1',0):'func_800D1FF0',('PARK',1):'func_800E1D50',('PARK',3):'func_800E1D50,func_800E219C',('PARK',2):'func_800E1D50,func_800E219C'}
# the finale: the event functions around its drivers (map7_s03_3.c:5256-5665); 449 = Cybil lives, 391 = Kaufmann has the vial
VIAL='391'
FIN=[('FIN_bad','func_800E3390','',''),('FIN_cybil','func_800E3390','449',''),('FIN_vial','func_800E3390',VIAL,''),('FIN_cybil_vial','func_800E3390','449,'+VIAL,''),
     ('FIN_last4','func_800E3B6C',VIAL,'func_800E3390'),('FIN_good_plus','func_800E3C48','449,'+VIAL,'func_800E3390,func_800E3B6C'),('FIN_good','func_800E3C48',VIAL,'func_800E3390,func_800E3B6C'),
     ('FIN_last5b','func_800E3D18','','func_800E3390'),('FIN_endc','func_800E3E84','449','func_800E3390,func_800E3D18')]
def run(m,fn,out,env,tag):
    p=subprocess.run([os.environ['EMU']+'/'+os.environ.get('EMUBIN','emu'),m,fn,os.environ.get('TICKS','15000'),out],env=env,capture_output=True,text=True)
    last=open(out).read().strip().split('\n')[-1] if os.path.exists(out) else ''
    print(tag,m,fn,'|',last[:60] if last.startswith(('END','STOP')) else 'NO END LINE','|',' ; '.join(l for l in p.stderr.strip().split('\n') if not l.startswith(('event ','printf')))[-260:],flush=True)
if __name__=='__main__':
    for n,e in sorted(J.items()):
        if only and n not in only: continue
        for i,g in enumerate(e['fnGroups']):
            m=g['overlay']; f,fn=g['fn'].split(':')
            if g.get('dispatch')=='sequential' or m=='MAP7_S03': continue
            env=dict(os.environ,E_YES='1'); t=timer(m,f,fn)
            if t: env['E_TIMER']=t
            if (n,i) in PRE: env['E_PRE']=PRE[n,i]
            run(m,fn,f'{O}/{n}.{i}.txt',env,f'{n} {i}')
    for n,fn,fl,pre in FIN:
        if only and n not in only: continue
        env=dict(os.environ,E_MASTER='D_800F4805',E_FLAGS=fl,E_PRE=pre); run('MAP7_S03',fn,f'{O}/{n}.txt',env,n)
