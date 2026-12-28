"""Independent SG12L C5 USB end-to-end and supply trunk review.
Python 3.11, gerbonara 1.5.0, Shapely 2.1.2. Run python -X utf8 -B inspect_paths.py.
Only writes beside this script. Does not open a browser, tool GUI or any device.
"""
from __future__ import annotations
import os,sys,json,csv,math,heapq,subprocess,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from dataclasses import dataclass
from functools import lru_cache
import shapely as sh
from shapely.ops import substring

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
sys.dont_write_bytecode=True
if not __debug__:raise SystemExit('Run without -O')
if len(sys.argv)==1:
    for v in 'CS':
        env={**os.environ,'SG12L_VARIANT':'compact' if v=='S' else 'full'}
        subprocess.run([sys.executable,'-X','utf8','-B',str(Path(__file__).resolve()),v],env=env,check=True)
    raise SystemExit()
v=sys.argv[1];assert v in ('C','S')
sys.path.insert(0,str(ROOT/'设计'))
import camcheck as cam
assert cam.NAME==('SG12L' if v=='C' else 'SG12L-S')
def number(a):return round(a,6)
def key(z,x,y):return (int(z),number(x),number(y))
def xy(a):return a[1:]
def pt(g):return sh.Point(*xy(g))
def layer(a):return 'TB'[a[0]]
def loc(a):return f"{layer(a)}({a[1]:g},{a[2]:g})"
def fmt(x):return f"{x:.5f}"
def normpath(src):return src.relative_to(ROOT).as_posix()
folder=OUT/v
folder.mkdir(exist_ok=True)
def write(name,rows):
    with (folder/name).open('w',encoding='utf-8-sig',newline='') as file:csv.writer(file).writerows(rows)

native=cam.NAME+'-projectR5'
C=cam.CAM(native,reopened=True)
C.layers()
C.connection()
assert not C.errors,C.errors
report=cam.read(C.q/'CAM.json') if (C.q/'CAM.json').is_file() else C.stats
assert report['gerber_sha256']==C.stats['gerber_sha256'] and report['layout_sha256']==C.stats['layout_sha256']
for n in ('HUM','HUP','HCM','HCP','HAM','HAP','HDM','HDP','HKM','HKP'):
    for k in ('track_mm','vias','reference_gap_mm'):
        assert C.stats[n][k]==report[n][k]
assert not report['opens'] and not report['shorts']
s=C.s
assert s['stamp']['text']==cam.NAME+' C5'
pads={p['ref']+'.'+p['pin']:p for p in s['pads']}
GND={z:sh.union_all(C.named[(z,'GND')]) for z in (0,1)}
# Group actual copper polygons by layer and electrically assigned net for gap classification.
objects={}
for z in (0,1):
    blocks=[];labels=[]
    for (side,net),polys in C.named.items():
        if side==z and net!='GND':
            blocks.extend(polys);labels.extend([net]*len(polys))
    objects[z]=(sh.STRtree(blocks),labels,blocks)

@dataclass(frozen=True)
class Edge:
    a: tuple
    b: tuple
    width: float
    trace: int
    net: str
    def via(self):return self.a[0]!=self.b[0]
    def mm(self):return 0 if self.via() else math.dist(xy(self.a),xy(self.b))
    def mohm(self):return 0 if self.via() else .01724*self.mm()/(.035*self.width)
    def geometry(self):return sh.LineString([xy(self.a),xy(self.b)])
    def rev(self):return Edge(self.b,self.a,self.width,self.trace,self.net)
