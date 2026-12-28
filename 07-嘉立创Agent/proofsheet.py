"""Dimensioned review sheets read from this handover's checked GKO, DRL and GBL. No upload."""
from pathlib import Path
from collections import Counter
import hashlib,math,zipfile,re,os,sys,csv,io,json,html,tempfile,importlib.util
from native import TMP
from publish import check_local
from review import ROOT,load,need
from printdocs import pdf
import pymupdf
OUT=ROOT/'制板/审稿图'
CRITICAL=ROOT/'核验/二次复核/孔位'
spec=importlib.util.spec_from_file_location('sg12l_holes',CRITICAL/'check.py')
holes=importlib.util.module_from_spec(spec);spec.loader.exec_module(holes)
ink='#173f45';muted='#436169';light='#f1f6f5';bg='#ffffff';jade='#006c64';gold='#d39537';clay='#a63d23';rose='#fff1e8'
gray='#ccdbd9';via='#66918f';blue='#365f90'
def read_outline(t):
    need('%FSLAX45Y45*%'in t and '%MOMM*%'in t,'Unexpected GKO units')
    seq=[]
    for l in t.splitlines():
        if not re.match('G0[123]X',l):continue
        m=re.fullmatch(r'G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([12])\*',l)
        need(m,'Unrecognized GKO command '+l)
        px,py=int(m[2])/1e5,-int(m[3])/1e5
        if m[6]=='2':seq.append([])
        if m[1]!='1':
            need(len(seq)>1 and m[1]=='2'and math.isclose(math.hypot(float(m[4]),float(m[5])),80000),'Unexpected milling arc')
        seq[-1].append((px,py))
    need(len(seq)==3 and all(o[0]==o[-1]for o in seq)and len(seq[0])>=45,'Outline or slots not closed')
    return seq
def limits(points):
    x,y=zip(*points)
    return min(x),min(y),max(x)-min(x),max(y)-min(y)
def plated(t):
    tools={i:float(d)for i,d in re.findall(r'^T(\d+)C([\d.]+)',t,re.M)}
    result=[]
    for line in t.splitlines():
        if z:=re.fullmatch(r'T(\d+)',line):d=tools[z[1]]
        if not line.startswith('X'):continue
        rr=re.fullmatch(r'X([0-9.-]+)Y([0-9.-]+)(?:G85X([0-9.-]+)Y([0-9.-]+))?',line)
        need(rr,'Unknown plated hole')
        x,y=float(rr[1]),-float(rr[2]);u,v=(float(rr[3]),-float(rr[4]))if rr[3]else(x,y)
        result.append((x,y,u,v,d))
    return result
