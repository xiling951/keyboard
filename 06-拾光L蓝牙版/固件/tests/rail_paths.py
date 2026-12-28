"""Read only routed layout JSON. Estimate positive rail copper paths using Shapely 2.
Each straight segment is a graph vertex with a cost L/(width*thickness)*rho.
Cost uses the entire segment, even for T-junctions. Pad and via drops, parallel
paths, solder, connector, GND and temperature are deliberately not modelled.
"""
from pathlib import Path
from collections import defaultdict
from math import hypot,inf
import json,heapq,sys
from shapely import LineString,Point,box,Polygon,STRtree
if len(sys.argv)<2:raise SystemExit(__doc__)
def audit(path):
    s=json.loads(path.read_text(encoding='utf8'))
    place=json.loads((path.parent/"placement.json").read_text(encoding='utf8'))
    assert all(s[key]==place[key] for key in ['pads','parts','edge','rf']),f"outdated layout: {path}"
    print("PASS - routed pad/part data agree with placement:",s['name'])
    ant=box(*s['rf'][0]);pcb=Polygon(s['edge'])
    assert pcb.is_valid and abs(ant.area-108)<1e-6 and pcb.disjoint(ant)
    print(f"PASS - RF rectangle 6 x 18 mm outside substrate, minimum geometric gap {pcb.distance(ant):.3f} mm")
    print("CHECK - Whole touching copper objects below can include T-branch overrun and skip short overlapping segments. Prefer the split V5 centreline report in the USB review.")
    items=defaultdict(list);lookup={}
    for p in s['pads']:
        if not p['net']:continue
        x,y,w,h=(p[k] for k in ("x","y","w","h"))
        g=box(x-w/2,y-h/2,x+w/2,y+h/2)
        if p['form']!='rect':
            a=max(w-h,0)/2;b=max(h-w,0)/2
            g=LineString([(x-a,y-b),(x+a,y+b)]).buffer(min(w,h)/2) if a+b else Point(x,y).buffer(w/2)
        name=p['ref']+'.'+p['pin']
        lookup[name]=len(items[p['net']])
        items[p['net']].append((g,p['z'],0,0,0,name))
    for n,x,y,o,d in s['vias']:items[n].append((Point(x,y).buffer(o/2),2,0,0,1,None))
    for n,z,w,x,y,u,v in s['tracks']:
        g=LineString([(x,y),(u,v)]).buffer(w/2)
        length=hypot(u-x,v-y)
        r=length/w/.035*.01724 # milli-ohm, nominal 35 um copper at room temperature
        items[n].append((g,z,r,length,0,None))
    # Verify actual EP connections without crediting any optional copper fill.
    ground=items["GND"]
    tree=STRtree([a[0] for a in ground])
    for tag,ref,count in [("U3.19","U3.9",9),("U6.13","U6.10",1)]:
        pads=[i for i,a in enumerate(ground) if a[-1]==tag]
        assert len(pads)==count
        area=box(*[f(ground[i][0].bounds[k] for i in pads)
                   for k,f in enumerate([min,min,max,max])])
        via_dist=min(hypot(area.centroid.x-x,area.centroid.y-y)
                     for net,x,y,_,_ in s["vias"] if net=="GND")
        assert all(area.disjoint(Point(x,y).buffer(drill/2)) for _,x,y,_,drill in s["vias"])
        seen=set();todo=[pads[0]]
        while todo:
            i=todo.pop()
            if i in seen:continue
            seen.add(i)
            shape,layer,*_=ground[i]
            for j in tree.query(shape,predicate="intersects"):
                if j not in seen and (ground[j][1]==layer or 2 in (ground[j][1],layer)):
                    todo.append(int(j))
        assert all(i in seen for i in pads) and lookup[ref] in seen,(tag,ref)
        assert any(ground[i][4] for i in seen)
        print(f"CHECK - {tag} x{count} to {ref} and GND via by explicit copper, no open hole under EP, nearest GND via {via_dist:.2f} mm from EP centre")
    for net,src,dst in [
        ("VBUS","J1.A4B9","U4.6"),("V5","U4.1","U2.20"),("V5","U4.1","U5.6"),
        ("V5","U4.1","U7.1"),("V33","U7.5","U3.1"),("V33","U7.5","U1.24"),
        ("PORT5","U5.1","J3.1"),("PORT5","U5.1","U6.1"),("TYPE5","U6.12","J2.A4B9"),
        ("H33","U2.21","U9.5")]:
        data=items[net];start=lookup[src];end=lookup[dst]
        assert data[start][-1]==src and data[end][-1]==dst
        tree=STRtree([a[0] for a in data]);todo=[(0.,0.,0,start)];seen=set()
        while todo:
            r,length,via,i=heapq.heappop(todo)
            if i in seen:continue
            seen.add(i)
            if i==end:
                print(f"MODEL - {net:6s} {src:9s} to {dst:8s} {length:6.2f} mm, {via} vias, {r:6.2f} mOhm trace estimate")
                break
            shape,layer,*_=data[i]
            for j in tree.query(shape,predicate="intersects"):
                if j in seen:continue
                _,other,r2,dl,nv,_=data[j]
                if other==layer or 2 in (other,layer):heapq.heappush(todo,(r+r2,length+dl,via+nv,int(j)))
        else:raise AssertionError(f"{net} independent path not found: {src}, {dst}")
for p in sys.argv[1:]:audit(Path(p))