def mm(edges):return sum(t.mm() for t in edges)
def via(edges):return sum(t.via() for t in edges)
def resistance(edges):return sum(t.mohm() for t in edges)
def widths(edges):return '/'.join(f"{x:g}" for x in sorted(set(t.width for t in edges if not t.via())))
def split(net):
    # Keep the original CAD centre lines. Split each segment at same-net intersections,
    # via centres and pad-centre junctions. No edge inferred by diagram appearance.
    data=[(i,z,w,sh.LineString([(x,y),(u,v)])) for i,(n,z,w,x,y,u,v) in enumerate(s['tracks']) if n==net]
    vias=[(x,y) for n,x,y,d,h in s['vias'] if n==net]
    marks=[(p['z'],sh.Point(p['x'],p['y'])) for p in s['pads'] if p['net']==net and net!='V5']
    marks.extend((2,sh.Point(x,y)) for x,y in vias)
    con=defaultdict(list);byid={}
    def add(e):
        con[e.a].append(e);con[e.b].append(e.rev())
    for i,z,w,line in data:
        byid[i]=line
        cuts={0.,line.length}
        for j,other,_,g in data:
            if j==i or z!=other or not line.intersects(g):continue
            for xy0 in sh.get_coordinates(line.intersection(g)):cuts.add(line.project(sh.Point(*xy0)))
        for side,p in marks:
            if side in (z,2) and line.distance(p)<1e-7:cuts.add(line.project(p))
        nodes=[key(z,*line.interpolate(pos).coords[0]) for pos in sorted(cuts)]
        for a,b in zip(nodes,nodes[1:]):
            if a!=b:add(Edge(a,b,w,i,net))
    for x,y in vias:
        a=key(0,x,y);b=key(1,x,y)
        if net!='V5':assert a in con and b in con,(net,a,b)
        add(Edge(a,b,0,-1,net))
    return con,byid

class Trace:
    def __init__(self,net):
        self.net=net;self.graph,self.byid=split(net)
    def pad_node(self,ref):
        p=pads[ref];assert p['net']==self.net,(ref,p['net'],self.net)
        dist,node=min((math.hypot(x-p['x'],y-p['y']),(z,x,y)) for z,x,y in self.graph if p['z'] in (2,z))
        if self.net=='V5':
            assert dist<.09 and cam.padshape(p).covers(pt(node)),(ref,dist)
        else:assert dist<1e-6,(ref,dist)
        return node
    def path(self,src,dst):
        root=self.pad_node(src);end=self.pad_node(dst)
        source={root:None};seen=set();best={root:0.};queue=[(0.,root)]
        while queue:
            d,node=heapq.heappop(queue)
            if node in seen:continue
            seen.add(node)
            if node==end:break
            for e in self.graph[node]:
                cost=d+(e.mohm() if self.net=='V5' else e.mm())+int(e.via())*1e-7
                if cost<best.get(e.b,math.inf):
                    source[e.b]=e;best[e.b]=cost;heapq.heappush(queue,(cost,e.b))
        assert end in seen,(src,dst,len(seen))
        edges=[]
        while end!=root:
            t=source[end];edges.append(t);end=t.a
        return list(reversed(edges))

def shared(a,b):
    i=0
    while i<min(len(a),len(b)) and a[i]==b[i]:i+=1
    return a[:i]
@lru_cache(None)
def distance(e):
    # A missing opposing GND projection is a geometry warning, not proof of a broken return.
    line=e.geometry()
    return line.difference(GND[1-e.a[0]])
def segments(g):
    for item in sh.get_parts(g):
        if isinstance(item,sh.LineString) and item.length>1e-8:yield item

def gapinfo(edges):
    along=0;gaps=[]
    for t in edges:
        if t.via():continue
        g=t.geometry()
        blocks=[]
        for l in segments(distance(t)):
            a,b=sorted(g.project(sh.Point(*tuple(l.coords[i]))) for i in (0,-1))
            blocks.append((a+along,b+along,substring(g,a,b)))
        for start,stop,l in sorted(blocks,key=lambda p:p[0]):
            z=t.a[0]
            if gaps and gaps[-1][0]==z and abs(gaps[-1][2]-start)<1e-7 and sh.Point(gaps[-1][3].coords[-1]).distance(sh.Point(l.coords[0]))<1e-7:
                gaps[-1][2]=stop
                gaps[-1][3]=sh.LineString(list(gaps[-1][3].coords)+list(l.coords)[1:])
            else:gaps.append([z,start,stop,l])
        along+=t.mm()
    return gaps