def job(v,tag):
    full=v=='C';n='SG12L-'+(''if full else'S-')+'project'+tag
    check_local(n)
    f=ROOT/'制板'/v/n/'Gerber.zip'
    sha=hashlib.sha256(f.read_bytes()).hexdigest()
    q=ROOT/'核验'/v/'native'/n/'reopen'
    r=load(q/'replay.json');c=load(q/'CAM.json')
    need(r['exports']['Gerber.zip']==sha==c['gerber_sha256'],'Incorrect input')
    layout=load(ROOT/'电路'/v/'layout.json')
    with zipfile.ZipFile(f)as z:
        text=lambda k:z.read(k).decode('utf-8-sig')
        edge,*slots=read_outline(text('Gerber_BoardOutlineLayer.GKO'))
        no=list(holes.bore(text('Drill_NPTH_Through.DRL')))
        pth=plated(text('Drill_PTH_Through.DRL'))
        vs=list(holes.bore(text('Drill_PTH_Through_Via.DRL')))
        copper=holes.gel(text('Gerber_BottomLayer.GBL'))
        mask=holes.gel(text('Gerber_BottomSolderMaskLayer.GBS'))
        paste=holes.gel(text('Gerber_BottomPasteMaskLayer.GBP'))
    need(len(no)==c['non_plated'] and len(pth)==c['vias']+c['plated_lands'] and len(vs)==c['vias'],'Drill count')
    need(Counter((x,y,d)for x,y,u,w,d in pth if d==.3 and(x,y)==(u,w))==Counter(vs),'Via file is inconsistent')
    need(sum((x,y)!=(u,w)for x,y,u,w,d in pth)==c['metal_slots']==16,'Plated slots')
    x0,y0,w,h=limits(edge)
    need(abs(w-c['outline_mm'][0])<1e-6 and abs(h-93.8)<1e-6 and not y0,'Wrong outline')
    for i,path in enumerate(slots):
        sx,sy,sw,sh=limits(path)
        need(math.isclose(sh,1.6)and math.isclose(sw,64.30 if full else 48.40) and math.isclose(sy+sh/2,19.075+19.05*i),'Milling')
    j=[];keys=[]
    for x,y,d in no:
        if d==.6:
            row=[]
            for (cx,cy),shape in copper.items():
                form,bw,bh=shape
                if form!='R':continue
                gap=holes.boxgap(x,y,cx,cy,bw,bh)-.3
                if gap<.3:
                    need(shape==mask[(cx,cy)]==paste[(cx,cy)],'Mask or paste changed')
                    row.append((gap,cx,cy,bw,bh))
            row.sort()
            need(len(row)==2 and abs(row[0][0]-.2001)<1e-6 and abs(row[1][0]-.2348832)<1e-6,'Type C geometry')
            j.append((x,y,row))
        elif d==3:
            for a,b,e in no:
                if e!=1.75:continue
                gap=math.hypot(a-x,b-y)-(d+e)/2
                if gap<.5:
                    need(abs(gap-.4648063)<1e-6,'MX side spacing')
                    keys.append((x,y,a,b,gap))
    need(len(keys)==(12 if full else 9)and len(j)==4,'Critical geometry')
    key=next(q for q in keys if q[0:2]==(54.11,50.19))
    need((50.3,47.65,4.0)in no,'K11 center')
    if full:
        need((52.8,46.8,.3)in vs and ['GND',52.8,46.8,.6,.3]in layout['vias'],'K11 via')
        need(abs(math.hypot(52.8-50.3,46.8-47.65)-2.15-.490549)<1e-6,'K11 gap')
    mark=r['stackup']['mark'];four=tag=='G4'
    need(c['copper_layers']==(4 if four else 2),'Stack mismatch')
    return locals()
class Sheet:
    def __init__(self):
        self.g=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 297" width="420mm" height="297mm"><style>text{font-family:"Microsoft YaHei","Microsoft YaHei UI",sans-serif}.mono{font-family:Consolas,monospace}</style>']
    def txt(self,x,y,t,s=3.25,color=ink,b=400,align='start',mono=False):
        self.g.append(f'<text x="{x:.5f}" y="{y:.5f}" font-size="{s}" font-weight="{b}" class="{"mono"if mono else""}" fill="{color}" text-anchor="{align}">{html.escape(str(t))}</text>')
    def rect(self,x,y,w,h,fill='none',stroke='none',sw=.28,rad=0):
        self.g.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rad}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def circ(self,x,y,r,fill,stroke='none',sw=.22):
        self.g.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def line(self,x,y,u,v,color=gray,sw=.25,cap='butt',dash='none'):
        self.g.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" stroke-width="{sw}" stroke-linecap="{cap}" stroke-dasharray="{dash}"/>')
    def dot(self,x,y,tag,color=clay):
        self.circ(x,y,2.6,color);self.txt(x,y+1.06,tag,3.3,bg,700,'middle',True)
    def pad(self,x,y,w,h,t=''):
        self.rect(x-w/2,y-h/2,w,h,'#d8ebe6',jade,.22,.25)
        if t:self.txt(x,y+1.1,t,3.1,ink,700,'middle',True)
    def cap(self,x,y,num,title):
        self.txt(x,y,num,3.5,jade,700,mono=True);self.txt(x+8,y,title,4.25,ink,700)
    def get(self):return ''.join(self.g)+'</svg>'
