"""Native eprj3 symbols and schematic sheets, keyed to the PCB Unique ID.
Coordinates specified here are top-left down. Every SCH_PAGE geometry record is converted to yAxisDirection=up.
"""
from footprints import *
import sys,collections,hashlib,math
def uid(*key):
    b=json.dumps([NAME,*key],ensure_ascii=False,separators=(',',':')).encode()
    return hashlib.sha256(b).hexdigest()[:16]
def js(q):return json.dumps(q,ensure_ascii=False,separators=(',',':'))
def family(r):return r.rstrip('0123456789')
def number(r):return int(r[len(family(r)):])
def seq(prefix,a,b):return [prefix+str(i)for i in range(a,b+1)]
# Physical pin numbers, not net aliases.
NAMES={
 'U1':'VBAT PC13 PC14 PC15 PF0 PF1 NRST VSSA VDDA PA0 PA1 PA2 PA3 PA4 PA5 PA6 PA7 PB0 PB1 PB2 PB10 PB11 VSS VDD PB12 PB13 PB14 PB15 PA8 PA9 PA10 PA11/DM PA12/DP PA13/DIO VSS VDDIO2 PA14/CLK PA15 PB3 PB4 PB5 PB6 PB7 BOOT0 PB8 PB9 VSS VDD',
 'U2':'GND XO XI DM4 DP4 DM3 DP3 DM2 DP2 DM1 DP1 GND VDD33 LED3/SCL DMU DPU RST/CDP NC PSELF V5 VDD33 LED4/SDA LED1 LED2 PWREN# OVCUR# NC GND',
 'U3':'3V3 EN IO4/RX1 IO5/TX1 IO6 IO7 IO8 IO9 GND IO10 RXD0 TXD0 IO18/DM IO19/DP IO3 IO2 IO1 IO0 GND/EP',
 'U4':'OUT GND FLAG# EN# ISET IN',
 'U5':'OUT GND FLAG# EN# ISET IN',
 'U6':'IN IN CHG EN FAULT# SINK# POL# REF CC1 GND CC2 OUT EP',
 'U7':'VIN GND EN NC VOUT','U8':'OE# A GND Y VCC','Q1':'G S D',
 'TP1':'3V3 DIO CLK NRST GND','TP2':'3V3 BOOT0',
 'TP4':'GND RXD0 TXD0 EN IO9 3V3','TP5':'FAULT#',
 'J3':'VBUS D- D+ GND SH1 SH2','J4':'5V DO GND','J5':'K1 K5 K9 COL','J6':'GND 5V DIN DOUT',
 'TVS':'IO1 GND IO2 IO2 VBUS IO1','L':'DO GND DI VDD','E':'A COM B SW-A SW-B TAB1 TAB2',
 'Y':'IN CASE OUT CASE','R':'1 2','C':'1 2','K':'1 2','D':'K A'}
PINNAMES={'A1B12':'GND','A4B9':'VBUS','B8':'SBU2','A5':'CC1','B7':'D-','A6':'D+','A7':'D-','B6':'D+','A8':'SBU1','B5':'CC2','A9B4':'VBUS','A12B1':'GND'}
# Logical groupings. Coordinates of each pin are owned by the same model as the visible symbol.
SIDES={
 'U1':('1 24 36 48 9 8 23 35 47 7 44 34 37 5 6 2 3 4 14 15 16 18 29 38','32 33 30 31 17 10 11 12 13 40 41 42 43 19 20 21 22 25 26 27 28 45 46 39'),
 'U2':('20 21 13 19 17 15 16 2 3 1 12 28 18 27','10 11 8 9 6 7 4 5 25 26 23 24 14 22'),
 'U3':('1 2 16 7 8 11 12 13 14 19','3 4 5 6 10 15 17 18 9'),
 'U4':('6 4 2','1 3 5'),'U5':('6 4 2','1 3 5'),
 'U6':('1 2 4 3 8 10 13','12 9 11 5 6 7'),
 'U7':('1 3 2','5 4'),'U8':('5 1 2','4 3'),'Q1':('1','3 2'),
 'E':('D E MP1 MP2','A C B'),'L':('4 3','1 2'),'TVS':('1 2 3','6 5 4'),
 'TP4':('1 2 3','6 5 4'),'TP1':('1 2 3','5 4'),
 'J1':('A1B12 A4B9 A5 A6 A7 A8 SH1 SH2','A12B1 A9B4 B5 B6 B7 B8 SH3 SH4'),
 'J3':('1 2 3 4','SH1 SH2'),'J4':('1 2 3',''),'J5':('1 2 3 4',''),'J6':('1 2 3 4',''),
 'TP2':('1','2'),'TP5':('1',''),'Y':('1 2','3 4')}
