"""Negotiated congestion for a two-layer board. Fixed USB routes and all component lands are hard blocks.
Each trial may cross other trial traces. Only a zero-conflict solution, checked as vectors, is saved as layout.json."""
from route import *
from power import links
from dataclasses import dataclass
@dataclass
class Branches:
    lines:list
    vias:list
    cells:np.ndarray
    length:float
    bodies:list
lib.walk_pen.argtypes=[*lib.walk.argtypes,ptr,ptr,pi];lib.walk_pen.restype=pi
buf=np.zeros((3,NY,NX),np.uint8)
hist=np.zeros((3,NY,NX),np.uint16)
routes={}
reserved={}
groups=bynet()
rng=random.Random(int(os.getenv('SG_SEED','1204' if COMPACT else '1203')))
def conductor(n):
    return {'VBUS':.345,'V5':.33,'GND':.195,'V33':.255,'TYPE5':.26,'PORT5':.255,'H33':.215}.get(n,.165)
def dynamic(n,w):
    buf.fill(0)
    items=[]
    for net,q in routes.items():
        if n==net:continue
        items.extend((z,f,a,b,x,y,r,w/2+(.17 if t else .165),.477 if not t else .48) for z,f,a,b,x,y,r,t in q.bodies)
    if items:raster(buf,items)
    return buf
def astar(mask,soft,ss,q,n,pen):
    st=np.ascontiguousarray(ss,dtype=np.int32)
    vv=pi(0)
    count=lib.walk_pen(mask.ctypes.data,NX,NY,S0:=st.ctypes.data,len(st),round(q['x']*S),round(q['y']*S),q['z'],round(cost(n)*S/10),16,111,result.ctypes.data,len(result),ct.addressof(vv),soft.ctypes.data,hist.ctypes.data,pen)
    return count if count<=0 else result[:count].copy()
def one(n,pen,t):
    nt,nv=len(tracks),len(vias)
    todo=groups[n].copy()
    if n=='GND'and 'U1.35'in links:
        todo=[dict(p,x=86.4,y=34.0,z=2) if p['ref']=='U1'and p['pin']=='35'else p for p in todo]
    w=conductor(n)
    prior=routes.get(n)
    cells=[]
    if n in reserved:
        initial,prefix=reserved[n]
        ss=prefix[:];done=initial[:]
        todo=[p for p in todo if p not in initial]
    else:
        if t>0 and t%5==3:first=todo.pop(rng.randrange(len(todo)))
        else:first=todo.pop(choose_start(todo))
        ss=seeds(first);done=[first]
    soft=dynamic(n,w);m=mask_for(n,w)
    while todo:
        q=min(todo,key=lambda b:min(distance(a,b)for a in done))
        r=astar(m,soft,ss,q,n,pen)
        actual=w
        if type(r)==int:
            for ww,ov in [(.17,False),(w,True),(.17,True)]:
                if ww>=w and not ov:continue
                r=astar(mask_for(n,ww,override=ov),soft,ss,q,n,pen)
                if type(r)!=int:actual=ww;break
        if type(r)==int:
            del tracks[nt:];del vias[nv:]
            if prior is not None:return
            raise RuntimeError((n,'cannot reach',q,r))
        connect(n,actual,r,m)
        ss.extend(r.tolist());ss.extend(seeds(q));cells.append(r)
        done.append(q);todo.remove(q)
        ref=q['ref']+'.'+q['pin']
        if ref in links:
            others,path=links[ref]
            ss.extend(path)
            for node in others:
                if node in todo:
                    todo.remove(node);done.append(node)
                    ss.extend(seeds(node))
    wire=tracks[nt:];holes=vias[nv:]
    del tracks[nt:];del vias[nv:]
    allpts=np.concatenate([*cells,np.array([key(x,y,2)for _,x,y,_,_ in holes],dtype=np.int32)])
    body=[(z,0,x,y,a,b,ww*.5,0)for _,z,ww,x,y,a,b in wire]+[(2,0,x,y,x,y,o*.5,1)for _,x,y,o,d in holes]
    routes[n]=Branches(wire,holes,allpts,sum(math.hypot(x-a,y-b)for _,z,ww,x,y,a,b in wire),body)
