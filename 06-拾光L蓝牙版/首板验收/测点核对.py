"""Generate a locator from both layout.json inputs, checking coordinates and pin functions."""
from pathlib import Path
import json, csv
home=Path(__file__).resolve().parent
wanted={
    'C16':['VBUS','GND'],'C19':['PORT5','GND'],'C22':['TYPE5','GND'],
    'C11':['V5','GND'],'C21':['PORT5','GND'],'C25':['V5','GND'],
    'C12':['V5','GND'],'C10':['H33','GND'],'C13':['V33','GND'],
    'TP1':['V33','SWDIO','SWCLK','NRST','GND'],'TP2':['V33','BOOT'],
    'TP4':['GND','C3_RX0','C3_TX0','C3_EN','C3_BOOT','V33'],'TP5':['SYS_FAULT']}
allpads=[];rows=[['版本','测点','网络','安装面','顶视X/mm','顶视Y/mm','焊盘宽/mm','焊盘高/mm']]
for v in 'CS':
    board=json.loads((home.parent/'电路'/v/'layout.json').read_text('utf8'))
    assert board['stamp']['text'].endswith(' C5')
    data={}
    for ref,fields in wanted.items():
        for i,n in enumerate(fields,1):
            matches=[p for p in board['pads']if p['ref']==ref and p['pin']==str(i)]
            assert len(matches)==1
            p=matches[0]
            assert p['net']==n
            assert p['z']==int(ref not in ('C16','C19','C22','C21'))
            data[ref+'.'+str(i)]=p
            rows.append([v,ref+'.'+str(i),n,'背面'if p['z']else '顶面',p['x'],p['y'],p['w'],p['h']])
    allpads.append(data)
assert allpads[0]==allpads[1]
def side(ref):
    a,b=data[ref+'.1'],data[ref+'.2']
    if a['x']==b['x']:return '上测下地' if a['y']<b['y'] else '下测上地'
    assert a['y']==b['y']
    return '右测左地' if ((a['x']>b['x']) ^ bool(a['z'])) else '左测右地'
assert side('C12')==side('C13')=='右测左地'
assert side('C11')==side('C25')=='左测右地'and side('C21')=='上测下地'
for ref in ('TP1','TP2','TP4'):
    pads=[data[ref+'.'+str(i)] for i in range(1,len(wanted[ref])+1)]
    assert all(p['x']>q['x'] and p['y']==q['y'] for p,q in zip(pads,pads[1:]))
with (home/'实物测点.csv').open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
green='#0e6656';ink='#133e36';gold='#ffcc77';red='#b64027';gray='#536c65'
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1480" height="1510" viewBox="0 0 1480 1510">',
     '<style>text{font-family:"Microsoft YaHei",sans-serif}</style>']
def txt(x,y,s,size=20,c=ink,middle='start',weight=500):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{middle}" fill="{c}">{s}</text>')
def line(x,y,u,v,col=gray,w=2):
    svg.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{col}" stroke-width="{w}"/>')
def box(x,y,w,h,c,r=4):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{r}"/>')
box(0,0,1480,1510,'#f4f3ed',0);box(0,0,1480,126,ink,0)
txt(48,56,'拾光 L12  /  首板测点',37,'white','start',700);txt(48,98,'C / S 两版、R5 / G4 共用。J1 朝上，沿竖轴左右翻板看背面。只标测点，按实物丝印再次确认。',21,'#d0eadd')
for i,(c,label)in enumerate([(gold,'测量端'),('#d1eee4','GND'),('#ff9c8c','启动 / 信号')]):
    box(901+167*i,44,20,20,c);txt(931+167*i,62,label,18,'white')
for z in (0,1):
    left=40+709*z
    box(left,151,690,798,'white',18)
    txt(left+25,199,'背面 · 面向器件，左右已翻转' if z else '顶面 · 面向按键',24,ink,'start',700)
    base=241
    def x(a):return left+88+10.12*((125-a) if z else (a-75))
    def y(b):return base+b*10.12
    box(left+43,base,604,668,green,12)
    box(x(103.25)-42,base-9,84,32,'#e4e8e3')
    txt(x(103.25),base+14,'J1 ↑',18,ink,'middle',700)
    for r,p in data.items():
        if p['z']!=z:continue
        xx=x(p['x']);yy=y(p['y'])
        w=p['w']*10.12;h=p['h']*10.12
        col='#d1eee4' if p['net']=='GND' else gold if p['net'] in ('VBUS','V5','PORT5','V33','H33','TYPE5') else '#ff9c8c'
        box(xx-w/2,yy-h/2,w,h,col,2)
        if r.startswith('TP') and r!='TP5.1':txt(xx,yy+4,p['pin'],11,ink,'middle',700)
    if z==0:
        txt(x(99.85),y(8.37)+44,'C16.1  VBUS',22,'white','middle',700)
        txt(x(99.85),y(8.37)+71,side('C16'),18,'#d1eee4','middle')
        txt(x(121.52)-35,y(28.1),'C21.1  U6 输入    '+side('C21'),20,'white','end')
        txt(x(119.14)-37,y(31.66)+7,'C22.1  TYPE5    '+side('C22'),20,'white','end')
        txt(x(119.65)-35,y(39.2)+6,'C19.1  PORT5    '+side('C19'),20,'white','end')
        txt(left+72,y(50),'电容编号以 PCB 位号为准。',21,'white')
        txt(left+72,y(54),'C16、C19、C21、C22 的第 2 脚均为地。',19,'#d1eee4')
        txt(left+72,y(58),'U4、U5 后的电压须分别测量。',19,'#d1eee4')
    else:
        txt(x(99.32)+22,y(10.28)+6,'TP5.1  故障输出',17,'white')
        line(x(104.65),y(15.43)-7,x(104.65),y(12.8),gold,1.5)
        txt(x(104.65)-6,y(12.4),'C11.1',16,'white','end')
        txt(x(81.93)+5,y(16.9),'C25.1',16,'white','middle')
        txt(x(106.94)-30,y(16.36)+6,'C12.1  V5',18,'white','end')
        txt(x(102.6)+26,y(17.02)+6,'C10.1  H33',18,'white')
        txt(left+81,y(23.6),'C12、C13 '+side('C12')+'，C10、C11、C25 '+side('C10'),18,'#d1eee4')
        txt(left+81,y(30.2),'TP1   1 电压参考  ·  2 数据  ·  3 时钟  ·  4 复位  ·  5 地',18,'white')
        txt(left+81,y(34.1),'TP2   1 本板 V33  ·  2 BOOT',18,'white')
        txt(x(84)-52,y(40.1)+6,'TP1   SWD',18,'white','end')
        txt(x(81.6)-27,y(42.65)+7,'TP2   DFU',18,'white','end')
        txt(x(94.8)+29,y(48.69)+7,'C13.1   V33',19,'white')
        txt(left+81,y(55),'TP4   1 地  ·  2 RX0  ·  3 TX0  ·  4 EN  ·  5 IO9  ·  6 V33',18,'white')
        txt(left+81,y(58.8),'下载时只操作 1、4、5 脚，严禁跨接 5 和 6。',18,'#d1eee4')
        txt(x(112.1)+64,y(62.7)+6,'TP4   C3',18,'white')
