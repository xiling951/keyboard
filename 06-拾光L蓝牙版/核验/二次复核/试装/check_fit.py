"""SG12L first article / J1 inspection, Python 3.10+ standard library only.
Reads EasyEDA 4.1.128 flashed pads in these specific jobs, not a general CAM parser.
Default: compare generated files, never change the source. --output requires a new directory.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, math, re, struct, zipfile
from pathlib import Path
from xml.sax.saxutils import escape
from xml.etree.ElementTree import fromstring

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MECH = ROOT/'结构/加工'
JOBS = [('C','SG12L-projectR5'),('C','SG12L-projectG4'),
        ('S','SG12L-S-projectR5'),('S','SG12L-S-projectG4')]
PAIRS = [('E2.MP1','R10','CCU2','J1.B5'),('E1.MP2','R9','CCU1','J1.A5')]
def need(condition,msg):
    if not condition:raise ValueError(msg)
def check(a,b,t=0.0001):
    need(abs(a-b)<t,f'{a} against {b}')
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def read(file):return file.read_text(encoding='utf-8-sig')
def js(file):return json.loads(read(file))
def round2(x,y):return round(x,5), round(y,5)
def drill(text):
    need('METRIC,LZ,0000.00000' in text,'unexpected drill format')
    tools={};holes={};d=None
    for s in text.splitlines():
        m=re.fullmatch(r'T(\d+)C([\d.]+)',s)
        if m:tools[m[1]]=float(m[2]);continue
        m=re.fullmatch(r'T(\d+)',s)
        if m:d=tools[m[1]];continue
        if not s.startswith('X'):continue
        ends=[(float(x),-float(y))for x,y in re.findall(r'X([-.\d]+)Y([-.\d]+)',s)]
        need(d is not None and (len(ends)==1 or ('G85' in s and len(ends)==2)),s)
        a,b=ends[0],ends[-1]
        xy=round2((a[0]+b[0])/2,(a[1]+b[1])/2)
        need(xy not in holes,'duplicate drill')
        holes[xy]=round2(abs(a[0]-b[0])+d,abs(a[1]-b[1])+d)
    return holes
def flash(text):
    need('%FSLAX45Y45*%'in text and '%MOMM*%' in text,'unexpected Gerber format')
    apertures={};out={};key=None
    for s in text.splitlines():
        m=re.fullmatch(r'%ADD(\d+)([CRO]),([\d.]+)(?:X([\d.]+))?\*%',s)
        if m:apertures[m[1]]=(m[2],float(m[3]),float(m[4]or m[3]));continue
        m=re.fullmatch(r'(?:G54)?D(\d+)\*',s)
        if m:key=m[1];continue
        m=re.fullmatch(r'(?:G01)?X(-?\d+)Y(-?\d+)D03\*',s)
        if m:
            center=(int(m[1])/100000,-int(m[2])/100000)
            out.setdefault(center,[]).append(apertures[key])
    return out
def gap(ear,res):
    need(ear['form']=='oval'and ear['h']>ear['w']and res['form']=='rect','pad geometry')
    need(abs(ear['x']-res['x'])<res['w']/2,'closest points not vertically aligned')
    return (ear['y']-ear['h']/2)-(res['y']+res['h']/2)
def board(v,n):
    folder=ROOT/'电路'/v
    pack=ROOT/'制板'/v/n/'Gerber.zip'
    receipt=js(ROOT/'核验'/v/'native'/n/'reopen/publication.json')
    need(sha(pack)==receipt['gerber_sha256'],n+' wrong pack')
    layout=js(folder/'layout.json')
    with zipfile.ZipFile(pack) as z:
        copper,mask,paste=(flash(z.read('Gerber_Bottom'+name).decode())for name in ['Layer.GBL','SolderMaskLayer.GBS','PasteMaskLayer.GBP'])
        pth=drill(z.read('Drill_PTH_Through.DRL').decode())
        npth=drill(z.read('Drill_NPTH_Through.DRL').decode())
    pads={p['ref']+'.'+p['pin']:p for p in layout['pads']if p['pin']}
    nets=list(csv.DictReader(read(folder/'网表.csv').splitlines()))
    rows=[];dct={}
    for tag,ref,net,j in PAIRS:
        ear=pads[tag];one=pads[ref+'.1'];two=pads[ref+'.2']
        need({k for k,p in pads.items()if p['net']==net}=={j,ref+'.1'},'CC net')
        need({r['位号']+'.'+r['引脚']for r in nets if r['网络']==net}=={j,ref+'.1'},'netlist')
        need(ear['net']==two['net']=='GND'and layout['parts'][ref]['value'].upper()=='5K1','R or GND')
        check(gap(ear,one),0.16)
        rows.append([n,tag,ref+'.1',net,j,ear['x'],ear['y'],one['x'],one['y'],
                     f"{one['y']+one['h']/2:.3f}",f"{ear['y']-ear['h']/2:.3f}",f"{gap(ear,one):.3f}"])
        for k in [tag,ref+'.1',ref+'.2']:dct[k]=pads[k]
    dct.update({k:p for k,p in pads.items()if k.startswith('J1.')})
    for key,p in dct.items():
        xy=round2(p['x'],p['y'])
        shape=('O' if p['form']=='oval'else 'R',*round2(p['w'],p['h']))
        need(copper[xy]==mask[xy]==[shape],n+' copper / mask '+key)
        if p['drill']:
            need(pth[xy]==tuple(p['drill']) and xy not in paste,n+' drill '+key)
        else:need(paste[xy]==[shape],n+' paste '+key)
    need(len(dct)==22,'22 flashed pads in scope')
    for i,x,y in layout['holes']:need(npth[round2(x,y)]==(2.3,2.3),'H'+str(i))
    for r in range(1,13):
        k='K'+str(r)
        if k in layout['parts']:
            key=layout['parts'][k]
            need(npth[round2(key['x'],key['y'])]==(4.,4.),'MX center')
    for k,p in pads.items():
        if re.fullmatch(r'E[1-4]\.[ABCDE]',k):
            need(pth[round2(p['x'],p['y'])]==(1.05,1.05),k)
        if re.fullmatch(r'E[1-4]\.MP[12]',k):
            need(pth[round2(p['x'],p['y'])]==(1.55,3.8),k)
    return rows,dct,sha(pack),layout
def stl(file):
    buf=file.read_bytes()
    size=struct.unpack_from('<I',buf,80)[0]
    need(len(buf)==84+size*50,'STL length')
    return [(r[0:3],r[3:6],r[6:9])for r in struct.iter_unpack('<12x9f2x',buf[84:])]
def limits(tris):
    return [(min(a),max(a))for a in zip(*(v for t in tris for v in t))]
def hits(tris,origin,axis=0):
    # Intersections of triangles with one line parallel to the selected axis.
    # Non-edge probe offsets avoid exact coincidences with facet boundaries.
    u=(axis+1)%3;v=(axis+2)%3
    loc=[]
    for a,b,c in tris:
        e,f=b[u]-a[u],b[v]-a[v]
        g,h=c[u]-a[u],c[v]-a[v]
        i,j=origin[u]-a[u],origin[v]-a[v]
        det=e*h-f*g
        if abs(det)<1e-12:continue
        s,t=(i*h-j*g)/det,(e*j-f*i)/det
        if min(s,t,1-s-t)>=-1e-8:
            loc.append(round(a[axis]+s*(b[axis]-a[axis])+t*(c[axis]-a[axis]),6))
    return sorted(set(loc))
def void(tris,origin,axis=0):
    h=hits(tris,origin,axis)
    left=[x for x in h if x<origin[axis]]
    right=[x for x in h if x>origin[axis]]
    need(left and right and len(left)%2==0 and len(right)%2==0,'not inside closed opening '+str(origin))
    return min(right)-max(left)
def check_caps():
    names=sorted(MECH.glob('*/K*.stl'))
    need(len(names)==24,'expected 24 keycaps')
    dims=[]
    for fi in names:
        tris=stl(fi)
        x,y=[sum(z)/2 for z in limits(tris)[:2]]
        thick=[void(tris,(x+1.10,y,1.17),1),void(tris,(x,y+1.10,1.17),0)]
        long=[void(tris,(x+.002,y+.003,1.17),i)for i in [0,1]]
        depth=min(hits(tris,(x+.061,y+.101,0),2))
        for act,ref in zip([*thick,*long,depth],[1.35,1.15,4.18,4.18,3.32]):check(act,ref)
        dims.append([fi.relative_to(MECH).as_posix(),*map(lambda t:round(t,4),[*thick,*long,depth]),sha(fi)])
    return dims
def check_knobs():
    rows=[]
    for name,bottom in [('E1-E2',12.74),('E3',13.20),('E4',12.75)]:
        fi=MECH/'旋钮'/(name+'.stl')
        tr=stl(fi)
        # Find the bore axis in the circular relief, independent of asymmetric knurl peaks.
        x0,y0=[sum(z)/2 for z in limits(tr)[:2]]
        h=hits(tr,(x0,y0,0.87));x=sum(sorted(h,key=lambda u:abs(u-x0))[:2])/2
        h=hits(tr,(x,y0,0.87),1);y=sum(sorted(h,key=lambda u:abs(u-y0))[:2])/2
        wide=void(tr,(x,y,0.87))
        bore=void(tr,(x,y,4.73))
        flat=void(tr,(x,y,4.73),1)
        top=min(hits(tr,(x+.061,y+.071,0),2))
        shoulder=min(hits(tr,(x+.074,y+2.14,0),2))
        # STL Y is reversed. The D-flat cuts away the +Y side.
        for val,ref in [(wide,8.35),(bore,6.12),(flat,4.62),(top+bottom,24.50),(top-shoulder,9.25)]:check(val,ref,.001)
        rows.append([name,round(wide,4),round(bore,4),round(flat,4),round(top-shoulder,4),round(top,4),sha(fi)])
    return rows
BACK=[(-2.38,30),(50,-2.38),(117,-2.38),(125.18,73),(91,96.17),(45,60.02)]
def check_stack(layout):
    top,base,plate,sp=(stl(MECH/'C'/s)for s in ('01-top-shell.stl','02-tray.stl','03-plate-1p50.stl','04-spacer-3p50.stl'))
    check(limits(sp)[2][1],3.50)
    check(limits(plate)[2][1],1.50)
    check(void(sp,(1.88,1.88,1.016)),2.30)
    for i in range(1,13):
        p=layout['parts']['K'+str(i)]
        for axis in (0,1):check(void(plate,(p['x'],93.8-p['y'],.583),axis),14.)
    for i,x,y in layout['holes']:
        q=(x+4.30,98.10-y,7.1)
        for axis in (0,1):
            check(void(plate,(x,93.8-y,.31),axis),2.28)
            check(void(plate,(x,93.8-y,1.49),axis)+.02,3.44 if i<=2 else 4.06)
            check(void(base,q,axis),1.66)
        check(max(hits(base,q,2)),3.50) # 7.50 deep, tray top at 11 mm in print coordinates
        check(max(hits(base,(q[0]+1.31,q[1]+.02,0),2)),11.)
    for i in range(1,5):
        p=layout['parts']['E'+str(i)]
        for axis in (0,1):check(void(top,(p['x']+4.30,p['y']+4.30,1.22),axis),9.45)
    # Left wall at the protruding module end, at a section inside the shield height.
    check(max(x for x in hits(top,(91.45,67.+4.3,14.111),0)if x<91.45)-4.3,86.4)
    check(87.15-86.4,.75)
    results=[]
    for no,(x,y) in enumerate(BACK,1):
        axis=0 if x<0 or x>125 else 1
        sign=-1 if x<0 or (axis==1 and y>50) else 1
        xx,yy=x+4.3,98.1-y
        check(void(top,(xx,y+4.3,17.13),axis),1.66)
        end=max(hits(top,(xx+.062,y+4.371,0),2))
        check(end,11.55)
        check(void(base,(xx,yy,1.07),axis),2.28)
        # In print coordinates z increases from the tray underside towards the PCB.
        # A positive radius is measured outwards along the nearest wall normal.
        def margin(z):
            origin=(xx,yy,z)
            rr=sorted((x-origin[axis])*sign for x in hits(base,origin,axis)if 0<(x-origin[axis])*sign<2.8)
            return rr[-1]-rr[0] if len(rr)==2 else 0.
        a,b=.001,.245
        for _ in range(14):
            mid=(a+b)/2
            if margin(mid)>.00001:b=mid
            else:a=mid
        check(b,.18 if no<=4 else .175,.0001)
        loc=(xx,yy,.117)
        rr=[-(x-loc[axis])*sign for x in hits(base,loc,axis) if 0<-(x-loc[axis])*sign<2.8]
        check(min(rr)+.117,2.03)
        for dia in (3.80,3.60,3.50):
            z=2.03-dia/2
            outside=(1.92 if no<=4 else 1.93)-max(.25-z,0)
            m=outside-dia/2
            check(margin(z),max(m,0))
            engagement=10+z-2.
            blind=21.4-end-engagement
            results.append(['B'+str(no),x,y,round(b,4),f'{dia:.2f}',f'{z:.2f}',f'{m:.2f}',f'{engagement:.2f}',f'{blind:.2f}'])
    return results
def slot_distance(layout):
    # Conservative 2D body envelopes, expanded LEDs use the largest datasheet length on both axes.
    dist=[]
    for ref,side,x1,y1,x2,y2,height in layout['bodies']:
        if side!=1:continue
        if ref.startswith('L'):
            x1,x2,y1,y2=x1-.03,x2+.03,y1-.03,y2+.03
        for x,y,xmax,yend,width in layout['slots']:
            need(y==yend and x<xmax,'not a horizontal slot')
            gap=math.hypot(max(x-x2,x1-xmax,0),max(y-y2,y1-y,0))-width/2
            dist.append((gap,ref,y))
    return sorted(dist)[:3]
def make_svg(dct,layout):
    # J1 remains at the top edge. Flip left-right to match looking at the solder side.
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1120" viewBox="0 0 1500 1120">',
         '<title>J1 识别电阻与两只编码器的接地耳</title>',
         '<desc>板背观察，J1 朝上。左 R10 与 E2.MP1，右 R9 与 E1.MP2。最近间隔均为 0.160 mm。</desc>']
    def put(s):out.append(s)
    deep='#16393e';muted='#456265';teal='#086963';red='#b13b21';ink='#142f31';gold='#ffcf75'
    def text(x,y,s,size=22,color=deep,weight=500,align='start'):
        put(f'<text x="{x:.3f}" y="{y:.3f}" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{align}">{escape(s)}</text>')
    def box(x,y,w,h,r,bg,stroke='none',t=1):
        put(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{r:.3f}" fill="{bg}" stroke="{stroke}" stroke-width="{t}"/>')
    def line(x,y,u,v,col,w=2):
        put(f'<line x1="{x:.3f}" y1="{y:.3f}" x2="{u:.3f}" y2="{v:.3f}" stroke="{col}" stroke-width="{w}" stroke-linecap="round"/>')
    def circ(x,y,r,fill,edge='none',w=1):
        put(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r}" fill="{fill}" stroke="{edge}" stroke-width="{w}"/>')
    def render(k,s,px,py):
        p=dct[k];r=s*p['w']/2 if p['form']=='oval'else 0
        if p['net'] in ('CCU1','CCU2'):fill=gold
        elif k.startswith('E')or k.startswith('R'):fill='#90dbca'
        else:fill='#b9cdca'
        w,h=p['w']*s,p['h']*s
        box(px-w/2,py-h/2,w,h,r,fill)
        if p['drill']:
            u,v=(z*s for z in p['drill'])
            box(px-u/2,py-v/2,u,v,u/2,'#122d31')
    box(0,0,1500,1120,0,'#f5f7f6')
    text(52,49,'SHIGUANG    /    L12     •     USB-C     /     J1',21,teal,700)
    text(1448,49,'C、S 共用焊盘位置     /     R5 · G4',21,muted,500,'end')
    text(50,111,'两处容易把 USB-C 识别脚焊到地的位置',41,deep,700)
    box(47,144,1406,520,23,deep)
    text(75,187,'从焊接面看',25,'white',700)
    text(75,222,'J1 在上沿，左右已翻转',19,'#c7e7e0')
    text(1420,186,'上沿 ↑',22,'#beded9',700,'end')
    sx=lambda x:750+(103.25-x)*33
    sy=lambda y:188+y*33
    line(470,188,1030,188,'#9bc3c0',2)
    text(750,246,'J1   /   上行 USB-C',23,'#f4faf8',700,'middle')
    for net,side,w,x,y,u,v in layout['tracks']:
        if net in ('CCU1','CCU2') and side==1:
            line(sx(x),sy(y),sx(u),sy(v),'#b2975a',round(w*33,2))
    for key,p in dct.items():render(key,33,sx(p['x']),sy(p['y']))
    for key,p in dct.items():
        if key in ('J1.B5','J1.A5'):
            x=sx(p['x']);line(x,440,x,457,gold)
            text(x,481,key[3:],21,gold,700,'middle')
    for no,(tag,ref,net,pin)in enumerate(PAIRS):
        direction=-1 if no==0 else 1
        end=162 if no==0 else 1338
        anchor='start' if no==0 else 'end'
        join=451 if no==0 else 1049
        px=sx(dct[ref+'.1']['x']);x=sx(dct[tag]['x'])
        circ(end+direction*39,310,23,'#a6e0d6')
        text(end+direction*39,318,('A','B')[no],22,deep,700,'middle')
        text(end,319,ref+'   与   '+tag,25,'white',700,anchor)
        for label,y,ex,dist,col in [(ref+'.2     地',sy(6.07),px,19,'#a4e1d1'),(ref+'.1     '+net,sy(7.73),px,20,gold),(tag+'     地',sy(10.55),x,43,'#a4e1d1')]:
            text(end,y+7,label,21,col,600,anchor)
            line(join,y,ex+direction*dist,y,col,1.6)
        circ(x,sy(8.255),25,'none','#ff9374',4)
        text(end,610,'远离电阻的一端进锡',21,'white',500,anchor)
        line(join,601,x+direction*14,594,'#ffffff')
        circ(x+direction*14,594,5,'#ffffff')
    text(750,556,'红圈为待查间隔',20,'#ffaf97',700,'middle')
    text(750,596,'两处各 0.160 mm',22,'#ffffff',700,'middle')
    text(750,641,'参考 C 版的两根 CC 线。S 版走线不同，间隔相同。仅显示相关焊盘。',17,'#c4e0df',500,'middle')
    text(48,716,'焊盘边缘放大',26,deep,700)
    text(864,716,'毫米  /  非实尺',18,muted,500,'end')
    for no,(tag,ref,net,pin) in enumerate(PAIRS):
        x=48+no*419;xx=x+161;y=904;scale=158
        box(x,740,398,306,15,'#ffffff','#d1dfde')
        text(x+22,778,['A','B'][no]+'    '+ref+'.1  与  '+tag,20,teal,700)
        put(f'<clipPath id="clip{no}"><rect x="{x+14}" y="796" width="367" height="232" rx="9"/></clipPath><g clip-path="url(#clip{no})">')
        box(x+14,796,367,232,9,deep)
        for k in (tag,ref+'.1'):
            p=dct[k];render(k,scale,xx+(dct[tag]['x']-p['x'])*scale,y+(p['y']-8.255)*scale)
        put('</g>')
        d=gap(dct[tag],dct[ref+'.1'])*scale/2
        for yy in [y-d,y+d]:line(xx,yy,x+354,yy,'#ff8462',2.1)
        line(x+320,y-51,x+320,y-d,'#ff8462',2)
        line(x+320,y+51,x+320,y+d,'#ff8462',2)
        for sign in (-1,1):
            ty=y+sign*d
            put(f'<path d="M{x+320} {ty:.2f}l-6 {sign*11}h12Z" fill="#ff8462"/>')
        text(x+320,y-65,'0.160',22,'#ffffff',700,'middle')
        text(xx,y-48,net,18,ink,700,'middle')
        text(xx,y+50,'GND',17,ink,700,'middle')
    text(908,716,'断电后分三步查',26,deep,700)
    for i,(head,body) in enumerate([('拔掉 J1 和全部外设','先查两只编码器靠近电阻的一端有无连锡。'),('量 R10.1、R9.1 各自对地电阻','两路均应约 5.1 kΩ。近零或开路时先排查。'),('排除短路后再试两种插向','用已知正常的数据线，插头翻面各测一次。')]):
        y=785+109*i
        circ(931,y-8,20,teal);text(931,y-1,str(i+1),19,'white',700,'middle')
        text(969,y,head,22,deep,700)
        text(969,y+36,body,19,muted)
    text(48,1090,'核验依据    /    GBL 铜焊盘、GBS 阻焊开窗、PTH 长槽、布局和网表',18,muted)
    text(1450,1090,'图示为设计值，实际油桥和焊点须查实物。',18,red,600,'end')
    out.append('</svg>\n')
    src='\n'.join(out)
    fromstring(src)
    return src
def csvfile(cols,rows):
    obj=io.StringIO(newline='')
    writer=csv.writer(obj,lineterminator='\n')
    writer.writerow(cols)
    writer.writerows(rows)
    return '\ufeff'+obj.getvalue()
def generate():
    out={};crops=[];digests=[];ref=None
    for variant,name in JOBS:
        rows,dc,hashval,layout=board(variant,name)
        if ref is None:
            ref=dc;lo=layout
        else:need(dc==ref,'job footprints differ')
        crops.extend(rows)
        digests.append(hashval+'  '+name+'/Gerber.zip')
    caps=check_caps()
    dials=check_knobs()
    stack=check_stack(lo)
    slots=slot_distance(lo)
    check(slots[0][0],1.435)
    need(slots[0][1]=='C28','slot neighbour')
    out['J1焊接放大图.svg']=make_svg(ref,lo)
    out['J1间距.csv']=csvfile(['原生工程','接地焊耳','下拉电阻','CC网络','上游脚','耳中心X','耳中心Y','信号端X','信号端Y','信号端底边Y','耳顶边Y','最窄间隔mm'],crops)
    out['底壳沉头.csv']=csvfile(['底盒序号','板正视X','板正视Y','侧向开口深度mm','假设头径mm','螺头沉入mm','外侧余量mm','入壁长度mm','盲孔底余量mm'],stack)
    out['十字孔.csv']=csvfile(['文件','横臂槽厚','竖臂槽厚','X总长','Y总长','套入深度','STL SHA256'],caps)
    out['旋钮孔.csv']=csvfile(['旋钮','下段避空直径','D孔直径','扁厚','扁位深度','孔总深度','STL SHA256'],dials)
    results=[
        'SG12L   /   J1 焊接、开孔和首件装配复核   /   单位 mm',
        '四份正式文件均核对 J1、R9、R10 和两个相邻焊耳共 22 个背面焊盘的中心与光圈。',
        '两处最近距离均为 0.160，铜盘与阻焊在这些采样点名义同形，PTH 长槽和贴装开窗对应。',
        'C 版由交付 STL 回读 24 颗键帽、三种旋钮、1.50 定位板、3.50 套筒、面壳与底盒。',
        '12 个方孔横纵中心截面均 14.00，四个旋钮孔中心截面 9.45。',
        '9 组板栓处定位板孔 2.28，板上 NPTH 2.30，套筒内径 2.30，底柱预孔 1.66、深 7.50。',
        '6 组壳栓处底盒通孔 2.28，侧缘有 0.175 或 0.180 缺口，详见底壳沉头表。',
        '在 U3 天线段 Y=67、Z=−3.311 处，侧壁 X=86.40，至名义模组左端 X=87.15 余 0.75。',
        'C 背面元件矩形包络至两条铣槽最小间隔按设计源估算，最近三项如下。']
    results+=[f'{ref}    槽中心 Y={y:.3f}    最小平面净距 {d:.3f}'for d,ref,y in slots]
    results+=['','正式制板包 SHA256',*digests,'','本页其他输入 SHA256']
    materials=[ROOT/'电路'/v/z for v in 'CS'for z in ('layout.json','网表.csv')]+sorted((MECH/'C').glob('*.stl'))
    results+=[sha(fp)+'  '+fp.relative_to(ROOT).as_posix()for fp in materials]
    results+=['','核验仅覆盖本页所述设计尺寸、孔槽和抽样截面。未测实物、射频、热、焊点及批次公差。']
    out['回读.txt']='\n'.join(results)+'\n'
    return out
if __name__=='__main__':
    parser=argparse.ArgumentParser(description='只读复核四版 J1 及 C 版首件实发网格')
    parser.add_argument('--output',type=Path,help='只向一个新建空目录导出结果')
    dest=parser.parse_args().output
    results=generate()
    if dest:dest.mkdir(parents=True,exist_ok=False)
    for name,value in results.items():
        data=value.encode('utf8')
        if dest:
            with (dest/name).open('xb')as f:f.write(data)
        else:need((HERE/name).read_bytes()==data,'结果有变 '+name)
    print('PASS',len(JOBS),'board jobs, 8 gaps, 24 keycaps, 3 knob profiles, 9 mounts, 6 tray screws.')
