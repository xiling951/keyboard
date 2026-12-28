"""SGL two-layer routing. Hard constraints + multi-source A* + automatic net reordering.
No external service. Build pathfinder.c with the accompanying local toolchain."""
from fixed import *
import sys,time,os,ctypes as ct,subprocess,hashlib,shutil
import numpy as np
from verify import copper
from placement import check
import collections,random
from pathlib import Path
from functools import lru_cache
start=time.perf_counter()
S=int(os.getenv('SG_GRID','10'))
NX=int(math.ceil(126*S))+2;NY=int(math.ceil(94*S))+2;PL=NX*NY
TARGET=Path(os.environ.get('SG12L_BUILD',Path(os.getenv('LOCALAPPDATA',str(OUT)))/'SG12L-build'))
def build():
    src=ROOT/'设计/pathfinder.c';target=TARGET/('sgroute.dll'if os.name=='nt'else'libpathfinder.so')
    if target.exists()and target.stat().st_mtime>src.stat().st_mtime:return target
    TARGET.mkdir(exist_ok=True,parents=True)
    zig=TARGET/'uv/native/Lib/site-packages/ziglang/zig.exe'
    cc=[str(zig),'cc']if zig.exists()else[shutil.which('cc')or'clang']
    copy=TARGET/'pathfinder.c';shutil.copyfile(src,copy)
    subprocess.run([*cc,'-shared','-O3','-ffast-math',*([]if os.name=='nt'else['-fPIC']),'-o',str(target),str(copy)],check=True,stdin=subprocess.DEVNULL,env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(TARGET/'zig-g'),ZIG_LOCAL_CACHE_DIR=str(TARGET/'zig-l')))
    return target
lib=ct.CDLL(str(build()))
pi,ptr=ct.c_int,ct.c_void_p
lib.paint.argtypes=[ptr,pi,pi,pi,ptr,pi];lib.paint.restype=None
lib.walk.argtypes=[ptr,pi,pi,ptr,pi,pi,pi,pi,pi,pi,pi,ptr,pi,ptr];lib.walk.restype=pi
result=np.empty(40000,dtype=np.int32)
def raster(mask,stuff):
    things=np.ascontiguousarray(stuff,dtype=np.float64)
    if len(things):lib.paint(mask.ctypes.data,NX,NY,S,things.ctypes.data,len(things))
def key(x,y,z):return round(x*S)+NX*round(y*S)+PL*z
def seeds(p):return [key(p['x'],p['y'],z)for z in ((0,1)if p['z']==2 else [p['z']])]
def distance(p,q):return math.hypot(p['x']-q['x'],p['y']-q['y'])
def width(n):
    if n in ['VBUS','V5']:return .39
    if n in ['V33','PORT5','TYPE5']:return .29
    if n in ['GND','H33']:return .23
    return .17
def cost(n):return 570 if n=='GND'else 860 if n in ['VBUS','V5','V33','PORT5','H33','TYPE5']else 1100
permanent={'C3_DM','C3_DP','HKM','HKP','HAM','HAP','HCM','HCP','HUM','HUP','XO','XI','HDM','HDP'}
hs={'HAM','HAP','HCM','HCP','HUM','HUP'}
base=[]
def capsule(z,x,y,w,h):
    d=min(w,h)
    return (z,0,x-(w-d)*.5,y-(h-d)*.5,x+(w-d)*.5,y+(h-d)*.5,d*.5)
for p in pads:
    x,y,w,h,z=(p[k]for k in ['x','y','w','h','z'])
    shape=(z,1,x-w/2,y-h/2,x+w/2,y+h/2,0)if p['form']=='rect'else capsule(z,x,y,w,h)
    base.append((p['net'],shape,.171 if p['plated']else .33,.49 if p['plated']else .64,'pad'))
for xx,yy,xx2,yy2 in rf:base.append(('',(2,1,xx,yy,xx2,yy2,0),.14,.55,'rf'))
for _,x,y in holes:base.append(('',(3,0,x,y,x,y,2.02),0,.32,'screw'))
@lru_cache(None)
def outline_mask(w):
    xs,ys=np.arange(NX)[None,:]/S,np.arange(NY)[:,None]/S
    o=profile()
    a=np.empty((3,NY,NX),np.uint8)
    a[0]=~sh.contains_xy(o.buffer(-.345-w/2),xs,ys)
    a[1]=a[0];a[2]=~sh.contains_xy(o.buffer(-.661),xs,ys)
    return a
def obstacles():
    yield from base
    for n,z,w,x,y,a,b in tracks:
        yield n,(z,0,x,y,a,b,w/2),.168,.478,'track'
        # No signal tracks on the other side of the main D+/D- runs.
        if n in hs:yield '@',(1-z,0,x,y,a,b,w/2),.125,.45,'return'
        if n in ('XO','XI'):yield '@',(1-z,0,x,y,a,b,w/2),.055,.42,'return'
    for n,x,y,w,d in vias:yield n,(2,0,x,y,x,y,w/2),.178,.48,'via'
def mask_for(n,w,ignore=set(),override=False):
    m=outline_mask(w).copy()
    items=[]
    for a,shape,tc,vc,kind in obstacles():
        if kind=='return':
            if n=='GND'or override:continue
            # Three radial escapes through the small pad fields of the three ESD arrays.
            z,_,x,y,u,v,_=shape
            if n in ('VBUS','TYPE5','PORT5','OC_N','PON_N')and abs(math.hypot(x-u,y-v)-2.62)<.01:continue
        if a in ignore and kind in ('via','track'):continue
        if a!=n:items.append((*shape,tc+w/2,vc))
        elif kind=='pad':items.append((*shape,-1,.401))
        elif kind=='via':items.append((*shape,-1,.375))
    raster(m,items);return m
