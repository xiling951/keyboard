"""Fit physically connected return vias by the USB layer transitions and controller thermal pad."""
from footprints import *
from shapely.ops import nearest_points
import itertools
def improve(layout):
    if layout.get('local_ground'):return layout
    obstacles=[];surface=[];ground=[];drills=[]
    def place(z,g,n,k):
        if k=='pad':obstacles.append(g.buffer(.40 if n=='GND'else.49,quad_segs=12))
        elif k=='hole':obstacles.append(g.buffer(.62,quad_segs=12))
        elif k=='via':obstacles.append(g.buffer(.505,quad_segs=12))
        elif n!='GND':obstacles.append(g.buffer(.49,quad_segs=12))
        if n=='GND':
            if k!='via':ground.append((z,g))
        else:surface.append((z,g.buffer(.43 if k=='hole'else .285,quad_segs=10)))
    for p in layout['pads']:place(p['z'],padshape(p),p['net'],'pad'if p['plated']else'hole')
    for n,z,w,x,y,u,v in layout['tracks']:place(z,LineString([(x,y),(u,v)]).buffer(w/2,quad_segs=6),n,'segment')
    for n,x,y,o,h in layout['vias']:place(2,Point(x,y).buffer(o/2,quad_segs=12),n,'via')
    for _,x,y in layout['holes']:place(2,Point(x,y).buffer(2),'','hole')
    for b in layout['rf']:place(2,box(*b).buffer(.4),'','hole')
    block=sh.STRtree(obstacles)
    st=sh.STRtree([b for z,b in surface])
    gt=sh.STRtree([g for z,g in ground])
    board=profile().buffer(-.65)
    def add(label,x,y,max_dist,force=False):
        current=min(math.hypot(x-a,y-b)for n,a,b,o,h in layout['vias']if n=='GND')
        if current<1.36 and not force:return
        distances=[]
        l=round(max_dist*10)
        for i,j in itertools.product(range(-l,l+1),repeat=2):
            a,b=round(x+i*.1,2),round(y+j*.1,2)
            dist=math.hypot(a-x,b-y)
            if dist<=max_dist and (force or dist<current-.12):distances.append((dist,a,b))
        distances.sort()
        best=None
        for dist,a,b in distances:
            if best and dist>best[0]:break
            p=Point(a,b)
            if len(block.query(p,predicate='intersects'))or not board.contains(p):continue
            if any(math.hypot(a-u,b-v)<.86 for _,u,v,_,_ in layout['vias']):continue
            # Anchor to known GND copper on at least one side without relying on a future flood.
            for k in gt.query(p,predicate='dwithin',distance=4.4):
                z,g=ground[k]
                if g.distance(p)<=.17:
                    candidate=(dist,(a,b),[])
                    if not best or candidate[0]<best[0]:best=candidate
                    break
                e=nearest_points(p,g)[1]
                # End at least 0.06 mm inside an existing pad or trace when possible.
                inner=g.buffer(-.06)
                if not inner.is_empty:e=nearest_points(p,inner)[1]
                u,v=round(e.x,4),round(e.y,4)
                da,db=u-a,v-b;k0=min(abs(da),abs(db));xx,yy=math.copysign(k0,da),math.copysign(k0,db)
                vlen=math.hypot(da,db)
                score=dist+.21*vlen
                if best and score>=best[0]:continue
                for layer in [0,1]if z==2 else[z]:
                    for mid in [(a+xx,b+yy),(u-xx,v-yy)]:
                        m=[(a,b),xy(*mid),(u,v)]
                        line=LineString(m)
                        if any(surface[j][0]in (layer,2)for j in st.query(line,predicate='intersects'))or not board.contains(line):continue
                        ts=[['GND',layer,.19,x0,y0,x1,y1]for (x0,y0),(x1,y1)in zip(m,m[1:])if math.hypot(x0-x1,y0-y1)>.004]
                        candidate=(score,(a,b),ts)
                        if not best or score<best[0]:best=candidate
        if best:
            _,(a,b),lines=best
            layout['vias'].append(['GND',a,b,.6,.3]);layout['tracks'].extend(lines)
            layout['local_ground'].append(dict(anchor=label,via_mm=[a,b],distance_mm=round(math.hypot(x-a,y-b),4),stub_mm=round(sum(math.hypot(x-u,y-v)for _,_,_,x,y,u,v in lines),4)))
    layout['local_ground']=[]
    add('U6 EP',119.45,29.08,3.5,True)
    add('HD',101.36,26.70,3.2)
    add('C3 USB',101,66.86,3.4)
    add('HK near hub',92.6,31.7,3.4)
    add('HK near MCU',90.6,33.15,3.4)
    # Add the opposite return on widely spaced module series resistors.
    for name,u,v,_,_ in tuple(layout['vias']):
        if name in ['C3_DM','C3_DP','HDM','HDP']:add(name,u,v,2.4)
    return layout
if __name__=='__main__':
    x=json.loads((OUT/'layout.json').read_text(encoding='utf8'))
    improve(x)
    print(x['local_ground'])
    from verify import audit
    from verify import copper
    print(copper(x)[:12])