def overview(sh,k):
    x0=k['x0'];w=k['w']; h=k['h'];x=91-w/2-x0;y=60
    a,b=x+x0,x+x0+w
    sh.rect(12,36,158,136,bg,gray,.22,2)
    sh.cap(17,45,'01','板框与钻孔 · 顶视')
    sh.txt(165,45,'原尺寸 1∶1  /  J1 向上',3.2,muted,500,'end')
    sh.line(a,55,b,55,ink,.22)
    for u in (a,b):
        sh.line(u,53,u,59,muted,.18)
        sh.line(u-1,56,u+1,54,ink,.25)
    sh.rect(80,52.9,22,4,bg)
    sh.txt(91,56.1,f'{w:.2f} mm',3.7,ink,700,'middle',True)
    sh.line(a-4,y,a-4,y+h,ink,.22)
    for t in (y,y+h):
        sh.line(a-6,t,a-1,t,muted,.18)
        sh.line(a-5,t+1,a-3,t-1,ink,.25)
    sh.g.append(f'<g transform="translate({a-4:.3f},106.9) rotate(-90)">')
    sh.rect(-11,-2.1,22,4,bg);sh.txt(0,1.1,'93.80 mm',3.6,ink,700,'middle',True);sh.g.append('</g>')
    points=' '.join(f'{u+x:.5f},{v+y:.5f}' for u,v in k['edge'])
    sh.g.append(f'<polygon points="{points}" stroke="{ink}" stroke-width=".27" fill="#e8f0ed" stroke-linejoin="round"/>')
    for path in k['slots']:
        sx,sy,sw,sl=limits(path);sh.rect(x+sx,y+sy,sw,sl,bg,clay,.21,.8)
    for xx,yy,d in k['no']:
        sh.circ(x+xx,y+yy,d/2,bg,ink,.16)
    for xx,yy,u,v,d in k['pth']:
        if d==.3:sh.circ(x+xx,y+yy,d/2,via)
        elif (xx,yy)==(u,v):sh.circ(x+xx,y+yy,d/2,gold)
        else:sh.line(x+xx,y+yy,x+u,y+v,gold,d,'round')
    ax,ay,bx,by=k['layout']['rf'][0]
    sh.rect(ax+x,ay+y,bx-ax,by-ay,'#f8dfcc',clay,.22)
    sh.g.append(f'<g transform="translate({ax+x+3.8},{ay+y+9}) rotate(-90)">')
    sh.txt(0,0,'ANT',2.9,clay,700,'middle',True);sh.g.append('</g>')
    for xx,yy,z in [(103.25,6,'A'),(117.01 if k['full']else 116.61,29.15,'A'),(54,49,'B')]:
        sh.rect(x+xx-5,y+yy-4.3,10,8.6,'none',clay,.3,1.2)
        sh.dot(x+xx-6.1,y+yy-4.3,z)
    for i,(color,label)in enumerate([(ink,'无铜孔'),(gold,'金属孔槽'),(via,'过孔'),(clay,'无铜铣槽')]):
        xx=18+i*37.4
        sh.circ(xx+1,164.4,1.3,bg if not i else color,color,.3)
        sh.txt(xx+4.5,165.6,label,3.05,muted)
    sh.txt(a+1,129,'核对 2 条贯通铣槽',3.6,clay,700)
    sh.txt(a+1,136,f"每条 {sw:.2f} × {sl:.2f} mm，端部 R0.80",3.05,ink)
    sh.txt(a+1,143,'留出内角天线开口，保持净空。',3.05,ink)
    sh.line(a+1,151,a+51,151,ink,.24)
    for i in range(11):sh.line(a+1+i*5,151,a+1+i*5,151-(2 if i%2==0 else 1),ink,.25)
    sh.txt(a+26,156,'打印校尺 50 mm',2.9,muted,500,'middle')