def classify(l,z):
    tree,names,polys=objects[1-z]
    seen=Counter()
    for i in tree.query(l,predicate='intersects'):
        xx=l.intersection(polys[i]).length
        if xx>.0001:seen[names[i]]+=xx
    hole=l.intersection(C.cut).length
    if hole>.0001:seen["钻孔"]+=hole
    left=l.length-sum(seen.values())
    if left>.0001:seen["间隙"]+=left
    return '/'.join(f'{n} {val:.3f}' for n,val in seen.most_common())
def via_info(t):
    all_ground=[(x,y,"地过孔") for n,x,y,_,_ in s['vias'] if n=="GND"]
    all_ground += [(p["x"],p["y"],p['ref']+'.'+p['pin']) for p in s['pads'] if p["net"]=="GND" and p["plated"] and p["drill"]]
    dist,x,y,k=min((math.dist((x,y),xy(t.a)),x,y,k)for x,y,k in all_ground)
    dv,xv,yv=min((math.dist((x,y),xy(t.a)),x,y)for x,y,k in all_ground if k=="地过孔")
    return [loc(t.a),fmt(dv),f'{xv:g},{yv:g}',fmt(dist),f'{k} ({x:g},{y:g})']
def source_check():
    archive=C.d/'Gerber.zip'
    rows=[["文件或归档成员","SHA-256"]]
    for file in [archive,C.q/"CAM.json",ROOT/"电路"/v/"layout.json",ROOT/"设计"/"camcheck.py"]:
        if file.is_file():rows.append([normpath(file),cam.digest(file)])
    for name in C.z.namelist():
        if name.endswith(('.GTL','.GBL','.GKO','.DRL')):
            rows.append([name,hashlib.sha256(C.z.read(name)).hexdigest()])
    write("来源摘要.csv",rows)
source_check()

# The ESP32-C3 USB paths cross a series resistor. Treat that footprint's pad pitch
# as a separate interval; it is not PCB trace and receives no fictitious ground coverage.
nets={n:Trace(n) for n in ('HUP','HUM','HCP','HCM','HAP','HAM','HKP','HKM','HDP','HDM','C3_DP','C3_DM','V5')}
paths={};joins={};contacts={}
for j,pref,plus,minus in [('J1','HU','16','15'),('J2','HC','5','4')]:
    for pol,pin,tail in [('P',plus,'6'),('M',minus,'7')]:
        route=nets[pref+pol];stub=route.path(j+'.A'+tail,j+'.B'+tail)
        a,b=[route.path('U2.'+pin,j+'.'+d+tail)for d in 'AB']
        trunk=shared(a,b)
        assert trunk and abs(mm(stub)-(mm(a)+mm(b)-2*mm(trunk)))<1e-5
        assert abs(mm(a)+mm(b)-mm(trunk)-sum(g.length for g in route.byid.values()))<.00001
        for suffix,edges,lab in [('A',a,j+'.A'+tail),('B',b,j+'.B'+tail)]:
            paths[j+suffix,pol]=edges;contacts[j+suffix,pol]=('U2.'+pin,lab)
        paths[j+'共用',pol]=trunk;contacts[j+'共用',pol]=('U2.'+pin,loc(trunk[-1].b))
        joins[j,pol]=(trunk,a[len(trunk):],b[len(trunk):],stub)
for j,plus,minus in [('J3',('HAP','U2.7','J3.3'),('HAM','U2.6','J3.2')),
                     ('U1',('HKP','U2.11','U1.33'),('HKM','U2.10','U1.32')),
                     ('R前',('HDP','U2.9','R30.1'),('HDM','U2.8','R29.1')),
                     ('R后',('C3_DP','R30.2','U3.14'),('C3_DM','R29.2','U3.13'))]:
    for pol,(n,a,b) in zip('PM',[plus,minus]):
        edges=nets[n].path(a,b)
        assert abs(mm(edges)-sum(g.length for g in nets[n].byid.values()))<.00001
        paths[j,pol]=edges;contacts[j,pol]=(a,b)
