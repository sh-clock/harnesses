#!/usr/bin/env python3
"""usage: check.py HARNESS_BINARY [ANIM_DIR|RIP env]. Independent model of decomp src/bodyprog/chara/dms.c:54-323 + formats/dms.h
field types (SVECTOR3 s16 stores) + fixed_point.h macros. Compares C harness output."""
import struct, subprocess, sys, glob, os
def i32(x):
    x&=0xFFFFFFFF
    return x-0x100000000 if x&0x80000000 else x
def s16(x):
    x&=0xFFFF
    return x-0x10000 if x&0x8000 else x
def q12mp(a,b): return i32((a*b)>>12)
def norm_s(a):
    a&=0xFFF
    return a-0x1000 if a&0x800 else a
def angle_lerp(f,t,a): return norm_s(q12mp(norm_s(t-f),a)+f)
def parse(path):
    d=open(path,'rb').read()
    chr_n,seg_n=d[1],d[2]
    seg_off,=struct.unpack_from('<I',d,8)
    origin=struct.unpack_from('<iii',d,12)
    ce_off,=struct.unpack_from('<I',d,24)
    segs=[struct.unpack_from('<hh',d,seg_off+4*i) for i in range(seg_n)]
    def entry(off,kfsz):
        k,=struct.unpack_from('<h',d,off); hn=d[off+2]
        nm=d[off+4:off+8]
        ho,ko=struct.unpack_from('<II',d,off+8)
        holds=[struct.unpack_from('<hhh',d,ho+6*i) for i in range(hn)]
        kfs=[struct.unpack_from('<%dh'%kfsz,d,ko+kfsz*2*i) for i in range(k)]
        return dict(nm=nm,k=k,holds=holds,kfs=kfs)
    return dict(origin=origin,segs=segs,cam=entry(28,8),chars=[entry(ce_off+16*i,6) for i in range(chr_n)])
def kf_idx(frame,e):
    kf=frame
    for (s,t,k) in e['holds']:
        if frame<s: break
        if frame<=t: kf=k; break
        kf-=t-s
    # CLAMP macro arithmetic.h: CLAMP(x,0,max)= x<0?0:(x>max?max:x)
    mx=e['k']-1
    return 0 if kf<0 else (mx if kf>mx else kf)
def state(tq,segs):
    fi=tq>>12
    for (s,c) in segs:
        if fi==s+c-1: return 'END' if c>1 else 'SINGLE'
    return 'INTERP'
def interp(tq,e,segs):
    st=state(tq,segs)
    if st=='INTERP': p=tq>>12; n=p+1; a=tq&0xFFF
    elif st=='SINGLE': p=tq>>12; n=p; a=0
    else: p=(tq>>12)-1; n=p+1; a=(tq&0xFFF)+4096
    return kf_idx(p,e),kf_idx(n,e),a
def cam_s(tq,D):
    p,n,a=interp(tq,D['cam'],D['segs']); k0,k1=D['cam']['kfs'][p],D['cam']['kfs'][n]
    out=[s16(k0[i]+q12mp(k1[i]-k0[i],a)) for i in range(6)]
    pj=s16(k0[7]+q12mp(k1[7]-k0[7],a))
    o=D['origin']
    pos=[i32(i32(out[i]+o[i])<<4) for i in range(3)]
    look=[i32(i32(out[3+i]+o[i])<<4) for i in range(3)]
    return pos,look,pj
def char_s(tq,D,idx):
    p,n,a=interp(tq,D['chars'][idx],D['segs']); k0,k1=D['chars'][idx]['kfs'][p],D['chars'][idx]['kfs'][n]
    pos=[s16(k0[i]+q12mp(k1[i]-k0[i],a)) for i in range(3)]
    rot=[angle_lerp(k0[3+i],k1[3+i],a) for i in range(3)]
    o=D['origin']; pos=[i32(i32(pos[i]+o[i])<<4) for i in range(3)]
    return pos,rot
import os
anim=sys.argv[2] if len(sys.argv)>2 else os.path.join(os.environ.get('RIP','.'),'ANIM')
files=sorted(glob.glob(anim+'/*.DMS'))
out=subprocess.run([sys.argv[1]]+files,capture_output=True,text=True)
if out.returncode!=0: print(out.stderr[-2000:]); sys.exit(2)
rows=out.stdout.splitlines()
# index C rows by (file,t,kind,name)
cur=None; cdata={}
for l in rows:
    if l.startswith('FILE '): cur=os.path.basename(l.split()[1])
    elif l.startswith('T '):
        p=l.split(); t=int(p[1])
        if p[2]=='CAM': cdata[(cur,t,'CAM','')]=[int(x) for x in p[3:]]
        else: cdata[(cur,t,'CHARA',p[3])]=[int(x) for x in p[4:]]
bad=checked=0; examples=[]
for fp in files:
    name=os.path.basename(fp); D=parse(fp)
    total=max(s+c for s,c in D['segs']) if D['segs'] else 0
    ts=list(range(0,total*4096,136))+[total*4096]
    for t in ts:
        pos,look,pj=cam_s(t,D); exp=pos+look+[pj]
        got=cdata.get((name,t,'CAM',''))
        checked+=1
        if got!=exp:
            bad+=1
            if len(examples)<10: examples.append((name,t,'CAM',got,exp))
        for i,ch in enumerate(D['chars']):
            p2,r2=char_s(t,D,i); nm=ch['nm'].decode('ascii','replace').rstrip('\x00')
            # C %s stops at first NUL in name[5]; python row key must match that
            nm_c=ch['nm'].split(b'\x00')[0].decode('ascii','replace')
            exp2=p2+r2; got2=cdata.get((name,t,'CHARA',nm_c))
            checked+=1
            if got2!=exp2:
                bad+=1
                if len(examples)<10: examples.append((name,t,nm_c,got2,exp2))
for e in examples: print("MISMATCH",e)
print(f"files={len(files)} checked={checked} mismatches={bad}")
print("RESULT", "PASS" if bad==0 else "FAIL")
