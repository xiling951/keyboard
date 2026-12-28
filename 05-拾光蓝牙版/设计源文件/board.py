"""SG12B USB/BLE. EasyEDA Standard 6.5.51.
All xy from the TOP; 0 = F.Cu, 1 = B.Cu. Internal routing grid 1/7 mm.
Requires Python 3.11, numpy and shapely>=2.0.
"""
from dim import *
import csv, math, heapq, itertools, json, numpy as np, shapely as sh
from collections import defaultdict
from shapely.geometry import Point, LineString, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
pins=[]; bynet=defaultdict(list); footprints={}; legend=[]
traces=[]; vias=[]; zones=[]
def pair(x,y):return (round(x,4),round(y,4))
def fp(ref,val,x,y,bottom=False):footprints[ref]=(val,x,y,bottom)
def pad(ref,num,net,x,y,w,h=None,d=None,layers=(0,1),rect=False):
    val,ox,oy,back=footprints[ref]
    x,y=pair(ox+x,oy+y)
    h=h or w
    shape=box(x-w/2,y-h/2,x+w/2,y+h/2) if rect else Point(x,y).buffer(w/2,32)
    p=dict(ref=ref,id=str(num),net=net,x=x,y=y,w=w,h=h,drill=d,layers=layers,rect=rect)
    pins.append(p)
    if net:bynet[net].append(p)
    zones.append((net,layers,shape, 'pad' if net else 'keepout',ref+'.'+str(num)))
def marking(x1,y1,x2,y2,bottom=False):
    legend.append([int(bottom),pair(x1,y1),pair(x2,y2)])
for i,(x,y) in enumerate(FIX+LID,1):
    fp('H'+str(i),'M2',x,y);pad('H'+str(i),'','',0,0,2.4,d=2.4)
    zones.append(('',(0,1),Point(x,y).buffer(3,32),'support','H'+str(i)))
# Pin coordinates as viewed from the front, USB-C on the left.
# 1..9 from TX to IO7, 10..18 from 5V to IO8.
def sm(ref,num,net,x,y,w,h):
    pad(ref,num,net,x,y,w,h,rect=True,layers=(int(footprints[ref][3]),))
def chip(ref,val,x,y,n1,n2,b=False,wide=False,vertical=False):
    fp(ref,val,x,y,b);a=.95 if wide else .83;w=1.1 if wide else .87;h=1.25 if wide else .95
    for i,net in enumerate([n1,n2]):
        if vertical:sm(ref,i+1,net,0,a*(2*i-1),h,w)
        else:sm(ref,i+1,net,a*(2*i-1),0,w,h)
fp('U1','ESP32-S3-SuperMini',11.75,10.2)
for i,n in enumerate(['','','E1A','E1B','','E2A','E2B','E3A','E3B']):
    pad('U1',i+1,n,(i-4)*2.54,7.62,1.75,d=1,rect=i==0)
for i,n in enumerate(['V5','GND','V33','','RGB_IN','E4B','E4A','SCL','SDA']):
    pad('U1',10+i,n,(i-4)*2.54,-7.62,1.75,d=1)
zones.append(('',(0,1),box(19,4.3,30.5,15.8),'RF','ANT'))
for y in (1.16,19.24):marking(.5,y,23.45,y)
marking(23.45,1.16,23.45,19.24)
fp('U2','PCF8574T_SO16W',51,10)
for k,n in enumerate(['GND','GND','GND','R0','R1','R2','R3','GND']):
    sm('U2',k+1,n,-4.65,(k-3.5)*1.27,2,.65)
for k,n in enumerate(['V33','SDA','SCL','','C3','C2','C1','C0']):
    sm('U2',16-k,n,4.65,(k-3.5)*1.27,2,.65)