for pol in 'PM':
    a=paths['R前',pol];b=paths['R后',pol]
    assert abs(math.dist(xy(a[-1].b),xy(b[0].a))-1.66)<1e-6
    paths['U3',pol]=a+b
    contacts['U3',pol]=(contacts['R前',pol][0],contacts['R后',pol][1])
branch=[["母座","极性","分支位置","U2至分支/mm","分支至A/mm","分支至B/mm","A至B总短接/mm","相对3.5mm建议余量/mm"]]
for (j,pol),(trunk,a,b,stub) in joins.items():
    branch.append([j,pol,loc(trunk[-1].b),*(fmt(x)for x in [mm(trunk),mm(a),mm(b),mm(stub),3.5-mm(stub)])])
write("翻转分支.csv",branch)
via_rows=[['路径','极性','网络','离开层和孔坐标','最近GND过孔/mm','该孔位置','最近跨层地连接/mm','位置或位号']]
table=[['路径','极性','U2侧端点','另一端点','铜线总长/mm','正面/mm','背面/mm','线宽/mm','换层孔数','对面非地/mm','占铜线比例','最长连续非地/mm','连续区间数']]
gaps_table=[['路径','极性','走线层','离起点/mm','到起点/mm','连续非地/mm','起点X','起点Y','终点X','终点Y','对面网络或空隙/mm']]
pairs=[['路径','P/mm','M/mm','P−M/mm','P孔','M孔','加入每过孔1.6mm后差/mm','P非地/mm','M非地/mm','P最长间断/mm','M最长间断/mm']]
usbsegs=[['路径','正负','源线段索引','网名','走线层或换层','起点X','起点Y','终点X','终点Y','线宽/mm','平面长度/mm','正对非地/mm']]
summary={}
for name in ('J1A','J1B','J1共用','J2A','J2B','J2共用','J3','U1','R前','R后','U3'):
    both=[]
    for pol in 'PM':
        edges=paths[name,pol];gaps=gapinfo(edges)
        total=sum(l.length for z,a,b,l in gaps)
        maximum=max([l.length for z,a,b,l in gaps] or [0])
        assert abs(total-sum(distance(t).length for t in edges if not t.via()))<1e-6
        top=mm([e for e in edges if e.a[0]==0])
        table.append([name,pol,*contacts[name,pol],fmt(mm(edges)),fmt(top),fmt(mm(edges)-top),widths(edges),
                      via(edges),fmt(total),f"{total/mm(edges):.2%}",fmt(maximum),len(gaps)])
        for z,start,stop,l in gaps:
            gaps_table.append([name,pol,'TB'[z],fmt(start),fmt(stop),fmt(l.length),*[fmt(x)for x in (*l.coords[0],*l.coords[-1])],classify(l,z)])
        if name!='U3':
            for t in edges:
                if t.via():via_rows.append([name,pol,t.net,*via_info(t)])
                usbsegs.append([name,pol,t.trace,t.net,layer(t.a)+('→'+layer(t.b) if t.via() else ''),*xy(t.a),*xy(t.b),
                                t.width,fmt(t.mm()),fmt(distance(t).length if not t.via() else 0)])
        both.append((mm(edges),via(edges),total,maximum))
    (p,vp,gp,mp),(m,vm,gm,mmx)=both
    pairs.append([name,fmt(p),fmt(m),fmt(p-m),vp,vm,fmt(p-m+1.6*(vp-vm)),fmt(gp),fmt(gm),fmt(mp),fmt(mmx)])
    summary[name]=pairs[-1]
