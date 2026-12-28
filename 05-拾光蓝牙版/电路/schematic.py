"""Rebuild the SG12B single-sheet EasyEDA Std reference from the released pad map."""
import csv,json,re,itertools
from collections import Counter,defaultdict
from pathlib import Path

D=Path(__file__).resolve().parent
route=json.loads((D/'routing.json').read_text('utf-8-sig'))
pads=list(csv.DictReader((D/'SG12B-pad.csv').read_text('utf-8-sig').splitlines()))
def key(ref,pin,net,x,y):
    return ref,str(pin),str(net),round(float(x),4),round(float(y),4)
rows=Counter(key(z['Ref'],z['Pin'],z['Net'],z['X mm'],z['Y mm']) for z in pads)
orig=Counter(key(z['ref'],z['id'],z['net'],z['x'],z['y']) for z in route['pins'])
if rows != orig:
    raise ValueError((rows-orig,orig-rows))
parts=defaultdict(dict)
for z in pads:
    ref,pin,net=z['Ref'],z['Pin'],z['Net']
    assert z['Package']==route['footprints'][ref][0]
    if pin:
        parts[ref][pin]=net
assert len(parts)==82
assert set(x[0] for x in route['traces'])=={r['Net'] for r in pads if r['Net']}
W,H=2260,1660
INK='#163448';BLUE='#135499';MUTE='#486578';WIRE='#007658';PWR='#A14224';BORDER='#91ACBC'
SNOW='#F5FAFC';AMBER='#9D4B1D';TINT='#E5F2F2'
shapes=[];ids=itertools.count(310000);seen=set()
def gid(): return 'gge'+str(next(ids))
def rec(*values): return '~'.join(map(str,values))
def pt(*coords): return ' '.join(map(str,coords))
def rect(t,x,y,w,h,fill='none',stroke=BORDER,thick=1):
    t.append(rec('R',x,y,'','',w,h,stroke,thick,0,fill,gid(),0))
def line(t,*xy,color=INK,width=1.5,fill='none'):
    t.append(rec('PL',pt(*xy),color,width,0,fill,gid(),0))
def circle(t,x,y,r,fill='none'):
    t.append(rec('C',x,y,r,INK,1.5,0,fill,gid(),0))
def txt(t,x,y,s,sz=10,col=INK,weight='',anchor='start',kind='L',show=1):
    t.append(rec('T',kind,x,y,0,col,'',str(sz)+'pt',weight,'','','comment',s,show,anchor,gid(),0,''))
def w(*points):
    shapes.append(rec('W',pt(*points),WIRE,1.5,0,'none',gid(),0))
def n(x,y,net,anchor='start',dx=3,dy=4):
    assert net
    c=PWR if net in ('V5','V33','GND') else BLUE
    shapes.append(rec('N',x,y,0,c,net,gid(),anchor,x+dx,y+dy,'','10pt',0))
def nc(x,y):
    shapes.append(rec('O',x,y,gid(),f'M{x-4},{y-4} L{x+4},{y+4} M{x-4},{y+4} L{x+4},{y-4}',PWR,0))
def label(x,y,net,sign,length=30):
    if net:
        a=x+sign*length;w(x,y,a,y)
        n(a,y,net,'start' if sign>0 else 'end',4*sign)
    else:nc(x,y)
