"""SG12L | Geometry in mm. TOP view. +Y towards typist. Back-side transform: reflect X then rotate clockwise."""
from pathlib import Path
import json, math, os
from collections import defaultdict
from shapely.geometry import box,Point,LineString,Polygon
import shapely as sh
ROOT=Path(__file__).resolve().parents[1]
CFG=json.loads((ROOT/'设计/requirements.json').read_text(encoding='utf-8'))
COMPACT=os.getenv('SG12L_VARIANT','full')=='compact'
NAME='SG12L-S' if COMPACT else 'SG12L'
OUT=ROOT/'电路'/('S' if COMPACT else 'C')
QA=ROOT/'核验'/('S' if COMPACT else 'C')
for directory in [OUT,QA]:directory.mkdir(parents=True,exist_ok=True)
keys=[(round(CFG['key_origin'][0]+CFG['center_pitch']*(i%4),3),round(CFG['key_origin'][1]+CFG['center_pitch']*(i//4),3)) for i in range(12)]
knobs=CFG['knobs']
# The through screw on the right has to clear the two downstream socket bodies.
holes=[(i,*v)for i,v in enumerate(CFG['holes'],1)]
x0=22.50 if COMPACT else 0
xr=122.40 if COMPACT else 122.80
xt=122.40 if COMPACT else 125.70
if COMPACT:
    holes=[(i,*v)for i,v in enumerate(CFG['compact']['holes'],3)]
def xy(x,y):return [round(float(x),5),round(float(y),5)]
def arc(x,y,r,a,b,N=8):
    return [xy(x+r*math.cos(math.radians(t)),y+r*math.sin(math.radians(t)))for t in [a+(b-a)*i/N for i in range(N+1)]]
def outline(left=x0,topright=xt,right=xr):
    points=arc(left+2,2,2,180,270)+arc(topright-2,2,2,270,360)
    if topright>right:points.extend([[topright,19.60],[right,22.60]])
    points+=arc(right-3,90.8,3,0,90)+arc(89.9,90.8,3,90,180)
    # 1.6 mm cutter radii. Suspend the complete 6 x 18 mm antenna over the inside edge of the L.
    points+=arc(87.70,70.40,.8,180,270)+arc(92.60,68.80,.8,90,0)
    points+=arc(92.60,51.20,.8,0,-90)+arc(86.55,51.20,.8,270,180)
    points+=arc(84.95,56.85,.8,0,90)+arc(left+2,55.65,2,90,180)
    return points
edge=outline()
slots=[] # internal mechanical milling, rounded ends
for y in [19.075,38.125]:
    slots.append([max(8.6,x0+2),y,71.3,y,1.6])
def stadium(x,y,w,h):
    r=min(w,h)/2;dx=w/2-r;dy=h/2-r
    return LineString([(x-dx,y-dy),(x+dx,y+dy)]).buffer(r,quad_segs=24) if max(dx,dy)>1e-6 else Point(x,y).buffer(r,quad_segs=24)
def profile():
    poly=Polygon(edge)
    for x,y,u,v,d in slots:poly=poly.difference(LineString([(x,y),(u,v)]).buffer(d/2,quad_segs=32))
    return poly
parts={};pads=[];bodies=[];silk=[];blocks=[];tracks=[];vias=[];rf=[]
def comp(ref,value,pkg,x,y,side=1,rot=0,body=None,desc='',dnp=False):
    assert ref not in parts and side in [0,1]and rot in (0,90,180,270),ref
    parts[ref]=dict(ref=ref,value=value,pkg=pkg,x=x,y=y,side=side,rot=rot,note=desc,dnp=dnp)
    if body:bodybox(ref,0,0,*body)
    return ref
def transform(ref,u,v,w=0,h=0):
    t=parts[ref]
    if t['side']==1:u=-u
    for k in range(t['rot']//90):u,v,w,h=-v,u,h,w
    return (*xy(t['x']+u,t['y']+v),w,h)
def bodybox(ref,dx,dy,w,h,ht):
    x,y,w,h=transform(ref,dx,dy,w,h)
    bodies.append([ref,parts[ref]['side'],*xy(x-w/2,y-h/2),*xy(x+w/2,y+h/2),ht])
def line(ref,x,y,u,v,width=.14):
    a,b,*_=transform(ref,x,y);c,d,*_=transform(ref,u,v)
    silk.append([ref,parts[ref]['side'],a,b,c,d,width])
def rectmark(ref,w,h,k=0):
    for i in (-1,1):
        for j in (-1,1):
            x,y=w*i/2,h*j/2
            line(ref,x,y,x-i*(k or w/2),y);line(ref,x,y,x,y-j*(k or h/2))
def add(ref,pin,net,u,v,w,h=None,drill=0,form='rect',plated=True):
    if drill and isinstance(drill,(list,tuple)):
        *_,a,b=transform(ref,u,v,*drill);drill=[a,b]
    x,y,w,h=transform(ref,u,v,w,h or w)
    z=parts[ref]['side']if not drill else 2
    assert plated or (drill and not net)
    p=dict(ref=ref,pin=str(pin),net=net,x=x,y=y,w=w,h=h,z=z,drill=drill,form=form,plated=plated)
    pads.append(p);return p
def sm(r,i,n,x,y,w,h):return add(r,i,n,x,y,w,h)
def th(r,i,n,x,y,w,d,rect=False):return add(r,i,n,x,y,w,drill=d,form='rect'if rect else 'oval')
def np(r,x,y,d):return add(r,'','',x,y,d,drill=d,form='oval',plated=False)
def padshape(p):
    x,y,w,h=[p[i]for i in ['x','y','w','h']]
    return box(x-w/2,y-h/2,x+w/2,y+h/2)if p['form']=='rect'else stadium(x,y,w,h)
def drillshape(p):
    if not p['drill']:return None
    d=p['drill']
    return stadium(p['x'],p['y'],*(d if isinstance(d,list)else [d,d]))
def chip(r,value,x,y,n1,n2,z=1,rot=0,pkg='0603',dnp=False,note=''):
    # Centre-to-pad, pad sizes, body width, depth, maximum height.
    a,w,h,bw,bh,bt={'0402':(.50,.56,.56,1.05,.56,.58),'0603':(.83,.89,.95,1.7,.9,.92),'0805':(.96,1.08,1.34,2.12,1.36,1.4),'1206':(1.50,1.2,1.85,3.4,1.8,1.8),'1210':(1.5,1.26,2.72,3.43,2.7,2.7),'SOD323':(1.25,.91,1.0,2.65,1.35,1.1)}[pkg]
    comp(r,value,pkg,x,y,z,rot,(bw,bh,bt),note,dnp)
    sm(r,1,n1,-a,0,w,h);sm(r,2,n2,a,0,w,h)
    if pkg=='SOD323':
        line(r,-1.98,-.76,-1.98,.76,.22);line(r,-1.98,.76,-1.25,.76)
    return r
def cap(i,v,x,y,rail='V33',z=1,rot=0,pkg='0603'):
    chip('C'+str(i),v,x,y,rail,'GND',z,rot,pkg)
def res(i,v,x,y,n1,n2,z=1,rot=0,pkg='0603',**k):
    chip('R'+str(i),v,x,y,n1,n2,z,rot,pkg,**k)
def sot(r,val,x,y,z,rot,pins):
    assert len(pins)in(5,6)
    comp(r,val,'SOT23-'+str(len(pins)),x,y,z,rot,(2.84,3.06,1.45))
    for i,n in enumerate(pins):
        dx,dy=(-1.31,i-1)if i<3 else (1.31,1-(i-3)*(2 if len(pins)==5 else 1))
        sm(r,i+1,n,dx,dy*.95,1.09,.57)
    line(r,-1.75,-1.55,-1.28,-1.55,.21)
def two_rows(r,val,pkg,x,y,z,rot,a,pitch,w,h,body,pins):
    comp(r,val,pkg,x,y,z,rot,body)
    half=len(pins)//2
    for i,net in enumerate(pins):
        u,v=(-a,i)if i<half else(a,len(pins)-1-i)
        sm(r,i+1,net,u,(v-(half-1)/2)*pitch,w,h)
    y1=-(half-1)*pitch/2-h/2-.31
    line(r,-a-w/2,y1,-a,y1,.16)
def stm(x,y,pins):
    assert len(pins)==48
    r=comp('U1','STM32F072CBT6','LQFP48-7x7-P0.5',x,y,1,180,(9.18,9.18,1.6))
    for i,n in enumerate(pins):
        k=(i%12-5.5)*.5
        u,v,w,h=[(-4.25,k,1.5,.28),(k,4.25,.28,1.5),(4.25,-k,1.5,.28),(-k,-4.25,.28,1.5)][i//12]
        sm(r,i+1,n,u,v,w,h)
    line(r,-4.75,-3.18,-4.0,-3.18,.2)
    for j in (-1,1):
        for k in (-1,1):line(r,3.38*j,3.06*k,3.06*j,3.38*k)
def c3(x,y):
    r=comp('U3','ESP32-C3-WROOM-02-N4','ESP32-C3-WROOM-02',x,y,1,270,(18,20,3.35))
    nets=['V33','C3_EN','BLE_RX','BLE_TX','','','C3_IO8','C3_BOOT','GND','','C3_RX0','C3_TX0','C3_DM','C3_DP','','C3_IO2','','']
    for i,n in enumerate(nets):
        u,k=(-8.75,i)if i<9 else(8.75,17-i)
        sm(r,i+1,n,u,-2.9+k*1.5,1.5,.9)
    for u in [-1.10,0,1.10]:
        for v in [-1.10,0,1.10]:sm(r,19,'GND',.96+u,3.30+v,.70,.70)
    rf.append([x-10,y-9,x-4,y+9])
    rectmark(r,18.3,20.3,1.5)
def typec(r,x,y,rot,n,vbus,cc1,cc2):
    # Datum is projected board edge. HRO TYPE-C-31-M-12, drawing 2022.
    comp(r,'TYPE-C-31-M-12','USB-C-HRO-16',x,y,1,rot)
    bodybox(r,0,-(6.29-1.06)/2,8.98,7.35,3.40)
    pins=[('A1B12','GND'),('A4B9',vbus),('B8',''),('A5',cc1),('B7',n+'M'),('A6',n+'P'),('A7',n+'M'),('B6',n+'P'),('A8',''),('B5',cc2),('A9B4',vbus),('A12B1','GND')]
    for (k,net),u in zip(pins,[-3.2,-2.4,-1.75,-1.25,-.75,-.25,.25,.75,1.25,1.75,2.4,3.2]):
        sm(r,k,net,u,-6.86,.6 if abs(u)>2 else .30,1.14)
    for i,j in enumerate([-1,1]):
        np(r,j*2.89,-5.79,.60)
        for k,(v,h)in enumerate([(-6.29,1.7),(-2.11,1.40)]):
            add(r,'SH'+str(1+i*2+k),'GND',4.325*j,v,1.24,h+.57,[.65,h+.05],'oval')
        line(r,j*4.96,-3.72,j*4.96,-4.85)
def typea(x,y):
    r=comp('J3','USB-A-F-90','AF-13.1-90',x,y,1,270)
    bodybox(r,0,-4.85,13.34,13.70,7.1)
    for i,(u,net)in enumerate([(-3.5,'PORT5'),(-1,'HAM'),(1,'HAP'),(3.5,'GND')]):
        th(r,i+1,net,u,-10.05,1.63,.90,i==0)
    for i,j in enumerate([-1,1]):
        th(r,'SH'+str(i+1),'GND',6.55*j,-7.45,3.12,2.30)
        line(r,j*6.8,-5.5,j*6.8,-.5)
def ec11(i,x,y):
    r=comp('E'+str(i),'EC11E15244G1','EC11-Vertical-SW',x,y,0,0,(11.8,12,24.8))
    for pin,n,u in [('A',r+'A',-2.5),('C','GND',0),('B',r+'B',2.5)]:th(r,pin,n,u,7.5,1.85,1.05,pin=='A')
    th(r,'D','COL'+str(i-1),-2.5,-7,1.85,1.05);th(r,'E','SW'+str(i+12),2.5,-7,1.85,1.05)
    for k,j in enumerate([-1,1]):add(r,'MP'+str(k+1),'GND',j*5.5,0,2.18,4.43,[1.55,3.80],'oval')
    rectmark(r,12.2,12.15,1.5)
def mx(i,x,y):
    r=comp('K'+str(i),'MX hotswap CPG151101S11-2','CPG151101S11',x,y,1,0)
    bodybox(r,2.56,5.08,8.30,4.25,2.20);bodybox(r,-3.79,2.54,6.88,4.22,2.20)
    bodybox(r,-.05,3.83,2.27,4.36,2.20)
    for u,v,d in [(0,0,4.0),(-5.08,0,1.75),(5.08,0,1.75),(-3.81,2.54,3),(2.54,5.08,3)]:np(r,u,v,d)
    sm(r,1,'COL'+str((i-1)%4),-7.085,2.54,2.55,2.50)
    sm(r,2,'SW'+str(i),5.842,5.08,2.55,2.50)
    for u,v in [(-7,-7),(-7,7),(7,7),(7,-7)]:
        silk.append([r,0,x+u,y+v,x+u*.76,y+v,.14]);silk.append([r,0,x+u,y+v,x+u,y+v*.76,.14])
def led(i,x,y,z,rot,din,dout):
    r=comp('L'+str(i),'WS2812B-2020-V6','WS2812B-2020-V6',x,y,z,rot,(2.14,2.14,.95))
    for p,(net,u,v) in enumerate([(dout,.915,.55),('GND',.915,-.55),(din,-.915,-.55),('V5',-.915,.55)],1):
        sm(r,p,net,u,v,.7,.7)
    line(r,.62,1.20,1.38,1.20,.17);line(r,1.38,1.2,1.38,.91,.17)
def test(r,value,x,y,z,nets,pitch=1.27,rot=0):
    comp(r,value,'LAND-'+str(len(nets))+'x'+str(pitch),x,y,z,rot)
    for k,n in enumerate(nets):sm(r,k+1,n,(k-(len(nets)-1)/2)*pitch,0,min(pitch-.32,1.5),1.52)
    u=-(len(nets)-1)*pitch/2
    line(r,u-.31,-1.08,u+.31,-1.08,.22)
def tp(r,n,x,y,z=1):
    comp(r,n,'TEST-1',x,y,z)
    add(r,1,n,0,0,1,form='oval')
def bynet():
    nets=defaultdict(list)
    for p in pads:
        if p['net']:nets[p['net']].append(p)
    return nets
def tr(n,z,w,pts):
    for (x,y),(u,v)in zip(pts,pts[1:]):
        if abs(x-u)+abs(y-v)>1e-5:tracks.append([n,z,w,*xy(x,y),*xy(u,v)])
def via(n,x,y):vias.append([n,*xy(x,y),.60,.30])
def scene():
    return dict(name=NAME,variant='compact' if COMPACT else 'full',edge=edge,slots=slots,rf=rf,parts=parts,pads=pads,bodies=bodies,silk=silk,tracks=tracks,vias=vias,holes=holes)
def save(path,layout=None):path.write_text(json.dumps(layout or scene(),ensure_ascii=False,indent=None,separators=(',',':')),encoding='utf-8')