for j in ('J1','J2'):
    for pol in 'PM':
        prefix={"J1":"HU","J2":"HC"}[j]+pol
        u=[summary[j+d] for d in ('A','B','共用')]
        column=7 if pol=='P' else 8
        assert abs(float(u[0][column])+float(u[1][column])-float(u[2][column])-report[prefix]['reference_gap_mm'])<.0001
for name,tab in [('端点比较',pairs),('正负明细',table),('回流缺口',gaps_table),('换层回流',via_rows),('USB逐段',usbsegs)]:write(name+".csv",tab)
ungrounded=set()
for edges in paths.values():
    for e in edges:
        if e.via():continue
        for g in segments(distance(e)):
            ungrounded.add((e.net,*g.coords[0],*g.coords[-1]))
write('非地线段.csv',[["网络","起点X","起点Y","终点X","终点Y"],*sorted(ungrounded)])
print(v,'USB',*[' '.join(str(k)for k in p)for p in pairs[1:]],sep='\n')
v5=nets['V5']
power={r:v5.path('U4.1',r) for r in ('U2.20','U5.6','U7.1')}
power['共干 U2/U5']=shared(power['U2.20'],power['U5.6'])
power['共干 全部']=shared(power['共干 U2/U5'],power['U7.1'])
power_rows=[['目标或共用段','起点','终点','长度/mm','线宽/mm','过孔数','35µm线阻/mΩ','若用全长计入所经线段/mm','若用全长计阻/mΩ']]
seg_rows=[['目标或共用段','原线段索引','走线层','起点X','起点Y','终点X','终点Y','线宽/mm','有效长度/mm','原段长/mm','分段阻值/mΩ']]
for name,edges in power.items():
    ids={e.trace:e.width for e in edges if not e.via()}
    oldlength=sum(v5.byid[i].length for i in ids)
    oldres=sum(v5.byid[i].length*.01724/(.035*w)for i,w in ids.items())
    power_rows.append([name,loc(edges[0].a),loc(edges[-1].b),fmt(mm(edges)),widths(edges),via(edges),fmt(resistance(edges)),fmt(oldlength),fmt(oldres)])
    for t in edges:seg_rows.append([name,t.trace,layer(t.a)+('→'+layer(t.b)if t.via()else ''),*xy(t.a),*xy(t.b),t.width,
                                   fmt(t.mm()),fmt(v5.byid[t.trace].length if t.trace>=0 else 0),fmt(t.mohm())])
write("V5主干.csv",power_rows);write("V5逐段.csv",seg_rows)
print(v,'V5',*[' '.join(str(x)for x in p)for p in power_rows[1:]],sep='\n')
print(v,'projection, endpoints, CAM identity and connectivity checks passed')
def old_walk(request):
    """Reproduce whole-shape graph counting for the old worksheet, not for the final estimate."""
    items=[];lookup={}
    for p in s['pads']:
        if p['net']!='V5':continue
        x,y,w,h=(p[k] for k in ('x','y','w','h'))
        name=p['ref']+'.'+p['pin']
        lookup[name]=len(items)
        items.append((sh.box(x-w/2,y-h/2,x+w/2,y+h/2),p['z'],0,0,-1))
    for n,x,y,o,h in s['vias']:
        if n=='V5':items.append((sh.Point(x,y).buffer(o/2),2,0,0,-1))
    for num,(n,z,w,x,y,u,b) in enumerate(s['tracks']):
        if n!='V5':continue
        line=sh.LineString([(x,y),(u,b)])
        items.append((line.buffer(w/2),z,line.length/w/.035*.01724,line.length,num))
    tree=sh.STRtree([a[0] for a in items]);todo=[(0.,0.,lookup["U4.1"],[])];seen=set()
    while todo:
        r,length,i,ids=heapq.heappop(todo)
        if i in seen:continue
        seen.add(i)
        if i==lookup[request]:return length,r,ids
        shape,layer,*_=items[i]
        for j in tree.query(shape,predicate="intersects"):
            if j in seen:continue
            _,other,r2,dl,tag=items[j]
            if other==layer or 2 in (other,layer):
                heapq.heappush(todo,(r+r2,length+dl,int(j),ids+([tag]if tag>=0 else[])))
    raise ValueError(request)

