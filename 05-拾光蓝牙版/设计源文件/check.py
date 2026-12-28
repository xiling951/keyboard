"""Independent EasyEDA Standard JSON geometry + connectivity audit. No EDA required."""
from dim import *
from shapely.geometry import Point,box,LineString
from shapely.strtree import STRtree
from shapely.ops import unary_union
from collections import Counter,defaultdict
from math import dist
import json,sys,hashlib
src=BOARD/'SG12B.json' if len(sys.argv)<2 else Path(sys.argv[1])
doc=json.loads(src.read_text(encoding='utf-8-sig'))
edges=[];pins={};features=[];holes=[];vias=[];annuli=[];problems=[];lengths=Counter();masks=[[],[]];skips=0
expected=json.loads((BOARD/'routing.json').read_text())
def mm(x):return float(x)*.254
def pt(a,b):return round(mm(a)-1016,5), round(mm(b)-787.4,5)
def pairs(s):
    d=s.split();return [pt(a,b) for a,b in zip(d[::2],d[1::2])]
def dot(p,r):return Point(p).buffer(r,64)
def add(tag,n,l,g):features.append((tag,n,set(l),g))
for j,v in enumerate(doc['shape']):
    pp=v.split('#@$')
    if v.startswith('LIB~'):
        ref=next(a.split('~')[10] for a in pp[1:] if a.startswith('TEXT~P~'))
    else:ref='PCB'
    for part in pp:
        a=part.split('~');k=a[0]
        if k=='PAD':
            p=pt(*a[2:4]);x,y=p;w,h=map(mm,a[4:6]);n=a[7]
            t=ref+'.'+a[8];ls=[0,1] if a[6]=='11' else [int(a[6])-1]
            shape=box(x-w/2,y-h/2,x+w/2,y+h/2) if a[1]=='RECT' else dot(p,w/2)
            if a[1]=='RECT':
                assert dist(pairs(a[10])[0],(x-w/2,y-h/2))<.0001
            for l in ls:masks[l].append(shape.buffer(.051))
            add(t,n,ls,shape)
            if a[8]:pins[(ref,a[8],p)]=n
            hr=mm(a[9])
            if hr:
                drill=LineString(pairs(a[14])).buffer(hr,quad_segs=64) if a[14] else dot(p,hr)
                holes.append((t,drill));annuli.append((drill.distance(shape.boundary),t))
        elif k=='HOLE':
            g=dot(pt(a[1],a[2]),mm(a[3]));holes.append((ref,g));add(ref,'',[0,1],g)
        elif k=='VIA':
            p=pt(a[1],a[2]);tag='v'+str(j)
            add(tag,a[4],[0,1],dot(p,mm(a[3])/2));holes.append((tag,dot(p,mm(a[5]))))
            annuli.append((mm(a[3])/2-mm(a[5]),tag));vias.append((p,a[4]))
        elif k=='TRACK':
            ps=pairs(a[4])
            if a[2]=='10':edges.append(ps)
            if a[2] in ('1','2'):
                ln=LineString(ps);n=a[3]
                add('w'+str(j),n,[int(a[2])-1],ln.buffer(mm(a[1])/2,quad_segs=24))
                lengths[n]+=ln.length
assert edges==[[(0,0),(90,0),(90,98),(0,98),(0,0)]]
assert len([x for x in doc['shape'] if x.startswith('LIB~')])==82
for p in expected['pins']:
    if p['id']:assert pins[(p['ref'],p['id'],(p['x'],p['y']))]==p['net']
# Compare to wiring requirements separately from placement file.
nets={(r,k):n for (r,k,p),n in pins.items() if n}
def pin(ref,num,net):assert nets.get((ref,str(num)),'')==net,(ref,num,net)
for ref,names in [('U1','- - E1A E1B - E2A E2B E3A E3B V5 GND V33 - RGB_IN E4B E4A SCL SDA'),('U2','GND GND GND R0 R1 R2 R3 GND C0 C1 C2 C3 - SCL SDA V33'),('U3','GND RGB_IN GND RGB_OUT V5'),('R1','V33 SDA'),('R2','V33 SCL'),('R3','RGB_OUT DI1'),('R4','GND RGB_IN')]:
    for i,n in enumerate(names.split(),1):pin(ref,i,n.replace('-',''))