def walk(mask,ss,goal,n,cv=None):
    seedsarr=np.ascontiguousarray(ss,dtype=np.int32);vv=pi(0)
    count=lib.walk(mask.ctypes.data,NX,NY,seedsarr.ctypes.data,len(ss),round(goal['x']*S),round(goal['y']*S),goal['z'],
                   round((cv or cost(n))*S/10),20,111,result.ctypes.data,len(result),ct.addressof(vv))
    if count<1:return count
    return result[:count].copy()
def unpack(k):
    z,q=divmod(int(k),PL);y,x=divmod(q,NX)
    return x/S,y/S,z
def connect(n,w,p,m):
    if len(p)<2:return
    cuts=[0,*(np.flatnonzero(np.diff(p,2)!=0)+1),len(p)-1]
    pts=[unpack(p[k])for k in cuts]
    for (x,y,z),(a,b,l)in zip(pts,pts[1:]):
        if l==z:tr(n,z,w,[(x,y),(a,b)])
        else:
            via(n,x,y)
            raster(m,[(3,0,x,y,x,y,.32,-1,.355)])
def choose_start(nodes):
    if len(nodes)<=2:return 0
    ranked=[]
    for i,p in enumerate(nodes):
        category=0 if p['ref'].startswith(('U','J'))else 1
        ranked.append((category,min(p['w'],p['h']),i))
    return min(ranked)[-1]
def route_one(n,group,trial,verbose=False):
    group=group.copy()
    if verbose:print('doing',n,len(group),flush=True)
    todo=group
    w=width(n);m=mask_for(n,w)
    first=todo.pop(choose_start(todo));done=[first];ss=seeds(first)
    while todo:
        q=min(todo,key=lambda b:min(distance(a,b)for a in done))
        r=walk(m,ss,q,n)
        actual=w
        if type(r)==int and w>.18:
            for effective in ([.31,.24]if n in ['VBUS','V5']else [.23,.17]):
                if effective>=w:continue
                r=walk(mask_for(n,effective),ss,q,n)
                if type(r)!=int:actual=effective;break
        if type(r)==int:
            return dict(net=n,first=first['ref']+'.'+first['pin'],to=q['ref']+'.'+q['pin'],code=r,complete=len(done),remain=len(todo),target=q)
        connect(n,actual,r,m)
        ss.extend(r.tolist());ss.extend(seeds(q));done.append(q);todo.remove(q)
    return None
def initial():
    pri=['CCC2','CCC1','IREF','TYPE5','PORT5','H33','VBUS','V33','V5','GND','SYS_EN','SYS_LIM','CCU1','CCU2','EXT_LIM','PON_N','OC_N','BLE_RX','BLE_TX','PIX','PX5','NRST','BOOT','SWDIO','SWCLK']
    nets=bynet()
    other=sorted(set(nets)-permanent-set(pri),key=lambda n:(min(min(p['w'],p['h'])for p in nets[n]),sum(distance(p,q)for p,q in zip(nets[n],nets[n][1:])),n))
    return [*pri,*other]
def run():
    preset()
    baseline=copper(scene(),continuity=False)+check(scene())
    assert not baseline,baseline[:10]
    fixed_len=len(traces)if 'traces'in globals()else len(tracks)
    fixed_vias=len(vias);netgroups=bynet()
    order=initial()
    saved=QA/'order.json'
    if saved.exists() and not os.getenv('SG_RESET'):
        prior=json.loads(saved.read_text(encoding='utf-8'))
        order=[n for n in prior if n in order]+[n for n in order if n not in prior]
    assert set(order)==set(netgroups)-permanent and len(set(order))==len(order)
    counts=collections.Counter()
    print('base',len(order),'nets +',len(permanent),'presets',fixed_len,'segments',flush=True)
    seen=set();record=0;rng=random.Random(721)
    for t in range(int(os.getenv('SG_TRIES',80))):
        del tracks[fixed_len:];del vias[fixed_vias:]
        fail=None
        for i,n in enumerate(order):
            fail=route_one(n,netgroups[n],t,os.getenv('SG_VERBOSE'))
            if fail:break
        if not fail:
            print('ROUTED',t+1,'tries',len(tracks),'segments',len(vias),'vias',round(time.perf_counter()-start,2),'s',flush=True)
            save(OUT/'layout.json')
            saved.write_text(json.dumps(order),encoding='utf-8')
            from verify import audit
            audit(scene());return
        print(t,round(time.perf_counter()-start,2),i,n,fail['first'],fail['to'],'reached',fail['complete'],'left',fail['remain'],'path',fail['code'],len(vias),'vias',flush=True)
        if i>record:
            save(QA/'best-intermediate.draft.json')
            record=i
        counts[n]+=1
        if i==0:
            print(fail);break
        seen.add(tuple(order));order.pop(i)
        jump=max(0,int(i*.49-1))
        if counts[n]>1:jump=max(0,i//4-2)
        if counts[n]>3:jump=0
        order.insert(jump,n)
        if tuple(order)in seen:
            startidx=0;stop=max(i+2,7)
            block=order[startidx:stop];rng.shuffle(block);order[startidx:stop]=block
        saved.write_text(json.dumps(order),encoding='utf8')
    raise RuntimeError('Routing incomplete, do not manufacture')
if __name__=='__main__':run()