SIDES['J2']=SIDES['J1']
SIDES['Q2']=SIDES['Q1']
NAMES['Q2']=NAMES['Q1']
NAMES['U9']='NC A GND Y VCC'
SIDES['U9']=('5 2 3','4 1')
NAVY='#203B57';TEAL='#00675E';SKY='#1D5768';PALE='#BCCCD4';ORANGE='#8B3B12'
def shape(r,nums):
    fam=family(r)
    if fam in ['K','C','R','D']:
        order=['2','1']if fam=='D'else['1','2']
        return dict(x=10,y=6,small=True,pins={k:((i*2-1)*20,0,str(k))for i,k in enumerate(order)})
    if fam=='H':return dict(x=18,y=12,small=False,pins={})
    left,right=SIDES.get(r,SIDES.get(fam,(None,None)))
    left=left.split();right=right.split()
    assert sorted(left+right)==sorted(nums),(r,left,right,nums)
    names=NAMES.get(r,NAMES.get(fam,'')).split()
    if names:assert len(names)==len(nums),(r,names,nums)
    bynum=dict(zip(nums,names)) if names else {k:PINNAMES.get(k,k)for k in nums}
    if fam=='E':bynum={'A':'A','B':'B','C':'COM','D':'SW-A','E':'SW-B','MP1':'TAB1','MP2':'TAB2'}
    w=85 if r in ['U1','U2','U3']else 65 if r in ['U6','J1','J2']else 45 if fam in ['U','E','TVS','TP','J']else 35
    h=(max(len(left),len(right))-1)*10+15
    pp={}
    for side,bank in [(-1,left),(1,right)]:
        for i,k in enumerate(bank):pp[k]=(side*(w+15),(2*i+1-len(bank))*10,bynum[k])
    return dict(x=w,y=h,small=False,pins=pp)
def txt(x,y,size,angle=0,align='CENTER_MIDDLE',color=NAVY,bold=False):
    return dict(x=x,y=-y if y!=None else None,yAxisDirection='up',rotation=angle,color=color,fontFamily=None,fontSize=size,fontWeight=bold,italic=False,underline=False,strikeout=False,fillColor=None,align=align,locked=False)
def attr(d,host,key,value,x=None,y=None,size=7.5,align='CENTER_MIDDLE',color=NAVY,vis=False,part=None,bold=False):
    obj={**txt(x,y,size,align=align,color=color,bold=bold),'parentId':host,'key':key,'value':value,'keyVisible':False,'valueVisible':vis,'zIndex':len(d.items)}
    if part is not None:obj.update(partId=part)
    return d.put('ATTR',obj)
def note(d,x,y,t,size=9,align='LEFT_MIDDLE',color=NAVY,bold=False,part=None):
    data=dict(**txt(x,y,size,align=align,color=color,bold=bold),zIndex=len(d.items),value=t)
    if part:data.update(partId=part)
    d.put('TEXT',data)
def style(col,width):
    return dict(strokeColor=col,strokeStyle='SOLID',strokeWidth=width,fillColor=None,fillStyle='NONE')
def poly(d,pts,col=NAVY,w=1,part=None,closed=False):
    obj=dict(locked=False,zIndex=len(d.items),yAxisDirection='up',points=[dict(x=x,y=-y)for x,y in pts],closed=closed,**style(col,w))
    if part:obj.update(partId=part)
    d.put('POLY',obj)
def rect(d,x0,y0,x1,y1,color=PALE,w=.8,part=None):
    obj=dict(dotX1=x0,dotY1=-y0,dotX2=x1,dotY2=-y1,radiusX=0,radiusY=0,yAxisDirection='up',rotation=0,zIndex=len(d.items),locked=False,**style(color,w))
    if part:obj.update(partId=part)
    d.put('RECT',obj)