def hro(sh,k):
    sh.rect(175,36,113,136,bg,gray,.22,2)
    sh.dot(182,43.7,'A')
    sh.txt(188,45,'USB-C 定位孔与焊盘',4.1,ink,700)
    sh.txt(282,45,'36×',3.3,muted,700,'end',True)
    sh.txt(181,52,'J1 左孔局部，投影底层焊盘至顶视坐标。',3.04,muted)
    sh.rect(181,57,101,76,light,'none',0,1)
    cx,cy,row=next(q for q in k['j']if q[0:2]==(100.36,5.79))
    x=227;y=70;z=36
    sh.circ(x,y,.3*z,bg,ink,.32)
    sh.txt(x,y+1.1,'Ø0.60',3.3,ink,700,'middle',True)
    for i,(g,u,v,w,h)in enumerate(row):
        aa=x+z*(u-cx);bb=y+z*(v-cy);ww=z*w;hh=z*h
        sh.pad(aa,bb,ww,hh)
        sh.txt(aa,bb-1.5,['A1B12','A4B9'][i],3.6,ink,700,'middle',True)
        sh.txt(aa,bb+4,['GND','VBUS'][i],3.2,jade,700,'middle',True)
        dx=aa+ww/2 if i==0 else aa-ww/2;dy=bb-hh/2
        dist=math.dist((x,y),(dx,dy));need(abs(dist-.3*z-g*z)<1e-6,'Pad distance')
        vx=x+.3*z*(dx-x)/dist;vy=y+.3*z*(dy-y)/dist
        sh.line(vx,vy,dx,dy,clay,.6)
        for ax,ay in [(vx,vy),(dx,dy)]:sh.circ(ax,ay,.74,clay)
        mx,my=(vx+dx)/2,(vy+dy)/2
        labelx=[195,266][i]
        sh.line(mx,my,labelx+(-1 if i else 1),my,clay,.29)
        sh.rect(labelx-9.4,my-4.4,18.8,7.4,rose)
        sh.txt(labelx,my+.65,f'{g:.4f}',3.9,clay,700,'middle',True)
    sh.txt(181,140,'两只插座共 4 个无铜定位孔，各有 2 个临近焊盘。',3.14,ink,600)
    sh.txt(181,147,'最小值 0.2001，至电源焊盘 0.2349。',3.14,clay,700)
    sh.txt(181,154,'低于 0.30 安全距离。请确认能否保留焊盘、',3.14,ink)
    sh.txt(181,161,'阻焊窗与定位孔。修改前提供局部对比图。',3.14,ink)
def keys(sh,k):
    sh.rect(293,36,115,136,bg,gray,.22,2)
    sh.dot(300,43.7,'B')
    sh.txt(306,45,'MX 热插拔孔与过孔',4.1,ink,700)
    sh.txt(402,45,'10×',3.3,muted,700,'end',True)
    sh.txt(299,52,'K11 局部，仅显示本次复核相关的钻孔。',3.04,muted)
    sh.rect(299,57,103,76,light,'none',0,1)
    x0,y0=50.30,47.65;x,y=325.5,83.2;z=10
    def point(a,b):return x+z*(a-x0),y+z*(b-y0)
    def measure(a,b,ra,rb,lx,ly):
        dx,dy=b[0]-a[0],b[1]-a[1];d=math.hypot(dx,dy)
        start=(a[0]+ra*z*dx/d,a[1]+ra*z*dy/d)
        end=(b[0]-rb*z*dx/d,b[1]-rb*z*dy/d)
        sh.line(*start,*end,clay,.58)
        for px,py in [start,end]:sh.circ(px,py,.55,clay)
        mx,my=(start[0]+end[0])/2,(start[1]+end[1])/2
        sh.line(mx,my,lx,ly,clay,.28)
        sh.rect(lx-9.3,ly-3.8,18.6,7.6,rose)
        sh.txt(lx,ly+1.2,f'{d/z-ra-rb:.4f}',3.85,clay,700,'middle',True)
    a,b,u,v,g=k['key'];large=point(a,b);small=point(u,v)
    for pos,r,desc in [((x,y),2,'Ø4.00'),(large,1.5,'Ø3.00'),(small,.875,'Ø1.75')]:
        xx,yy=pos
        sh.circ(xx,yy,r*z,bg,ink,.32);sh.txt(xx,yy+1,desc,3.3,ink,700,'middle',True)
    measure(large,small,1.5,.875,391.2,102.9)
    if k['full']:
        hole=point(52.8,46.8)
        sh.circ(*hole,3,via);sh.circ(*hole,1.5,bg,ink,.18)
        sh.txt(hole[0]+4,hole[1]+1,'V82',2.9,ink,700,'start',True)
        measure((x,y),hole,2,.15,354,64)
        sh.txt(303,119.5,'V82 地过孔',3.1,muted,600)
        sh.txt(303,126,'孔 Ø0.30 / 盘 Ø0.60',3.04,muted)
        extra='K11 中心孔至 V82 孔边 0.4905。按孔边计。'
    else:extra='K1、K5、K9 在壳内载架上，主板不钻这三组孔。'
    sh.txt(299,140,f'共 {len(k["keys"])} 组 Ø1.75 与 Ø3.00 的孔边距为 0.4648。',3.14,clay,700)
    sh.txt(299,147,extra,3.05,ink)
    sh.txt(299,154,'0.50 是历史问答中的参考值。请核对剩料和',3.14,ink)
    sh.txt(299,161,'成品孔径公差，五孔兼容图形须保留。',3.14,ink)
