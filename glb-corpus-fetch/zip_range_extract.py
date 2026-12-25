import sys,os,struct,zlib,urllib.request,time
URL=sys.argv[1]; wantname=sys.argv[2]; out=sys.argv[3]
UA={'User-Agent':'arena-auditor'}
def get(url,rng=None):
    h=dict(UA)
    if rng: h['Range']='bytes=%d-%d'%rng
    for attempt in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=120)
        except Exception as e:
            print("  retry %d: %s"%(attempt,e)); time.sleep(2)
    raise SystemExit("give up")
op=urllib.request.build_opener()
class NoAuth(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        r=super().redirect_request(req,fp,code,msg,headers,newurl)
        if r:
            for k in list(r.headers):
                if k.lower()=='authorization': del r.headers[k]
        return r
urllib.request.install_opener(urllib.request.build_opener(NoAuth))
n=int(get(URL).headers['Content-Length'])
def rng(a,b): return get(URL,(a,b)).read()
tail=rng(max(0,n-70000),n-1); i=tail.rfind(b'PK\x05\x06')
cdsize,cdoff=struct.unpack_from('<II',tail,i+12)
cd=rng(cdoff,cdoff+cdsize-1); p=0
while p<len(cd) and cd[p:p+4]==b'PK\x01\x02':
    cs,us=struct.unpack_from('<II',cd,p+20); nl,el,cl=struct.unpack_from('<HHH',cd,p+28)
    off=struct.unpack_from('<I',cd,p+42)[0]
    nm=cd[p+46:p+46+nl].decode('utf-8','replace')
    if os.path.basename(nm).lower()==wantname.lower():
        print("found %s  compressed %.1f MB -> %.1f MB  @%d"%(nm,cs/1e6,us/1e6,off))
        lh=rng(off,off+29); lnl,lel=struct.unpack_from('<HH',lh,26)
        start=off+30+lnl+lel; CH=8_000_000; buf=bytearray(); done=0
        while done<cs:
            e=min(start+done+CH-1, start+cs-1)
            chunk=rng(start+done,e); buf+=chunk; done+=len(chunk)
            print("   %.1f / %.1f MB"%(done/1e6,cs/1e6),end='\r',flush=True)
        print()
        d=zlib.decompress(bytes(buf),-15) if cs!=us else bytes(buf)
        open(out,'wb').write(d); print("saved %s  %.1f MB"%(out,len(d)/1e6)); sys.exit(0)
    p+=46+nl+el+cl
print("NOT FOUND"); sys.exit(1)