def symbol(ref,it,sym,plist,Doc,unconnected):
    nums=list(dict.fromkeys(str(p['pin'])for p in plist if p['plated']))
    s=shape(ref,nums)
    F=family(ref);a,b=s['x'],s['y']
    title=(it['value'] if F in ['J','U','TP','Q']else('SG12L-'+F+'-'+it['pkg']))
    d=Doc('SYMBOL',sym,dict(title=title,tags=['SG12L'],description=it['pkg'],docType=2,source=''),dict(originX=0,originY=0))
    part=uid(sym,'part')
    d.put('PART',dict(title='',BBOX=[-a,-b,a,b]),part)
    def ln(*pts,width=1.25):poly(d,pts,SKY,width,part)
    if F=='R':rect(d,-10,-4,10,4,SKY,1.15,part)
    elif F=='C':
        for u in [-1,1]:
            ln((10*u,0),(2*u,0));ln((2*u,-7),(2*u,7),width=1.8)
    elif F=='K':
        ln((-10,0),(-6,0),(6,-6));ln((6,0),(10,0))
        for x in (-6,6):ln((x-1,0),(x+1,0),width=2.1)
    elif F=='D':
        ln((-10,0),(-5,0));ln((-5,-6),(5,0),(-5,6),(-5,-6))
        ln((5,-6),(5,6),width=1.6);ln((5,0),(10,0))
    elif F=='H':
        rect(d,-a,-b,a,b,SKY,1,part);note(d,0,0,'M2',7,'CENTER_MIDDLE',SKY,part=part)
    else:
        rect(d,-a,-b,a,b,SKY,1.1,part)
        if F=='L':ln((-4,-3),(4,0),(-4,3),(-4,-3));ln((4,-4),(4,4))
    for k,(x,y,nm)in s['pins'].items():
        ll=10 if s['small']else 15
        p=uid(sym,'lead',k)
        d.put('PIN',dict(partId=part,locked=False,zIndex=len(d.items),yAxisDirection='up',display=True,x=x,y=-y,length=ll,rotation=0 if x<0 else 180,color=SKY,pinShape='NONE'),p)
        for key,val in [('Pin Name',nm),('Pin Number',k),('Pin Type','Undefined')]:
            attr(d,p,key,val,align='LEFT_BOTTOM'if x<0 else'RIGHT_BOTTOM',size=7,part=part)
        if k in unconnected:attr(d,p,'NO_CONNECT','yes',part=part)
        # Native graphic text keeps the title and numbers at a consistent pitch on all clients.
        if not s['small']:
            sgn=1 if x<0 else -1
            note(d,x+(ll+4)*sgn,y,nm,7,'LEFT_MIDDLE'if x<0 else'RIGHT_MIDDLE',NAVY,part=part)
            note(d,x+sgn*(ll/2),y-5.3,k,5.5,'CENTER_MIDDLE',SKY,part=part)
    attr(d,part,'Name',title,part=part)
    attr(d,part,'Designator',F+'?',part=part)
    d.spec=s
    return d