def pin(t,ref,k,x,y,orient='l',name='',length=20,show_n=True):
    k=str(k);net=parts[ref][k]
    dx,dy,angle={'l':(1,0,180),'r':(-1,0,0),'u':(0,1,90),'d':(0,-1,270)}[orient]
    a=x+dx*length;b=y+dy*length
    path=f'M {x} {y} '+(f'h {length*dx}' if dx else f'v {length*dy}')
    anchor='start' if dx>0 else 'end' if dx<0 else 'middle'
    t.append('^^'.join([rec('P','show',0,k,x,y,angle,gid(),0),rec(x,y),rec(path,INK),
        rec(int(bool(name)),a+5*dx,b+4,0,name or k,anchor,'','9pt'),
        rec(int(show_n),x+dx*length//2,y-4 if dx else y+5,0,k,'middle','','7pt'),
        rec(0,a-3*dx,b-3*dy),rec(0,f'M {a} {b} L {a} {b}')]))
    return net
def lib(ref,x,y,val,ax,ay,bx,by,size=9,align='middle',valign=None):
    assert ref not in seen;seen.add(ref)
    pre=ref[0];pkg=route['footprints'][ref][0]
    sep=chr(96)
    prop=sep.join(['package',pkg,'nameAlias','Value','Value',val,'spicePre',pre,'spiceSymbolName',pkg,''])
    t=[rec('LIB',x,y,prop,'',0,gid(),'','',0,'','yes','yes','','','')]
    txt(t,bx,by,val,size,MUTE,'',valign or align,'N')
    txt(t,ax,ay,ref,10,BLUE,'bold',align,'P')
    return t
def done(t): shapes.append('#@$'.join(t))
def band(x,y,width,title):
    rect(shapes,x,y,width,37,TINT,'#B9D3D6')
    txt(shapes,x+16,y+25,title,13,INK,'bold')
def note(x,y,s,size=10,col=MUTE,where='start'):
    txt(shapes,x,y,s,size,col,'',where)
def ic(ref,x,y,half,left,right,title):
    h=25*(max(len(left),len(right))-1)
    t=lib(ref,x,y+h//2,title,x-half,y-38,x-half+43,y-38,10,'start')
    rect(t,x-half,y-16,2*half,h+32,SNOW,INK,1.4)
    for side,sgn,bank in [('l',-1,left),('r',1,right)]:
        px=x+sgn*(half+25)
        for j,(k,name) in enumerate(bank):
            py=y+25*j
            net=pin(t,ref,k,px,py,side,name,25)
            label(px,py,net,sgn)
    done(t)
def rc(ref,x,y,a,b,side=0):
    cap=ref[0]=='C'
    vals={'4K7_0603':'4.7 kΩ','10K_0603':'10 kΩ','330R_0603':'330 Ω','4u7_0805':'4.7 µF','100n_0603':'100 nF'}
    val=vals[route['footprints'][ref][0]]
    if not side: t=lib(ref,x,y,val,x-36,y-17,x+3,y-17,9,'start')
    else:t=lib(ref,x,y,val,x-35,y+21,x+3,y+21,9,'start')
    if cap:
        for s in [-1,1]:line(t,x+4*s,y-10,x+4*s,y+10,width=2)
        length=36
    else:
        rect(t,x-20,y-7,40,14,'none',INK,1.5);length=20
    for s,k in [(-1,a),(1,b)]:
        net=pin(t,ref,k,x+40*s,y,'l' if s<0 else 'r','',length,False)
        if not side:label(x+40*s,y,net,s,55)
    done(t)
def diode(num,x,y):
    ref='D'+str(num)
    t=lib(ref,x,y,'1N4148W',x,y-16,x,y+24)
    pin(t,ref,2,x-35,y,'l','',25)
    out=pin(t,ref,1,x+35,y,'r','',25)
    line(t,x-10,y-10,x-10,y+10,x+10,y,x-10,y-10,fill=INK)
    line(t,x+10,y-11,x+10,y+11,width=2.0)
    label(x+35,y,out,1,25);done(t)

rect(shapes,10,10,W-20,H-20,'none',INK,2)
txt(shapes,42,54,'拾光  /  SG12B',23,INK,'bold')
txt(shapes,367,52,'蓝牙与 USB 宏键盘    ·    连接原理图',17,BLUE,'bold')
note(2220,42,'SG12B   /   REV B      •      12 MX     +     4 EC11     +     20 RGB        /        01  /  01',12,INK,'end')
note(2220,68,'同名网络相连     ·     红叉为未连接端     ·     数字与字母为 PCB 焊盘编号',10,MUTE,'end')
line(shapes,35,83,2225,83,color=BORDER,width=1)
band(35,100,505,'01     主控  /  USB-C 与蓝牙')
band(560,100,505,'02     矩阵端口  /  0x20')
band(1085,100,470,'03     上拉与电源旁路')
band(1575,100,650,'04     RGB 逻辑电平转换')
ic('U1',285,205,105,list(enumerate(['NC','NC','IO1','IO2','NC','IO4','IO5','IO6','IO7'],1)),list(enumerate(['5V','GND','3V3','NC','IO12','IO11','IO10','IO9','IO8'],10)),'ESP32-S3 SuperMini')
ic('U2',815,205,95,list(enumerate(['A0','A1','A2','P0','P1','P2','P3','VSS'],1)),list(zip(range(16,8,-1),['VDD','SDA','SCL','INT','P7','P6','P5','P4'])),'PCF8574T')
ic('U3',1900,205,100,[(1,'/OE'),(2,'A'),(3,'GND')],[(5,'VCC'),(4,'Y')],'SN74AHCT1G125DBVR')
note(58,454,'U1 采用 FH4R2 版。USB-C 与 3.3 V 稳压位于开发板上。')
note(583,416,'行 P0–P3 逐行拉低，列 P4–P7 读取。')
note(583,454,'地址脚接地，I²C 使用 100 kHz 轮询。')
for j,(r,a,b) in enumerate([('R1',1,2),('R2',1,2),('C21',2,1),('C22',2,1),('C23',1,2)]):
    rc(r,1320,190+j*58,a,b)
rc('R4',1900,330,1,2);rc('R3',1900,395,1,2)
note(1610,454,'R4 在主控复位时下拉输入。R3 串接灯链的首颗 DI。')

band(35,485,2190,'05     4 × 4 按压矩阵    /    第一行是旋钮按压，其余三行是 MX 键轴。二极管 1 脚为阴极，接行线。')
for col in range(4):
    offset=550*col
    x=200+offset;y=640;ref=f'E{col+1}'
    t=lib(ref,x,y,'EC11 + SW',47+offset,566,47+offset,583,9,'start')
    rect(t,x-65,y-50,130,100,SNOW,INK,1.4)
    for k,dy in [('A',-30),('C',0),('B',30)]:
        net=pin(t,ref,k,x-90,y+dy,'l',k,25,False)
        label(x-90,y+dy,net,-1,20)
    for k,dy in [('S1',-30),('S2',30)]:
        net=pin(t,ref,k,x+90,y+dy,'r',k,25,False)
        if k=='S1':label(x+90,y+dy,net,1,25)
    for dx in [-20,20]:
        pin(t,ref,'MP',x+dx,y-70,'u','',20,False);nc(x+dx,y-70)
        txt(t,x+dx,y-56,'MP',7,MUTE,'','middle')
    circle(t,x-15,y,19);line(t,x-15,y,x-4,y-11,width=2)
    circle(t,x+28,y-17,3);circle(t,x+28,y+17,3)
    line(t,x+28,y+14,x+17,y-11)
    line(t,x+28,y-20,x+28,y-30,x+40,y-30)
    line(t,x+28,y+20,x+28,y+30,x+40,y+30)
    done(t)
    for row in range(4):
        i=4*row+col+1;yy=670 if not row else 685+row*85
        if row:
            sw='K'+str(i-4)
            t=lib(sw,x,yy,'MX',x,yy-24,x,yy+22)
            net=pin(t,sw,1,x-40,yy,'l','',25)
            pin(t,sw,2,x+40,yy,'r','',25)
            label(x-40,yy,net,-1,55)
            circle(t,x-15,yy,3);circle(t,x+15,yy,3)
            line(t,x-12,yy-1,x+12,yy-14,width=2)
            done(t)
        x0=x+(40 if row else 90);x1=420+offset
        w(x0,yy,x1-35,yy);n(x1-65,yy,f'SW{i}','end',-3,-5)
        diode(i,x1,yy)
    if col<3:line(shapes,570+offset,543,570+offset,970,color=BORDER,width=.7)
    note(510+offset,564,'COL   '+str(col),10,BLUE,'end')
line(shapes,45,718,2215,718,color=BORDER,width=.7)
band(35,990,2190,'06     WS2812B-2020-V6    /    L1–12 键灯     ·     L13–16 旋钮灯     ·     L17–20 底灯     /    每颗并联 100 nF')
for i in range(1,21):
    row,col=divmod(i-1,5)
    x=250+440*col;y=1110+137*row
    ref=f'L{i}';t=lib(ref,x,y,'2020-V6',x-55,y-36,x-7,y-36,9,'start')
    rect(t,x-55,y-27,110,54,SNOW,INK,1.4)
    for k,sgn,dy,name in [(3,-1,-15,'DI'),(1,1,-15,'DO'),(4,-1,15,'VDD'),(2,1,15,'GND')]:
        net=pin(t,ref,k,x+sgn*80,y+dy,'l' if sgn<0 else 'r',name,25)
        if dy>0:
            a=x+sgn*125
            w(x+sgn*80,y+dy,a,y+dy,a,y+55,x+40*sgn,y+55)
            n(a,y+dy,net,'end' if sgn<0 else 'start',sgn*4,4)
        elif k==3 and not col:label(x-80,y+dy,net,-1,70)
        elif k==1 and col==4:label(x+80,y+dy,net,1,70)
        elif k==1:
            w(x+80,y+dy,x+360,y+dy)
            n(x+220,y+dy,net,'middle',0,-6)
    done(t);rc('C'+str(i),x,y+55,2,1,1)
line(shapes,35,1615,2225,1615,color=BORDER,width=1)
note(42,1639,'V5 = USB 5 V       /       V33 = 3.3 V       /       MP = 机械固定端，未接网       /       C1–C22 与电阻为 0603，C23 为 0805',10,INK)
note(2218,1639,'成品 Hub 为外部 USB 配件，未接入本板裸铜网络。',10,MUTE,'end')
assert seen==set(parts)
sheet={'head':{'docType':'1','editorVersion':'6.5.51','newgId':True,'c_para':{'Prefix Start':'1'},'c_spiceCmd':None,'hasIdFlag':True},
       'canvas':'CA~3000~2000~#FFFFFF~yes~#CCCCCC~5~3000~2000~line~5~pixel~5~0~0',
       'shape':shapes,'BBox':{'x':9,'y':9,'width':W-18,'height':H-18},'colors':{}}
doc={'editorVersion':'6.5.51','docType':'5','title':'SG12B 拾光蓝牙键盘','description':'按 PCB 引脚还原的单页连接原理图','colors':{},
     'schematics':[{'uuid':'5cd59e75559a93094e806500829fea03','docType':'1','title':'SG12B 电气连接','description':'拾光 B','dataStr':sheet}]}
for fname,data in [('SG12B-SCH.json',doc),('SG12B-Sheet.json',sheet)]:
    (D/fname).write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
print('SG12B',Counter(x.split('~')[0] for x in shapes))