def negotiate(active,pen,t):
    for n in active:one(n,pen,t)
def collision():
    result={}
    for n,r in routes.items():
        m=dynamic(n,conductor(n))
        ids=r.cells
        occupied=m.ravel()[ids].astype(bool)
        if occupied.any():result[n]=ids[occupied]
    return result
def pressure(viol,t):
    a=hist.ravel()
    amp=int(min(110,16+t*.85))
    for n,ids in viol.items():
        v=np.unique(ids)
        for dx,dy,wt in [(0,0,amp),(1,0,amp//2),(-1,0,amp//2),(0,1,amp//2),(0,-1,amp//2),(1,1,amp//4),(-1,1,amp//4),(1,-1,amp//4),(-1,-1,amp//4)]:
            idx=v+dx+dy*NX
            a[idx]=np.minimum(1700,a[idx].astype(np.int32)+wt)
def pack():
    s=scene();s['tracks']=list(tracks);s['vias']=list(vias)
    for q in routes.values():
        s['tracks'].extend(q.lines)
        s['vias'].extend(q.vias)
    return s
def go():
    preset()
    from power import rails
    reserved.update(rails())
    e=check(scene())+copper(scene(),False)
    if e:raise ValueError(e[:6])
    order=initial()
    print('Routing',NAME,'grid cells per mm',S,'A* targets',len(order),flush=True)
    best=1e20
    active=order[:]
    last_better=0
    for t in range(int(os.getenv('SG_TRIES','105'))):
        pen=min(1800,round(9*1.16**min(t,34))+2*t)
        negotiate(active,pen,t)
        viol=collision()
        count=sum(map(len,viol.values()))
        msg=sorted([(len(v),n)for n,v in viol.items()],reverse=True)
        print(t,round(time.perf_counter()-start,2),'s',sum(len(r.vias)for r in routes.values()),'vias',len(viol),'nets',count,'cells',msg[:7],flush=True)
        if not viol:
            s=pack()
            from verify import audit
            audit(s)
            save(OUT/'layout.json',s)
            print('FINAL',len(s['tracks']),'lines',len(s['vias']),'vias',flush=True)
            return
        if count<best:
            last_better=t
            best=count
            save(QA/'negotiated.draft.json',pack())
            (QA/'residual.json').write_text(json.dumps({n:[unpack(i)for i in v[:46]]for n,v in viol.items()},indent=1),encoding='utf8')
        pressure(viol,t)
        active=list(viol)
        # Escape an interleaved pair that cannot move until neighbours are ripped up.
        if t-last_better>=5 and best<80 and (t-last_better)%5==0:
            radius=min(7.5,1.2+(t-last_better)*.13)
            seeds_xy=[(x,y)for ids in viol.values()for x,y,z in map(unpack,ids[:12])]
            near=[]
            for n,q in routes.items():
                if n in viol:continue
                xy=q.cells%PL
                gx,gy=(xy%NX)/S,(xy//NX)/S
                if any(np.any((gx-x)**2+(gy-y)**2<radius**2)for x,y in seeds_xy):near.append(n)
            print('release neighbours',round(radius,2),near,flush=True)
            active=near+active
            for x,y in seeds_xy:
                # A local pressure ramp blocks both sides of a repeatedly chosen crossing.
                xx,yy=round(x*S),round(y*S)
                area=hist[:,max(0,yy-4):yy+5,max(0,xx-4):xx+5]
                area[:]=np.minimum(1600,area.astype(np.int32)+6)
        if t%4==1:rng.shuffle(active)
        elif t%4==2:active=active[::-1]
        elif t%4==3:active.sort(key=lambda n:len(viol.get(n,())))
        else:active.sort(key=lambda n:len(viol.get(n,())),reverse=True)
    raise RuntimeError('Unresolved crossings remain; no routing release')
if __name__=='__main__':go()

