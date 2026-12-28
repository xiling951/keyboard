"""Printable plate gauge and PCB inspection drawings from the same parameters."""
from export import *
load()
def svg(x,y,mm=False):
    size=f'width="{x}mm" height="{y}mm"' if mm else f'width="{x*6}" height="{y*6}"'
    return [f'<svg xmlns="http://www.w3.org/2000/svg" {size} viewBox="0 0 {x} {y}" font-family="Microsoft YaHei UI,Microsoft YaHei,sans-serif">']
def text(x,y,t,sz=2,col='#153f39',anchor='middle',w=500):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{sz}" font-weight="{w}" fill="{col}">{t}</text>'
def line(x1,y1,x2,y2,color,width=.12):
    return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'
def rect(x,y,w,h,col,rx=0,stroke='none',sw=.12):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{col}" stroke="{stroke}" stroke-width="{sw}"/>'
def circ(x,y,d,col,stroke='none',sw=.12):
    return f'<circle cx="{x}" cy="{y}" r="{d/2}" fill="{col}" stroke="{stroke}" stroke-width="{sw}"/>'
def end(out,file):
    file.write_text('\n'.join(out+['</svg>']),encoding='utf8')
page=svg(208,158);a=page.append
a(rect(0,0,208,158,'#faf8f2'))
a(text(12,10,'拾光   /   12 + 4     ·     主板布线与安装方向',4.4,anchor='start',w=700))
a(text(196,10,'SG12    /    REV  A',2.6,anchor='end'))
a(text(12,17,'正面   ·   Pico 的 USB 接口朝左',2.8,anchor='start'))
a(text(109,17,'背面   ·   左右翻板后，黑环与双线对齐',2.8,anchor='start'))
for b,offset in enumerate([12,109]):
    a(f'<g transform="translate({offset},21)">')
    def flip(x):return round(W-x if b else x,5)
    a(rect(0,0,W,H,'#133f38' if b else '#0f5048'))
    for n,l,(x1,y1),(x2,y2) in traces:
        if l==b:
            color='#75ceb0' if n[0]=='C' else '#f2aa81' if n[0]=='R' else '#c9b9ea' if n=='GND' else '#b6d0c7'
            a(line(flip(x1),y1,flip(x2),y2,color,.25))
    for layer,(x1,y1),(x2,y2) in legend:
        if layer==b:a(line(flip(x1),y1,flip(x2),y2,'#e7f6e6',.15))
    for n,(x,y) in vias:
        a(circ(flip(x),y,.65,'#edca82'));a(circ(flip(x),y,.3,'#082a29'))
    for p in pins:
        if b not in p['layers']:continue
        x=flip(p['x']);y=p['y'];w=p['w'];h=p['h']
        if p['id']:a(rect(x-w/2,y-h/2,w,h,'#f7d692',.05 if p['rect'] else w/2))
        if p['drill']:
            d=p['drill'];w,h=d if isinstance(d,tuple) else (d,d)
            a(rect(x-w/2,y-h/2,w,h,'#f9f6ea',w/2))
    for ref,(val,x,y,bot) in footprints.items():
        if ref[0]=='D' and b:a(text(flip(x)+4.5,y+.45,ref,1.25,'white'))
        if ref[0]=='K' and not b:a(text(x,y+4.8,ref,1.9,'#ffffff'))
        if ref[0]=='K' and b:a(text(flip(x)+3.8,y+5.3,ref,1.65,'#ffffff'))
        if ref[0]=='E' and not b:a(text(x,y+1,ref,2.05,'#ffffff'))
    if not b:
        a(text(25.8,12.3,'U1    /    RASPBERRY PI PICO',2.2,'#edf7ef'))
        a(text(14,16.8,'←  MICRO USB',1.75,'#f9d696'))
        a(text(68,11.3,'SHIGUANG',2.6,'#e2f3eb'))
        a(text(68,15,'12 + 4     REV A',1.8,'#d5e7c7'))
    else:
        a(text(60,13,'PICO     /     USB →',2.5,'#e8e9d0'))
        a(text(23,13,'D1 – D16    K →',1.9,'#e8e9d0'))
    a('</g>')
a(text(12,137,'读图',2.5,anchor='start',w=700))
a(text(24,137,'薄荷绿为列线，橙色为行线，浅紫为地线。白色为钻孔，金色为焊盘和过孔。',2.45,anchor='start'))
a(text(12,144,'装配',2.5,anchor='start',w=700))
a(text(24,144,'背面先焊 D1–D16、K1–K12，再到正面安装 E1–E4 和 Pico。插轴时托住背面的轴座。',2.45,anchor='start'))
a(text(12,152,'87.2 × 108 mm    /    2 层    /    示意图已放大标注，不可作光绘文件。',2.3,anchor='start'))
end(page,BOARD/'双面装配图.svg')
page=svg(210,297,True);a=page.append;ink='#141d1b'
a(text(13,18,'拾光 12 + 4    /    1∶1 纸样',5.4,anchor='start',w=700))
a(text(13,26,'A4 纵向，打印比例设为 100%，关闭适应纸张。先用直尺确认下方标尺。',3.1,anchor='start'))
for i,title in enumerate(['A   /   顶视孔位与外形','B   /   顶盖与定位板']):
    x0=13+i*97
    a(text(x0,40,title,3.5,anchor='start',w=700))
    a(f'<g transform="translate({x0},46)">')
    if i==0:
        a(rect(0,0,W,H,'none',0,ink))
        for p in pins:
            x=p['x'];y=p['y'];d=p['drill']
            if d:
                w,h=d if isinstance(d,tuple) else (d,d)
                a(rect(x-w/2,y-h/2,w,h,'none',w/2,ink))
            else:a(rect(x-p['w']/2,y-p['h']/2,p['w'],p['h'],'#aaa'))
        a(rect(.4,2.5,51,21,'none',0,ink))
        a(text(25.9,14,'←   Pico    /   USB',3))
        a(text(68,14,'SG12 REV A',2.65))
    else:
        a(rect(0,0,W,25.95,'none',2.3,ink));a(rect(0,26.55,W,H-26.55,'none',2.8,ink))
        for x,y in FIX+LID:a(circ(x,y,2.4,'none',ink))
        for x in X:
            for j,y in enumerate(Y):
                w,h=(14.1,14.1) if j else (14.8,17.1)
                a(rect(x-w/2,y-h/2,w,h,'none',0,ink))
                a(line(x-1,y,x+1,y,ink));a(line(x,y-1,x,y+1,ink))
        a(text(30,14,'可拆顶盖   /   Pico',3))
    a('</g>')
a(text(13,166,'校准标尺    /    两端刻度中心相距 100 mm',3.3,anchor='start'))
a(line(13,175,113,175,ink,.2))
for j in range(11):
    a(line(13+j*10,172,13+j*10,178,ink,.2));a(text(13+j*10,183,str(j*10),2.7))
for i,s in enumerate(['左图灰色为背面贴片焊盘的投影。全部图形均从键帽一侧观察。','对照实物检查 EC11 的两侧焊耳、三脚和两脚的朝向，以及轴座接触孔。','右图的按键开孔为 14.10 mm，键距 19.05 mm，螺丝孔直径 2.40 mm。','本纸样供对位。试装请打印 T-试孔片.stl，制板请用通过复核的 PCB 源文件。']):
    a(text(13,198+8*i,s,3.3,anchor='start'))
end(page,CASE/'A4-等比例纸样.svg')

