#!/usr/bin/env python3
"""dms_light_aim model check: feeds every (dx,dy,dz) sampled from the 25
rip DMS files carrying LIGH+L_IN (engine tick step 136 Q12, decomp
dms.c sampler in Python) through the C harness built from the VERBATIM
PoC lines, and compares mag/pitch/yaw against the decomp forms:
  mag   = Math_Vector2MagCalcSafeQ6 (math.h:184-185)
  pitch = -ratan2_PoCpolicy(dy, mag)  (the project's atan2-trunc policy,
          sh1_playback_selfview r2_ratan2 / sh1_vcam vc_ratan2 — the
          SAME policy the pristine code claims; only mag is under audit)
  yaw   = ratan2_PoCpolicy(dx, dz)
Also reports the pristine-code control numbers when run pre-fix."""
import glob,struct,os,math,subprocess,sys
def i32(x):
    x&=0xFFFFFFFF; return x-0x100000000 if x&0x80000000 else x
def s16(x):
    x&=0xFFFF; return x-0x10000 if x&0x8000 else x
def q12mp(a,b): return i32((a*b)>>12)
def parse(p):
    d=open(p,'rb').read(); chr_n,seg_n=d[1],d[2]
    seg_off,=struct.unpack_from('<I',d,8); origin=struct.unpack_from('<iii',d,12); ce,=struct.unpack_from('<I',d,24)
    segs=[struct.unpack_from('<hh',d,seg_off+4*i) for i in range(seg_n)]
    def entry(off,kfsz):
        k,=struct.unpack_from('<h',d,off); hn=d[off+2]; nm=d[off+4:off+8]
        ho,ko=struct.unpack_from('<II',d,off+8)
        holds=[struct.unpack_from('<hhh',d,ho+6*i) for i in range(hn)]
        kfs=[struct.unpack_from('<%dh'%kfsz,d,ko+kfsz*2*i) for i in range(k)]
        return dict(nm=nm,k=k,holds=holds,kfs=kfs)
    return dict(origin=origin,segs=segs,chars=[entry(ce+16*i,6) for i in range(chr_n)])
def kf_idx(fr,e):
    kf=fr
    for s,t,k in e['holds']:
        if fr<s: break
        if fr<=t: kf=k; break
        kf-=t-s
    return max(0,min(kf,e['k']-1))
def state(tq,segs):
    fi=tq>>12
    for s,c in segs:
        if fi==s+c-1: return 'END' if c>1 else 'SINGLE'
    return 'INTERP'
def interp(tq,e,segs):
    st=state(tq,segs)
    if st=='INTERP': p=tq>>12; n=p+1; a=tq&0xFFF
    elif st=='SINGLE': p=tq>>12; n=p; a=0
    else: p=(tq>>12)-1; n=p+1; a=(tq&0xFFF)+4096
    return kf_idx(p,e),kf_idx(n,e),a
def sample(tq,D,idx):
    p,n,a=interp(tq,D['chars'][idx],D['segs']); k0,k1=D['chars'][idx]['kfs'][p],D['chars'][idx]['kfs'][n]
    pos=[s16(k0[i]+q12mp(k1[i]-k0[i],a)) for i in range(3)]
    o=D['origin']; return [i32(i32(pos[i]+o[i])<<4) for i in range(3)]
def eng_mag(x,z):
    a=x>>6; b=z>>6
    u=(a*a+b*b)&0xFFFFFFFF
    return i32(math.isqrt(u)<<6)
def ratan2_policy(y,x):
    if x==0 and y==0: return 0
    r=int(math.atan2(y,x)/(math.pi*2)*4096)
    while r<-2048: r+=4096
    while r>2047: r-=4096
    return r
anim=sys.argv[2] if len(sys.argv)>2 else os.path.join(os.environ.get('RIP','.'),'ANIM')
trips=[]
for fp in sorted(glob.glob(anim+'/*.DMS')):
    D=parse(fp); idx={c['nm']:i for i,c in enumerate(D['chars'])}
    if b'LIGH' not in idx or b'L_IN' not in idx: continue
    total=max(s+c for s,c in D['segs'])
    for t in range(0,total*4096,136):
        lp=sample(t,D,idx[b'LIGH']); li=sample(t,D,idx[b'L_IN'])
        trips.append((li[0]-lp[0],li[1]-lp[1],li[2]-lp[2]))
inp="\n".join(f"{a} {b} {c}" for a,b,c in trips)+"\n"
out=subprocess.run([sys.argv[1]],input=inp,capture_output=True,text=True)
assert out.returncode==0, out.stderr
rows=[l.split() for l in out.stdout.splitlines() if l.strip()]
assert len(rows)==len(trips), f"row count {len(rows)} != {len(trips)}"
magbad=pitchbad=yawbad=0; maxmag=maxpitch=0
for (dx,dy,dz),r in zip(trips,rows):
    cmag,cpitch,cyaw=int(r[3]),int(r[4]),int(r[5])
    em=eng_mag(dx,dz); ep=-ratan2_policy(dy,em); ey=ratan2_policy(dx,dz)
    if cmag!=em: magbad+=1; maxmag=max(maxmag,abs(cmag-em))
    if cpitch!=ep: pitchbad+=1; maxpitch=max(maxpitch,abs(cpitch-ep))
    if cyaw!=ey: yawbad+=1
print(f"pairs={len(trips)} mag_mismatch={magbad} max|dMag|={maxmag} pitch_mismatch={pitchbad} max|dPitch|={maxpitch} yaw_mismatch={yawbad}")
print("RESULT", "PASS" if (magbad==0 and pitchbad==0 and yawbad==0) else "FAIL")
sys.exit(0 if (magbad==0 and pitchbad==0 and yawbad==0) else 1)