def table(sh,k):
    sh.rect(12,178,220,87,light,'none',0,2)
    sh.cap(17,187,'02','孔槽明细')
    sh.txt(226,187,'孔径或槽宽 × 全长  /  数量为单片',3.14,muted,500,'end')
    none=Counter(d for _,_,d in k['no'])
    yes=Counter((d,round(math.hypot(x-u,y-v)+d,4))for x,y,u,v,d in k['pth'])
    lines=[]
    for (dia,length),count in sorted(yes.items()):
        if dia==length:lines.append(['金属化过孔'if dia==.3 else'金属化圆孔',f'Ø{dia:.2f}',count])
        else:lines.append(['金属化槽',f'{dia:.2f} × {length:.2f}',count])
    need(len(lines)==7 and len(none)==5,'Hole table')
    length=limits(k['slots'][0])[2]
    right=[['非金属圆孔',f'Ø{dia:.2f}',qty]for dia,qty in sorted(none.items())]
    right.extend([['GKO 内铣槽',f'1.60 × {length:.2f}',2],['GKO 外轮廓','闭合曲线',1]])
    for i,rows in enumerate([lines,right]):
        x=17+i*108
        sh.rect(x,191,102,7.4,ink)
        for j,(label,tool,count)in enumerate([('孔表 / 轮廓','尺寸 mm','数量')]+rows):
            y=196.1+j*7.4
            if j%2:sh.rect(x,y-5.1,102,7.4,bg)
            sh.txt(x+3,y,label,3.13,bg if not j else ink,600 if not j else 400)
            sh.txt(x+40,y,tool,3.22 if not j else 3.56,bg if not j else ink,600 if not j else 400,mono=bool(j and tool!='闭合曲线'))
            sh.txt(x+98,y,count,3.18 if not j else 3.6,bg if not j else jade,700,'end',bool(j))
    sh.txt(17,258,f'PTH 主表 {len(k["pth"])} 条，已含 {len(k["vs"])} 个过孔及 16 条金属化槽。Via 附表是子集，不得重复钻孔。',3.23,clay,700)
def tail(sh,k):
    sh.rect(237,178,171,87,bg,gray,.24,2)
    sh.cap(242,187,'03','收到生产稿后逐项确认')
    sh.txt(402,187,'未勾选  /  待复核',3.08,clay,700,'end')
    slot='GTL / G1 地 / G2 地 / GBL，内层 0.5 oz，过孔塞油'if k['four']else'GTL / GBL，过孔盖油。核对贴片盘和测试点开窗，勿将它们盖油'
    cols=['FR-4，1.6 mm，外层 1 oz，沉金 1 µin，5 片单片出货。',slot+'。','J1、J2 定位孔和五孔轴座按上图核对。E1、E2 焊耳旁保留阻焊桥。','两条无铜内槽铣透。16 条 G85 槽须金属化，内角天线下不补板。','核对阻焊色、丝印、客编位置、板厚、钻孔公差及密集镂空附加费。','生产稿与报价分开确认。若孔盘或板框变化，请附尺寸和改动位置。']
    for i,txt in enumerate(cols):
        y=197+i*8.7
        sh.rect(242,y-2.95,3.15,3.15,bg,jade,.25,.28);sh.txt(248,y,txt,3.21,ink)
    sh.line(242,246.5,402,246.5)
    sh.txt(242,257,'审稿日期',3.25,muted);sh.line(260,257.4,304,257.4,muted,.25)
    sh.txt(312,257,'生产稿版本 / 复核人',3.25,muted);sh.line(347,257.4,402,257.4,muted,.25)
    sh.line(12,271.5,408,271.5,ink,.38)
    sh.txt(12,278.7,'制板包 SHA-256',3.18,ink,700)
    sh.txt(43,278.7,k['sha'],3.65,ink,500,mono=True)
    sh.txt(408,278.7,'仅用于审稿对照  /  请勿当作制板图层',3.25,clay,700,'end')
    sh.txt(12,286,'依据当前 Gerber、GKO 与 DRL。单位 mm。数字为名义尺寸，不含钻孔、补偿及装配误差。打印请用 A3 横向、实际大小，核对校尺。',3.16,muted)
    sh.txt(408,286,'SHIGUANG   /   L12     '+k['mark'],3.7,muted,700,'end',True)
