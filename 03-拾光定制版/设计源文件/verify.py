"""Reparse actual board, reconstruct electrical connectivity without consulting router.
Specific to this unrotated SG12 rev A. Not a substitute for KiCad or fab DFM.
"""
from dim import *
from kiutils.board import Board
from shapely.geometry import box, Point, LineString
from shapely.strtree import STRtree
import ast
pcb=Board().from_file(str(BOARD/'SG12.kicad_pcb'),encoding='utf-8')
ref=lambda f:f.graphicItems[0].text
def dot(x,y,d):return Point(x,y).buffer(d/2,64)
def oval(x,y,w,h):
    dx=max(w-h,0)/2;dy=max(h-w,0)/2
    return LineString([(x-dx,y-dy),(x+dx,y+dy)]).buffer(min(w,h)/2,quad_segs=64)
def xy(p):return p.X,p.Y
border=pcb.graphicItems[0]
assert border.layer=='Edge.Cuts' and xy(border.start)==(0,0) and xy(border.end)==(87.2,108)
edge=box(0,0,W,H).boundary
features=[];holes=[];nmap={n.number:n.name for n in pcb.nets}
assign={};positions={};annulus=[]
for f in pcb.footprints:
    name=ref(f);positions[name]=xy(f.position)
    assert not f.position.angle
    for p in f.pads:
        assert not p.position.angle and p.shape in ('circle','rect')
        x=f.position.X+p.position.X;y=f.position.Y+p.position.Y
        n=p.net.name if p.net else None
        tag=f'{name}.{p.number}'
        w,h=xy(p.size)
        g=dot(x,y,w) if p.shape=='circle' else box(x-w/2,y-h/2,x+w/2,y+h/2)
        ls={0,1} if '*.Cu' in p.layers else {int('B.Cu' in p.layers)}
        if p.drill:
            d=p.drill.diameter;h2=p.drill.width or d
            holes.append((tag,oval(x,y,d,h2)))
            if p.type=='thru_hole':annulus.extend([(w-d)/2,(h-h2)/2])
        if p.type!='np_thru_hole':
            if n:assign[tag]=n
            features.append((tag,n,ls,g))
        else:features.append((tag,None,ls,g))
for i,t in enumerate(pcb.traceItems):
    if hasattr(t,'start'):
        g=LineString([xy(t.start),xy(t.end)]).buffer(t.width/2,quad_segs=32)
        features.append(('track'+str(i),nmap[t.net],{int(t.layer=='B.Cu')},g))
    else:
        g=dot(t.position.X,t.position.Y,t.size)
        holes.append(('via'+str(i),dot(t.position.X,t.position.Y,t.drill)))
        annulus.append((t.size-t.drill)/2)
        features.append(('via'+str(i),nmap[t.net],{0,1},g))
assert min(annulus)>.15
N=len(features);parent=list(range(N))
def find(a):
    while a!=parent[a]:
        parent[a]=parent[parent[a]];a=parent[a]
    return a
tree=STRtree([g for _,_,_,g in features])
clear=99;edgegap=99;via_count=0
for i,(tag,n,ls,g) in enumerate(features):
    if tag.startswith('via'):via_count+=1
    edgegap=min(edgegap,g.distance(edge))
    assert box(0,0,W,H).contains(g)
    for j in tree.query(g.buffer(1.5)):
        if j<=i:continue
        other,k,ls2,g2=features[j]
        if not (ls & ls2):continue
        gap=g.distance(g2)
        if n and n==k:
            if g.intersects(g2):parent[find(i)]=find(j)
        else:
            clear=min(gap,clear)
            assert gap>=.2-1e-6,(tag,n,other,k,gap)
assert edgegap>=.3
holemin=min((a.distance(b),na,nb) for j,(na,a) in enumerate(holes) for nb,b in holes[j+1:])
assert holemin[0]>=.25,holemin
for x,y in FIX+LID:
    assert all(a.distance(Point(x,y))>2.9 for t,n,ls,a in features if not t.startswith('H'))
for n in list(nmap.values())[1:]:
    roots={find(i) for i,(t,k,l,g) in enumerate(features) if k==n}
    assert len(roots)==1,(n,roots)
expect={}
for i,p in enumerate([1,6,11,16]):expect[f'U1.{p}']=f'C{i}'
for i,p in enumerate([17,15,10,5]):expect[f'U1.{p}']=f'R{i}'
for p in [3,8,13,18,23,28,38]:expect[f'U1.{p}']='GND'
for c,(a,b) in enumerate([(2,4),(7,9),(12,14),(19,20)]):
    e=f'E{c+1}'
    expect[f'U1.{a}']=expect[e+'.A']=e+'A'
    expect[f'U1.{b}']=expect[e+'.B']=e+'B'
    expect[e+'.C']='GND'
    for r in range(4):
        k=r*4+c+1
        name=e if not r else 'K'+str(k-4)
        expect[name+('.S1' if not r else '.1')]=f'C{c}'
        expect[name+('.S2' if not r else '.2')]=expect[f'D{k}.2']=f'SW{k}'
        expect[f'D{k}.1']=f'R{r}'
        assert positions[name]==(round(X[c],5),Y[r])
assert assign==expect,(set(assign.items())^set(expect.items()))
for i,pt in enumerate(FIX+LID,1):assert positions['H'+str(i)]==pt
assert ROWS==[13,11,7,3] and COLS==[0,4,8,12] and ENC==[(1,2),(5,6),(9,10),(14,15)]
fw=ast.parse((BASE/'固件/CIRCUITPY/shiguang.py').read_text(encoding='utf8'))
fw_pins={s.targets[0].id:ast.literal_eval(s.value) for s in fw.body if isinstance(s,ast.Assign) and isinstance(s.targets[0],ast.Name) and s.targets[0].id in {'ROWS','COLUMNS','ENCODERS'}}
assert fw_pins==dict(ROWS=tuple(ROWS),COLUMNS=tuple(COLS),ENCODERS=tuple(ENC))
result=f"""SG12 rev A | KiUtils re-read + Shapely geometry checks
Board: 87.2 x 108 mm, 2 layers
{len(pcb.footprints)} footprints | {len(assign)} connected pads | {len(holes)} holes including vias and slots
{len(nmap)-1} nets | {len(pcb.traceItems)-via_count} trace segments | {via_count} vias
PASS  One connected component for every net incl. all associated pads and traces
PASS  Pin assignment vs Pico header, 16 switches, 16 diodes and 4 A/B/C triplets
PASS  GPIO constants in shipped firmware vs carrier PCB
PASS  16 control centers and 6 fastener centers vs mechanical parameters
PASS  Min spacing different nets, NC pads and NPTH, same layer: {clear:.3f} mm (limit 0.2)
PASS  Min edge distance including holes: {edgegap:.3f} mm (limit 0.3)
PASS  Min drill-to-drill web: {holemin[0]:.3f} mm (limit 0.25)
PASS  Min annular ring, plated drills incl. slots: {min(annulus):.3f} mm (limit 0.15)
Scope excludes native KiCad DRC, DFM, mask, silk, assembly and electrical tests.
"""
print(result);(BOARD/'几何与连通性检查.txt').write_text(result,encoding='utf8')