def detail(z,x0,y0,scale,ybase,caption,desc,refs):
    left=40+709*z;cx=left+345
    box(left,966,690,372,'white',18)
    txt(left+26,1003,caption,22,ink,'start',700)
    txt(left+26,1034,desc,17,gray)
    box(left+23,1051,644,266,green,10)
    def ux(a):return cx+(a-x0)*scale*(-1 if z else 1)
    def uy(b):return ybase+(b-y0)*scale
    points={}
    for ref in refs:
        for num in (1,2):
            p=data[ref+'.'+str(num)]
            assert p['z']==z
            xx=ux(p['x']);yy=uy(p['y']);w=p['w']*scale;h=p['h']*scale
            points[ref+'.'+str(num)]=(xx,yy,w,h)
            box(xx-w/2,yy-h/2,w,h,gold if num==1 else '#d1eee4',4)
            txt(round(xx,1),round(yy+6,1),str(num),16,ink,'middle',700)
    if not z:
        # U6 provides orientation only. The nearby capacitors are easier to probe.
        for k in [p for p in board['pads']if p['ref']=='U6']:
            xx,yy=ux(k['x']),uy(k['y'])
            box(xx-k['w']*scale/2,yy-k['h']*scale/2,k['w']*scale,k['h']*scale,'#518e82',1)
        txt(ux(119.45),uy(29.08)+6,'U6',15,'white','middle',700)
        xx,yy,w,h=points['C21.1']
        line(xx+w/2+4,yy,xx+60,yy,gold)
        txt(xx+67,yy+6,'C21.1  PORT5',18,'white','start',700)
        xx,yy,w,h=points['C22.1']
        line(xx+w/2+4,yy,xx+72,yy,gold)
        txt(xx+79,yy+6,'C22.1  TYPE5',18,'white','start',700)
        txt(left+46,1090,'J1 朝上 ↑',16,'#d1eee4')
        txt(left+46,1147,'C21 量上端',18,'white')
        txt(left+46,1186,'C22 量右端',18,'white')
    else:
        for label,direction in [('C11',-1),('C12',1),('C10',1)]:
            xx,yy,w,h=points[label+'.1']
            end=1091 if direction<0 else 1260
            line(xx,yy+direction*(h/2+4),xx,end,gold)
            txt(xx,end+(25 if direction>0 else -7),label+'.1  '+data[label+'.1']['net'],17,'white','middle',700)
        txt(left+44,1082,'J1 朝上 ↑',16,'#d1eee4')
detail(0,119.45,29.08,45,1148,'局部 A  /  顶面 · 下行 USB-C','C21 靠近 U6 输入。先关机固定探头，勿在 U6 的细脚之间滑动。',['C21','C22'])
detail(1,104.85,16.46,51,1171,'局部 B  /  背面 · Hub 供电','C11、C12 在同一电源网上，C10 是独立的 H33。背面图已左右翻转。',['C11','C12','C10'])
txt(53,1390,'探头先断电接地。查短路用断电电阻档，通电测压用直流电压档。严禁把电流表并接在电源两端。',23,red,'start',700)
txt(53,1435,'两面图只示意相对位置，不按 1∶1 打印，不作为焊盘或板框图。顶视坐标和焊盘尺寸见实物测点.csv。',20,ink)
txt(53,1472,'J1 单独供电。TP4.6 仅量测，TP1.1 仅作参考，禁止从调试器向板上电源回灌。',20,ink)
svg.append('</svg>')
(home/'实物测点.svg').write_text('\n'.join(svg)+'\n',encoding='utf8')
import re,base64
html=home/'首板验收.html'
src=base64.b64encode((home/'实物测点.svg').read_bytes()).decode()
out,n=re.subn('data:image/svg\\+xml;base64,[a-zA-Z0-9+/=]*','data:image/svg+xml;base64,'+src,html.read_text('utf8'))
assert n==1
if out!=html.read_text('utf8'):html.write_text(out,encoding='utf8')
print('PASS both layouts,',len(data),'shared pads and nets,',len(rows)-1,'rows in CSV')