def build(work,s,ids,lib,profile,board,Doc,stamp):
    name=NAME+'-SYS'
    schematic=uid('schematic')
    profile['schematics'][schematic]=dict(uuid=schematic,name=name,board=board,source='',version=str(stamp),updateTime=stamp)
    parts=s['parts'];pins=defaultdict(dict)
    for p in s['pads']:
        if p['plated']:pins[p['ref']][p['pin']]=p['net']
    pages=[];placed=set();contacts=set();paths=[]
    import stackup
    rev='G4' if stackup.FOUR else CFG['revision']
    class Sheet:
        def __init__(self,num,slug,title,sub):
            self.title=f'{num:02d}-{slug}'
            self.file=work/'sch'/name/(self.title+'.esch2')
            self.id=uid('page',num)
            self.doc=d=Doc('SCH_PAGE',self.id,dict(title=self.title,schematic=schematic,source='',zIndex=num),dict(originX=0,originY=0))
            profile['sheets'][self.id]=dict(uuid=self.id,title=self.title,schematic_uuid=schematic,zIndex=num,source='',version=str(stamp),updateTime=stamp)
            self.use={};self.segments=[];pages.append(self)
            rect(d,10,10,1510,950,NAVY,1.6)
            note(d,45,47,f'{num:02d}',24,'LEFT_MIDDLE',TEAL,True)
            note(d,110,48,title,17,'LEFT_MIDDLE',NAVY,True)
            note(d,1475,49,NAME+'   /   '+rev+'    •    SCHEMATIC     '+str(num)+' / 8',10,'RIGHT_MIDDLE',TEAL,True)
            note(d,110,77,sub,9,'LEFT_MIDDLE',SKY)
            poly(d,[(40,101),(1480,101)],TEAL,1.6)
            poly(d,[(40,900),(1480,900)],PALE,1.0)
            note(d,43,923,'SG12L     12 KEYS   /   4 DIALS     ·     USB 2.0 + BLE HID     ·     '+('COMPACT + LEFT HARNESS' if COMPACT else 'ONE-PIECE PCB'),8.5,'LEFT_MIDDLE',SKY,True)
            note(d,1476,923,'同名网络跨页相连     •     尺寸以 PCB 文件为准     •     工程审查稿',8.5,'RIGHT_MIDDLE',NAVY)
        def section(self,x,y,w,t):
            note(self.doc,x,y,t,10,'LEFT_MIDDLE',TEAL,True)
            poly(self.doc,[(x,y+15),(x+w,y+15)],PALE,.8)
        def label(self,x,y,t,size=8.4,color=SKY):note(self.doc,x,y,t,size,'LEFT_MIDDLE',color)
        def wire(self,x,y,end,net,align):
            assert net and abs(end-x)>=15
            lo,hi=sorted((x,end))
            for y0,l,h,n in self.segments:
                if y==y0:assert max(l,lo)-min(h,hi)>=20,(self.title,y,lo,hi,net,l,h,n)
            self.segments.append((y,lo,hi,net))
            d=self.doc;wid=d.put('WIRE',dict(zIndex=len(d.items),yAxisDirection='up'))
            d.put('LINE',dict(lineGroup=wid,startX=x,startY=-y,endX=end,endY=-y,yAxisDirection='up',**style(TEAL,1.0)))
            attr(d,wid,'Relevance','[]')
            if align==0:l,a=(x+end)/2,'CENTER_BOTTOM'
            elif align<0:l,a=x-4,'RIGHT_BOTTOM'
            else:l,a=x+4,'LEFT_BOTTOM'
            attr(d,wid,'NET',net,l,y-1.2,7.2,a,TEAL,True)
        def put(self,r,x,y,skip=(),legend=None):
            x,y=round(x/10)*10,round(y/10)*10
            assert r in parts and r not in placed,(r,self.title)
            placed.add(r)
            desc=parts[r];d=self.doc
            pkg,sym,dev=ids[r]
            self.use.update(dict.fromkeys([pkg,sym,dev]))
            spec=lib[sym].spec
            attrmap={'Footprints':'[]','Devices':'[]','DeviceName':js(dict(uuid=dev,name=desc['value'],source='')),'FootprintName':js(dict(uuid=pkg,name=desc['pkg'],source='')),'pinClass':{},'differentialPairClass':{},'Symbols':'[]'}
            cid=uid('schcomp',r)
            d.put('COMPONENT',dict(partId=uid(sym,'part'),x=x,y=-y,rotation=0,isMirror=False,attrs=attrmap,zIndex=len(d.items),yAxisDirection='up'),cid)
            for k,v in [('Symbol',sym),('Device',dev),('Unique ID',uid('uid',r)),('Footprint',pkg),('Reuse Block',''),('Group ID',''),('Channel ID','$1I1')]:
                attr(d,cid,k,v)
            val=legend or desc['value']
            if not legend and family(r)=='K':val='MX'
            if not legend and family(r)=='L':val='2020 V6'
            small=spec['small']
            attr(d,cid,'Designator',r,x,y-spec['y']-(12 if small else 13),8 if small else 9,'CENTER_MIDDLE',NAVY,True,bold=True)
            attr(d,cid,'Name',val,x,y+spec['y']+(12 if small else 13),7 if small else 7.8,'CENTER_MIDDLE',ORANGE,family(r)!='H')
            assert set(spec['pins'])==set(pins[r]),r
            ends={}
            for k,(dx,dy,_)in spec['pins'].items():
                n=pins[r][k]
                if not n:
                    continue
                assert (r,k)not in contacts
                contacts.add((r,k))
                px=x+dx;py=y+dy
                ends[k]=(px,py,n)
                if k not in skip:
                    sign=-1 if dx<0 else 1
                    stub=30 if family(r)=='C'and 25<=number(r)<=31 else 50 if small else 60
                    self.wire(px,py,px+sign*stub,n,sign)
            return ends
        def grid(self,refs,x,y,ncols,dx=192,dy=90):
            for i,r in enumerate(refs):self.put(r,x+dx*(i%ncols),y+dy*(i//ncols))
        def pair(self,r,t,x,y,delta=120):
            v=self.put(r,x-delta/2,y,['2'])
            u=self.put(t,x+delta/2,y,['2'])
            a,b,n=v['2'];c,f,m=u['2']
            assert b==f and n==m
            self.wire(a,b,c,n,0)
        def save(self):
            self.file.parent.mkdir(exist_ok=True,parents=True)
            self.file.write_text(''.join(lib[p].txt()for p in self.use)+self.doc.txt(),encoding='utf8',newline='\n')
            paths.append(self.file)

    p=Sheet(1,'Controller','主控与扫描接口','STM32F072CBT6  •  48 MHz HSI48  /  USB FS  /  USART1  /  SPI1  /  SWD')
    p.section(50,138,430,'01A     控制器与引脚分配')
    p.put('U1',255,493)
    p.label(52,815,'PA11 和 PA12 接 U2 端口 1，USB 时钟使用 CRS。')
    p.label(52,845,'PA9 发送至蓝牙端 RX，PA10 接收蓝牙端 TX。')
    p.section(535,138,425,'01B     数字与模拟电源去耦')
    p.grid(seq('C',1,7),635,221,2,210,82)
    p.section(535,550,425,'01C     复位与启动模式')
    p.grid(['R1','R2','C8'],635,636,2,210,94)
    p.label(537,807,'BOOT0 默认低。首次 DFU 短接 TP2 后上电。')
    p.label(537,836,'拔掉启动跳线再复位。保留 SWD 作为救援。')
    p.section(1015,138,440,'01D     下载与调试焊盘')
    p.put('TP1',1230,248)
    p.put('TP2',1230,388)
    p.section(1015,492,440,'01E     列上拉   /   COL2ROW')
    p.grid(seq('R',25,28),1115,565,2,220,97)
    p.label(1015,760,'PB4 至 PB7 读列，PA0 至 PA3 依次拉低。')
    p.label(1015,791,'D1 至 D16 的阴极横杠朝向 ROW。')
    p.label(1015,822,'TP1 的 V33 为电压参考。主板只从 J1 取电。',8.4,ORANGE)

    p=Sheet(2,'Host-Hub','主机入口与板载 USB 集线器','J1 上行数据及供电  /  CH334U 四路 USB 2.0  /  无外接集线器')
    p.section(45,138,440,'02A     USB-C 主机端   /   UFP')
    p.put('J1',265,304)
    p.grid(['R9','R10'],150,485,2,220)
    p.put('TVS1',265,631)
    p.label(47,747,'CC1 和 CC2 分别以 5.1 kΩ 接地。')
    p.label(47,778,'USBLC6 的 VBUS 引脚接外部原始电源。')
    p.label(47,809,'输入软启动、电流限制见第 3 页。')
    p.section(550,138,414,'02B     CH334U   /   总线供电')
    p.put('U2',750,398)
    p.put('Y1',750,693)
    p.label(552,804,'PSELF 接地。PWREN# 与 OVCUR# 为组控。')
    p.label(552,835,'H33 是 Hub 内部稳压输出，与 V33 分开。')
    p.section(1020,138,445,'02C     去耦与控制线')
    p.grid(['C9','C10','C11','C12','R3','R4'],1120,210,2,220,70)
    p.section(1020,420,445,'02D     过流信号滤波   /   仅延迟告警上报')
    p.put('Q2',1120,530)
    p.put('U9',1370,530)
    p.grid(['R33','R34','C34','C35'],1120,650,2,220,70)
    p.label(1025,790,'P1 键盘  /  P2 蓝牙模组 ROM  /  P3 USB-A  /  P4 USB-C')
    p.label(1025,829,'U5 限流独立生效，两端口共享 PORT5 供电额度。',8.5,ORANGE)

    p=Sheet(3,'Power','输入保护与稳压','VBUS → U4 → V5  /  V5 → U7 → V33  /  V5 → U5 → PORT5')
    p.section(45,140,425,'03A     5 V 输入限流')
    p.put('U4',255,247)
    p.grid(['C16','R11'],145,393,2,214)
    p.put('TP5',250,503)
    p.label(49,611,'CH217A 低有效使能，R11 设定限流。')
    p.label(49,647,'120 kΩ 对应约 500 mA 典型限流。')
    p.label(49,683,'这不是 USB 持续输出电流保证。',8.5,ORANGE)
    p.section(544,140,417,'03B     延迟接通')
    p.put('Q1',755,252)
    p.grid(['R12','C17','R31','R32'],640,393,2,220,95)
    p.label(545,593,'R12 与 C17 控制栅压。R32 泄放栅电荷。')
    p.label(545,628,'R31 将 EN# 上拉，Q1 导通后开启 U4。')
    p.label(545,663,'C17 对地，避免输入突然掉电拉低 EN# 至负压。')
    p.section(1025,140,435,'03C     3.3 V 逻辑电源')
    p.put('U7',1240,247)
    p.grid(['C23','C24'],1130,392,2,212)
    p.section(1025,515,435,'03D     外部端口组控与过流反馈')
    p.put('U5',1240,627)
    p.grid(['R13','C18'],1130,768,2,212)
    p.label(1030,849,'C19、C20、C32、C33 接 PORT5，见第 4 页。')

    p=Sheet(4,'Expansion','下行 USB-A 与 USB-C','双口低功耗 USB 2.0 外设  /  J2 只在识别到受电设备后开启 TYPE5')
    p.section(45,138,430,'04A     J2   /   Type-C 下行')
    p.put('J2',260,307)
    p.put('TVS2',260,510)
    p.grid(['C21','C22'],150,661,2,211)
    p.label(47,764,'C22 位于冷插座 VBUS 输出端。')
    p.label(47,799,'SBU 悬空，外壳焊脚接板地。')
    p.section(540,138,440,'04B     CC 识别与 VBUS 开关')
    p.put('U6',760,300)
    p.put('R14',760,483)
    p.grid(['C19','C20','C32','C33'],650,580,2,220,78)
    p.label(546,736,'CHG 置低，按 USB 默认电流档工作。')
    p.label(546,770,'REF 使用 100 kΩ，0.5% 或更高精度。')
    p.label(546,805,'选型需核实 5 V 偏压后的有效电容。',8.5,ORANGE)
    p.section(1038,138,423,'04C     J3   /   Type-A 下行')
    p.put('J3',1250,269)
    p.put('TVS3',1250,456)
    p.label(1040,605,'P3 和 P4 共享 U5 的限流额度及过流反馈。')
    p.label(1040,641,'仅用于低功耗数据外设。请勿作为充电器使用。',8.4,ORANGE)
    p.label(1040,677,'只有主机连接时 Hub 才能交换 USB 数据。')

    p=Sheet(5,'Bluetooth','蓝牙 HID 与在线下载','U3 以 UART 接收主控报告  /  USB P2 仅用于蓝牙固件维护  /  BLE 无线传输需要外接 5 V 电源')
    p.section(45,138,420,'05A     ESP32-C3-WROOM-02')
    p.put('U3',255,326)
    p.grid(['C13','C14','C36','C37'],150,529,2,210,80)
    p.label(48,686,'IO4 是通信接收端，IO5 是通信发送端。')
    p.label(48,720,'模组 19 号接地焊盘由 9 个独立焊区组成。')
    p.label(48,754,'天线朝 L 形内侧，装配后请复测射频距离。')
    p.section(542,138,416,'05B     启动脚与使能延时')
    p.grid(['R5','C15','R6','R7','R8'],645,211,2,211,88)
    p.section(542,515,416,'05C     Hub P2   /   ROM 下载')
    p.grid(['R29','R30'],645,604,2,211)
    p.label(550,703,'IO18 为 D−，IO19 为 D+。')
    p.label(550,737,'应用固件启动后释放 USB Serial / JTAG。')
    p.section(1025,138,435,'05D     TP4   /   3.3 V 串口救援')
    p.put('TP4',1245,261)
    p.label(1032,424,'1    GND            2    RXD0           3    TXD0',9)
    p.label(1032,462,'4    EN                5    IO9              6    V33',9)
    p.label(1032,533,'先短接 1、5 脚，再将 4 脚短暂接地。')
    p.label(1032,567,'释放 EN，等待 0.5 秒后释放 IO9。')
    p.label(1032,601,'烧录完成后，保持 IO9 悬空再复位。')
    p.label(1032,675,'TP4 第 6 脚仅测量，禁止接 USB 转串口电源。',8.3,ORANGE)

    p=Sheet(6,'Key-Matrix','热插拔键盘与单向隔离','从使用者正面看  /  K1 在左上  /  行距与列距均为 19.05 mm  /  编码器按压占第 4 行')
    for j in range(4):
        p.section(45+j*368,143,320,'COL'+str(j)+'     ·     PB'+str(4+j))
        for i in range(3):
            k=4*i+j+1;cx=204+j*368;cy=249+147*i
            if COMPACT and j==0:
                p.label(cx-122,cy-7,'J5   /   K'+str(k),9,NAVY)
                p.put('D'+str(k),cx+60,cy)
            else:p.pair('K'+str(k),'D'+str(k),cx,cy)
    p.section(45,653,1410,'06B     装配说明')
    if COMPACT:
        p.put('J5',210,782);p.put('J6',570,782)
        p.label(815,730,'左列 K1、K5、K9 单独固持，分别接到 J5 的 SW1、SW5、SW9。')
        p.label(815,768,'三个轴座另一端共接 J5 的 COL0。隔离二极管仍装在主板。')
        p.label(815,806,'J6 向左列灯珠送电及串行数据，经过 L9、L5、L1 后回到 DI13。')
    else:
        p.label(47,715,'每个热插拔轴座接一只独立二极管，正向由列至行。')
        p.label(47,753,'本页 12 个主键和第 7 页 4 个编码器按压组成 4 × 4 矩阵。')
        p.label(47,791,'定位板与轴座方向按结构文件和装配图统一，焊接方向以二极管横杠标记为准。')
        p.label(47,829,'灯光地址不等于矩阵下标，完整数据顺序见第 8 页。')

    p=Sheet(7,'Dials','四只带按压的旋转编码器','EC11E15244G1  /  每圈 30 个定位点与 15 个脉冲  /  A、B 为旋转相位  /  D、E 为按压触点')
    for j in range(4):
        x=204+j*368
        p.section(x-154,144,308,'E'+str(j+1)+'    /    '+['左上','右上','中部','下部'][j])
        p.put('E'+str(j+1),x,274)
        p.put('D'+str(j+13),x,410)
        p.put('R'+str(17+j*2),x,512)
        p.put('R'+str(18+j*2),x,607)
    p.section(45,693,1410,'07B     相位上拉与接点电流')
    p.label(48,756,'PB8 为 E1、E2 的四路上拉供电，PB9 为 E3、E4 供电。每只 2.4 kΩ 电阻提供约 1.37 mA 标称接点电流。')
    p.label(48,794,'USB 挂起时断开相位上拉，恢复后重新采样初态。按压消抖与旋转正交解码分开处理。')
    p.label(48,832,'首件应检查每个定位点只触发一次，以及同时按下多个按键时的识别情况。')

    p=Sheet(8,'Lighting','全键 RGB、旋钮灯与扩展','V5 供电的 WS2812B-2020-V6  /  每个符号按实际数据链排列  /  J4 为可选扩展焊点')
    p.section(45,134,1410,'08A     数据缓冲与电源旁路')
    p.put('U8',175,216)
    p.grid(['R15','R16'],399,201,1,150,66)
    p.grid(seq('C',25,31),574,217,7,138,75)
    p.section(45,305,1410,'08B     数据顺序   /   从左向右，逐行向下')
    order=[4,3,2,6,7,8,12,11,10,9,5,1]+list(range(13,25))
    for i,k in enumerate(order):
        x=154+(i%6)*241;y=393+(i//6)*104
        r='L'+str(k)
        if r in parts:p.put(r,x,y)
        else:
            p.label(x-51,y-9,r+'  /  J6',9,NAVY)
            p.label(x-51,y+13,'左列手焊',8,ORANGE)
    p.put('J4',177,838)
    p.label(395,801,'串口与键盘数据共用主控任务调度。灯效限亮应以整机电流预算为准，扩展灯带也计入总负载。')
    p.label(395,832,'J4   1 = V5     2 = PIX_EXT     3 = GND       外接灯带请从 DIN 端接入。')
    p.label(395,864,'安装孔')
    p.grid([k for k in parts if family(k)=='H'],540,865,9,107,70)

    assert len(pages)==8
    assert placed==set(parts),(set(parts)-placed,placed-set(parts))
    assert contacts=={(p['ref'],p['pin'])for p in s['pads']if p['net']}
    for page in pages:page.save()
    return paths