compare=[['目标','接触图旧值/mm','线心/mm','旧值减新值/mm','旧值/mΩ','逐段/mΩ','旧法跨越的原线段索引','新法只走部分的原线段索引']]
for r in ('U2.20','U5.6','U7.1'):
    oldlength,oldres,ids=old_walk(r);edges=power[r]
    visit=Counter()
    for t in edges:
        if not t.via():visit[t.trace]+=t.mm()
    skip=[str(i)for i in visit if i not in ids]
    partial=[str(i)for i,d in visit.items()if d+1e-6<v5.byid[i].length]
    compare.append([r,fmt(oldlength),fmt(mm(edges)),fmt(oldlength-mm(edges)),fmt(oldres),fmt(resistance(edges)),
                    '/'.join(skip),'/'.join(partial)])
    assert abs((oldlength-mm(edges))-{'U2.20':14.30 if v=="C" else 13.90,'U5.6':0,'U7.1':-.70}[r])<1e-5
write('V5口径对照.csv',compare)
def station(out,label,layer,mp,mn,nominalwidth):
    # Intersection of an axis normal to both routed centre lines, measured from positive to negative.
    w=nominalwidth
    p=sh.Point(mp);m=sh.Point(mn)
    d=p.distance(m)
    unit=((m.x-p.x)/d,(m.y-p.y)/d)
    def at(i):return (p.x+i*unit[0],p.y+i*unit[1])
    length=5.
    assert 0<d<length
    line=sh.LineString([at(-length),at(length)])
    actual=[]
    for point in (p,m):
        hits=[]
        for (side,net),areas in C.named.items():
            if side!=layer:continue
            for copper in areas:
                if copper.covers(point):
                    hits.extend([(net,q) for q in segments(line.intersection(copper)) if q.distance(point)<1e-6])
        assert len(hits)==1,(label,point,hits)
        actual.append(hits[0])
    gap=actual[0][1].distance(actual[1][1])
    wp,wm=[q.length for n,q in actual]
    assert max(abs(wp-w),abs(wm-w),abs(gap-(d-w)))<.0001,(label,wp,wm,gap,d-w)
    outside=[]
    for start,stop in [(-length,0),(d,length)]:
        ray=sh.LineString([at(start),at(stop)])
        g=ray.intersection(GND[layer])
        outside.append('>4' if g.is_empty else fmt((p if stop==0 else m).distance(g)-w/2))
    opposite=sh.LineString([at(-w/2),at(d+w/2)])
    coverage=opposite.intersection(GND[1-layer]).length/opposite.length
    out.append([label,"TB"[layer],actual[0][0],actual[1][0],*mp,*mn,fmt(wp),fmt(wm),fmt(gap),*outside,f"{coverage:.1%}"])
sections=[["示例截面","层","P网络","M网络","P中心X","P中心Y","M中心X","M中心Y","P铜宽","M铜宽","边间距","P外侧同面地距","M外侧同面地距","横截面正对GND占比"]]
station(sections,"J1保护器下",1,(104.2,10.8),(102.3,10.8),.25)
station(sections,"J2保护器下",1,(112.,30.1),(112.,28.2),.25)
station(sections,"J3平行",1,(110.26,37.),(110.73,37.),.25)
station(sections,"J3绕行",1,(110.26,34.2),(113.36 if v=="C" else 113.43,34.2),.25)
station(sections,"U3近端",0,(99.14,38.),(99.56,38.),.19)
station(sections,"U1斜段",1,(97.,28.8775),(97.3425,29.22),.205)
write("实际截面.csv",sections)
print(v,'legacy shape model and actual Gerber cross-section widths verified')