for k in range(1,17):
    r,c=divmod(k-1,4)
    ref=('E'+str(k)) if not r else 'K'+str(k-4)
    pin(ref,'1' if r else 'S1','C'+str(c))
    pin(ref,'2' if r else 'S2','SW'+str(k))
    if not r:
        for key in 'AB':pin(ref,key,ref+key)
        pin(ref,'C','GND')
    pin('D'+str(k),1,'R'+str(r));pin('D'+str(k),2,'SW'+str(k))
for i in range(1,21):
    for q,n in enumerate(['DI'+str(i+1) if i<20 else '','GND','DI'+str(i),'V5'],1):pin('L'+str(i),q,n)
    pin('C'+str(i),1,'GND');pin('C'+str(i),2,'V5')
for q,nn in enumerate([['GND','V33'],['GND','V5'],['V5','GND']],21):
    for j,n in enumerate(nn,1):pin('C'+str(q),j,n)
idx=STRtree([f[-1] for f in features]);parent=list(range(len(features)))
def find(i):
    while parent[i]!=i:
        parent[i]=parent[parent[i]];i=parent[i]
    return i
edge=box(0,0,90,98).boundary
gap=(99,'','');edgegap=99
for i,(t,n,l,g) in enumerate(features):
    assert box(0,0,W,H).contains(g),t
    edgegap=min(edgegap,g.distance(edge))
    for j in idx.query(g, predicate='dwithin',distance=.65):
        if j<=i:continue
        u,m,ls,z=features[j]
        if not (l&ls):continue
        d=g.distance(z)
        if m==n and n:
            if d<1e-6:parent[find(i)]=find(j)
        else:
            gap=min(gap,(d,t,u))
            if d<.16999:problems.append(('spacing',t,u,n,m,d))
for n in set(nets.values()):
    roots={find(i) for i,(t,v,l,g) in enumerate(features) if v==n}
    if len(roots)!=1:problems.append(('open',n,len(roots)))
    if sum(1 for m in nets.values() if m==n)<2:problems.append(('single_end',n))
holegap=min((a.distance(b),na,nb) for j,(na,a) in enumerate(holes) for nb,b in holes[j+1:])
if holegap[0]<.249:problems.append(('drill',holegap))
if edgegap<.30:problems.append(('edge',edgegap))
if min(annuli)[0]<.1499:problems.append(('ring',min(annuli)))
for x,y in FIX+LID:
    if any(g.distance(Point(x,y))<2.8 for t,n,l,g in features if t!='PCB'):problems.append(('post',x,y))
keepout=box(19,4.3,30.5,15.8)
assert all(not g.intersects(keepout) for t,n,l,g in features)
area=sum(unary_union(lst).area for lst in masks)
msg=f"""SG12B · 嘉立创 EDA 标准版源文件独立回读
文件 {src.name}　SHA256 {hashlib.sha256(src.read_bytes()).hexdigest()}
板框 90×98 mm　双层　封装 82　联网焊盘 {len(nets)}　网络 {len(lengths)}　过孔 {len(vias)}　钻孔含槽 {len(holes)}
最小异网 / 禁布间距 {gap[0]:.4f} mm {gap[1:]}　孔间最窄 {holegap[0]:.4f} mm　环宽最小 {min(annuli)[0]:.4f} mm　板边余量 {edgegap:.4f} mm
两侧焊盘面积合计保守估算 {area:.1f} mm²，按双面 {100*area/2/W/H:.2f}%、单面板框 {100*area/W/H:.2f}%。按每边外扩 0.051 mm，不扣钻孔，假设过孔盖油。以工厂核算为准。
已核对 4×4 矩阵、8 路正交信号、I²C、电平转换、20 颗串联 LED、天线预留区和固定柱。网络计算基于各层铜几何相交和跨层金属化孔。
问题 {len(problems)}　{'PASS' if not problems else 'HOLD'}
{problems[:15]}
此检查不替代嘉立创 DRC、丝印/阻焊复核、工厂 DFM、USB 用电与 BLE 实测。
"""
print(msg)
(AUDIT/'PCB回读检查.txt').write_text(msg,encoding='utf-8-sig')
assert not problems