chip('R1','4K7_0603',59,4.1,'V33','SDA')
chip('R2','4K7_0603',59,6.2,'V33','SCL')
chip('C21','100n_0603',55.3,2.65,'GND','V33')
fp('U3','SN74AHCT1G125DBVR',37.5,11)
for i,n in enumerate(['GND','RGB_IN','GND']):sm('U3',i+1,n,-1.30,(i-1)*.95,1.1,.60)
sm('U3',4,'RGB_OUT',1.30,.95,1.1,.60)
sm('U3',5,'V5',1.30,-.95,1.1,.60)
chip('C22','100n_0603',38,8.05,'GND','V5')
chip('R3','330R_0603',41,14,'RGB_OUT','DI1')
chip('C23','4u7_0805',4.6,6.8,'V5','GND',wide=True)
chip('R4','10K_0603',32.85,11,'GND','RGB_IN',vertical=True)
# WS2812B-2020-V6: pin 1 DOUT lower right when viewed from LED side.
spots=[(x,y+5.08) for y in Y[1:] for x in X]+[(x,39.6) for x in X]+[(3.9,43),(86.1,43),(86.1,76),(3.9,76)]
for i,(x,y) in enumerate(spots,1):
    b=i>16
    ref='L'+str(i);fp(ref,'WS2812B-2020-V6',x,y,b)
    for p,(n,dx,dy) in enumerate([(f'DI{i+1}' if i<20 else '',.915,.55),('GND',.915,-.55),('DI'+str(i),-.915,-.55),('V5',-.915,.55)],1):
        sm(ref,p,n,-dx if b else dx,dy,.70,.70)
    # Keep the LED bypass on its own face.
    loc=x+(-2.85 if not b or x>45 else 2.85)
    chip('C'+str(i),'100n_0603',loc,y+(.8 if 13<=i<=16 else 0),'GND','V5',b or i<=16,vertical=True)
    marking(x-.55,y-1.25,x+.55,y-1.25,b)
    mark=1 if not b else -1
    marking(x+mark*.68,y+1.23,x+mark*1.35,y+1.23,b)
    marking(x+mark*1.35,y+1.23,x+mark*1.35,y+1.51,b)

for r,y in enumerate(Y):
    for c,x in enumerate(X):
        i=4*r+c+1
        ref='E'+str(c+1) if r==0 else 'K'+str(i-4)
        col='C'+str(c); row='R'+str(r); local='SW'+str(i)
        if r==0:
            fp(ref,'EC11E_SW',x,y)
            for k,delta in zip('ACB',[2.5,0,-2.5]):
                pad(ref,k,'GND' if k=='C' else ref+k,delta,-7.5,2,d=1,rect=k=='A')
            pad(ref,'S1',col,-2.5,7,2,d=1)
            pad(ref,'S2',local,2.5,7,2,d=1)
            for d in (-5.6,5.6):pad(ref,'MP','',d,0,2,3.4,(1.5,2.8),rect=True)
            for d in [-5.65,5.65]:marking(x-6,d+y,x+6,d+y)
        else:
            fp(ref,'MX_Kailh_Hotswap',x,y,True)
            for a,b,hole in [(0,0,4),(-5.08,0,1.75),(5.08,0,1.75),(-3.81,-2.54,3),(2.54,-5.08,3)]:
                pad(ref,'','',a,b,hole,d=hole)
            pad(ref,1,col,-7.085,-2.54,2.55,2.5,layers=(1,),rect=True)
            pad(ref,2,local,5.842,-5.08,2.55,2.5,layers=(1,),rect=True)
            for dx in [-7.1,7.1]:
                for dy in [-7.1,7.1]:
                    marking(x+dx,y+dy,x+dx,y+dy*.70)
                    marking(x+dx,y+dy,x+dx*.70,y+dy)
        diode='D'+str(i); dx=x+(1 if r==0 else 4.25);dy=y+(10.25 if r==0 else 5.0)
        fp(diode,'1N4148W_SOD123',dx,dy,True)
        for k,offset,n in [(1,-1.65,row),(2,1.65,local)]:
            pad(diode,k,n,offset,0,1.4,1.3,layers=(1,),rect=True)
        for h in (-.95,.95):marking(dx-2.65,dy+h,dx+2.3,dy+h,True)
        for delta in (2.65,2.85):marking(dx-delta,dy-.95,dx-delta,dy+.95,True)
S=7; VIA=.60
def width(n):return .32 if n in ("V5","GND") else .20
NX=round(W*S)+1; NY=round(H*S)+1
def grid(n):
    mask=np.zeros((3,NY,NX),bool)
    mask[:,:5,:]=1;mask[:,-5:,:]=1;mask[:,:,:5]=1;mask[:,:,-5:]=1
    for net,ls,shape,kind,_ in zones:
        if net==n and kind=='track':continue
        x,y,X,Y=shape.bounds
        i=max(0,int((x-1)*S));j=max(0,int((y-1)*S));ii=min(NX,int((X+1)*S)+2);jj=min(NY,int((Y+1)*S)+2)
        xs,ys=np.arange(i,ii)[None,:]/S,np.arange(j,jj)[:,None]/S
        if net!=n:
            hit=sh.intersects_xy(shape.buffer((.223 if kind=='pad' else .203)+width(n)/2,quad_segs=8),xs,ys)
            for layer in ls:mask[layer,j:jj,i:ii]|=hit
        mask[2,j:jj,i:ii]|=sh.intersects_xy(shape.buffer(.552 if kind!='via' else .62),xs,ys)
    return mask