def page(k):
    sh=Sheet()
    sh.txt(12,14,'SHIGUANG L12     /     FABRICATION REVIEW',3.6,jade,700,mono=True)
    sh.txt(12,26,'生产稿复核图',7.3,ink,700)
    sh.txt(65,25.7,k['n'],6.8,jade,700,mono=True)
    label='C 整板'if k['full']else'S 省板'
    name=('四层 · JLC04161H-7628' if k['four']else'双层 · FR-4')
    name+='  /  '+(('白油黑字或绿油白字' if k['full']else'绿油白字') if k['four']else'白油黑字')
    sh.txt(408,14,label+'    /    '+name,4.35,ink,700,'end')
    sh.txt(408,25,'板上标记   '+k['mark']+'     /     仅作文件复核，未上传、未下单',3.4,muted,500,'end')
    sh.line(12,30,408,30,jade,.58)
    overview(sh,k);hro(sh,k);keys(sh,k);table(sh,k);tail(sh,k)
    return sh.get()
def main():
    OUT.mkdir(exist_ok=True)
    docs=TMP/'print-profiles';docs.mkdir(parents=True,exist_ok=True)
    jobs=[job(v,t)for v in 'CS'for t in ['R5','G4']]
    allsvg=[]
    for k in jobs:
        svg=page(k)
        (OUT/(k['n']+'.svg')).write_text(svg,encoding='utf8')
        allsvg.append(svg)
    with tempfile.TemporaryDirectory(dir=docs,ignore_cleanup_errors=True)as tmp:
        raw=Path(tmp)/'multi.html';result=Path(tmp)/'multi.pdf'
        raw.write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>@page{size:420mm 297mm;margin:0}html,body{padding:0;margin:0;line-height:0;-webkit-print-color-adjust:exact}svg{display:block;width:420mm;height:297mm}section{height:296.8mm;overflow:hidden;break-after:page}section:last-child{break-after:auto}</style><body>'+''.join('<section>'+svg+'</section>'for svg in allsvg)+'</body></html>',encoding='utf8')
        pdf(raw,result)
        with pymupdf.open(result)as doc:
            need(len(doc)==4,'Page overflow')
            for index,k in enumerate(jobs):
                p=doc[index];text=p.get_text()
                need(all(q in text for q in [k['n'],k['sha'],str(len(k['pth'])), '0.2001','0.2349','0.4648','G85','未下单']),'Missing review text '+k['n'])
                need(('0.4905'in text)==k['full'],'K11 via note')
                scale=25.4/72
                need(abs(p.rect.width*scale-420)<.5 and abs(p.rect.height*scale-297)<.5,'PDF size')
                vectors=p.get_drawings()
                poly=next(s['rect']for s in vectors if len(s['items'])>=45 and abs(s['rect'].width*scale-k['w'])<.18)
                need(abs(poly.height*scale-k['h'])<.12,'Wrong scale')
                cal=[s['rect']for s in vectors if abs(s['rect'].y0*scale-151)<.16 and abs(s['rect'].width*scale-50)<.1]
                need(len(cal)==1,'Missing printed scale')
                print(k['n'],len(text),'text characters',len(vectors),'vectors',round(poly.width*scale,4),round(poly.height*scale,4),'caliper',round(cal[0].width*scale,4),flush=True)
                # Trim to one version per handout so board variants cannot be confused.
                with pymupdf.open()as sole:
                    sole.insert_pdf(doc,from_page=index,to_page=index)
                    sole.set_metadata(dict(title='生产稿复核图 · '+k['n'],subject='拾光 L12，名义尺寸核对，未提交',author='SG12L'))
                    sole.save(OUT/(k['n']+'.pdf'),garbage=4,deflate=True)
if __name__=='__main__':main()