def coord(p): return (round(p['x']*S),round(p['y']*S))
def route(start,goal,mask):

    sx,sy=coord(start);tx,ty=coord(goal)
    options=[(1,0,10),(0,1,10),(-1,0,10),(0,-1,10),(1,1,14),(1,-1,14),(-1,1,14),(-1,-1,14)]
    queue=[];dist={};prev={}
    def put(x,y,l,d,parent):
        key=(x,y,l)
        if dist.get(key,10**9)<=d:return
        dist[key]=d;prev[key]=parent
        a,b=abs(x-tx),abs(y-ty)
        h=11*max(a,b)+4*min(a,b)+int(l not in goal['layers'])*960
        heapq.heappush(queue,(d+h,-d,key))
    for z in start['layers']:put(sx,sy,z,0,None)
    while queue:
        _,d,key=heapq.heappop(queue);d=-d
        if dist[key]!=d:continue
        x,y,l=key
        if x==tx and y==ty and l in goal['layers']:
            path=[]
            while key!=None:path.append(key);key=prev[key]
            return path[::-1]
        last=prev[key]
        for dx,dy,cost in options:
            a,b=x+dx,y+dy
            if not mask[l,b,a]:
                bend=9 if last and (x-last[0],y-last[1])!=(dx,dy) else 0
                put(a,b,l,d+cost+bend,key)
        if not mask[2,y,x] and not mask[1-l,y,x]:put(x,y,1-l,d+960,key)
    raise RuntimeError((start,goal))
def connect(n,p,mask):
    points=[p[0]]
    for k in range(1,len(p)-1):
        a,b,c=p[k-1:k+2]
        if any(2*b[i]!=a[i]+c[i] for i in range(3)):points.append(b)
    points.append(p[-1])
    paths=defaultdict(list)
    for a,b in zip(points,points[1:]):
        x,y,z=a;u,v,l=b
        start=(x/S,y/S);end=(u/S,v/S)
        if z!=l:
            vias.append((n,start))
            zones.append((n,(0,1),Point(start).buffer(VIA/2,32),'via','via'))
            mask[2,y-5:y+6,x-5:x+6]=True
        else:
            traces.append((n,l,start,end))
            paths[l].append(LineString([start,end]))
    for l,ll in paths.items():
        zones.append((n,(l,),unary_union(ll).buffer(width(n)/2,quad_segs=12),'track','track'))
def attempt(order):
    baseorder=['E4A']+['SW%d'%i for i in range(1,17)]+['V33','RGB_OUT','RGB_IN','SDA','SCL','V5','GND']+['E%d%s'%(i,p) for i in range(1,5) for p in 'AB']+['DI%d'%i for i in range(1,21)]+['C0','C1','C2','C3','R0','R1','R2','R3']
    if not order:order.extend(dict.fromkeys(baseorder))
    assert set(order)==set(bynet)
    for net in order:
        nodes=bynet[net].copy()
        done=[nodes.pop(0)];mask=grid(net)
        while nodes:
            dist,a,b=min(((math.dist(coord(a),coord(b)),a,b) for a in done for b in nodes),key=lambda k:k[0])
            try:path=route(a,b,mask)
            except RuntimeError:
                print('Blocked',a['ref'],a['id'],b['ref'],b['id'],flush=True);return net
            connect(net,path,mask);nodes.remove(b);done.append(b)
        print(net,len(traces),len(vias),flush=True)
if __name__=='__main__':
    default= len(zones)
    order=[]
    for j in range(4):
        del zones[default:];traces.clear();vias.clear()
        missed=attempt(order)
        if not missed: break
        print('REORDER', missed,flush=True)
        old=order.index(missed);order.remove(missed);order.insert(max(old//2-2,0),missed)
    else:raise RuntimeError(missed)
    print(order,flush=True)
    (BOARD/'routing.json').write_text(json.dumps(dict(traces=traces,vias=vias,pins=pins,legend=legend,footprints=footprints),indent=1),encoding='utf8')


