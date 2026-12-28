"""Printable Rev B overlay and explanatory longitudinal section, all in mm."""
import sys
sys.dont_write_bytecode=True
from case_revB import *
from html import escape
s=['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif"><title>拾光 Rev B　1∶1 装配纸样</title>']
pine='#134e43';mint='#a8d5bd';faint='#e7f0e6';gray='#45635c';coral='#c85447';cream='#f9eddc';rule='#c3d5c9'
def text(x,y,v,size=3,color=pine,bold=False,anchor="start"):
    s.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}">{escape(str(v))}</text>')
def rect(x,y,w,h,r=0,fill='none',stroke=pine,sw=.22,dash=''):
    s.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-dasharray="{dash or "none"}"/>')
def line(x,y,u,v,c=pine,t=.2,dash=''):
    s.append(f'<path d="M{x:.3f} {y:.3f}L{u:.3f} {v:.3f}" fill="none" stroke="{c}" stroke-width="{t}" stroke-dasharray="{dash or "none"}"/>')
def circ(x,y,r,fill='none',c=pine,t=.2):
    s.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r}" fill="{fill}" stroke="{c}" stroke-width="{t}"/>')
def cross(x,y,color=gray):
    line(x-1.5,y,x+1.5,y,color,.14);line(x,y-1.5,x,y+1.5,color,.14)
def hole(x,y):
    circ(x,y,1.2,'white');cross(x,y,coral)
def group(x,y):s.append(f'<g transform="translate({x} {y})">')
def up():s.append('</g>')
rect(0,0,210,297,0,'white','none')
text(10,14,'拾光   /   结构对位纸样',6,pine,True);text(199,13.8,'SG12 B     ·     1 : 1     /     mm',3.6,pine,True,'end')
text(10,21,'从按键面看，USB-C 在左。印前关闭“适合页面”和页眉页脚，先量最下方标尺。',3.1,gray)
line(10,25,200,25,rule,.35)
text(10,32,'A    底盒与主板',3.8,pine,True);text(109,32,'B    透光定位板',3.8,pine,True)
group(13,51)
rect(-2.5,-2.5,95,103,4.2,faint)
for x in EAR:
    rect(x-8.2,-15.5,16.4,13.35,1.25,faint)
    line(x-8.2,-11.5,x+8.2,-11.5,gray)
    rect(x-5.7,-8.7,11.4,3.4,.6,'white')
    cross(x,-7)
text(-2,-9,'可穿 10 mm 织带',2.9,gray)
rect(-.5,-.5,91,99,.75,'white',gray,.17)
rect(0,0,90,98,0,'white',pine,.25)
rect(-2.7,1.45,2.25,17.5,0,'white','none')
line(-2.5,1.45,-.5,1.45,coral);line(-2.5,18.95,-.5,18.95,coral)
line(-2.35,10.2,2.5,10.2,coral,.46)
rect(0,1.2,23.5,18,.35,faint)
rect(19,4.3,11.5,11.5,.3,cream,coral,.22,'1 1')
text(9.2,11.1,'ESP32-S3',2.45,pine,True,'middle');text(24.8,11.3,'RF',2.8,coral,True,'middle')
for x in [11.75+(i-4)*2.54 for i in range(9)]:
    for y in [2.58,17.82]:circ(x,y,.5,'white',pine,.16)
for x,y in FIX+LID:
    circ(x,y,2.9,faint,gray,.15);hole(x,y)
circ(*FOOT,2.1,cream,coral,.17)
text(42,6.2,'PCB   90 × 98 × 1.6',3.25,pine,True)
text(42,12.1,'安装孔 6 × Ø2.4',2.9,gray)
text(42,17.2,'左侧 USB-C 口宽 17.5',2.9,gray)
for i,x in enumerate(X):
    for j,y in enumerate(Y):
        if not j:
            circ(x,y,7.5,faint,gray,.22);circ(x,y,3,'white')
            for a,b in [(0,-7.5),(-2.5,-7.5),(2.5,-7.5),(-2.5,7),(2.5,7)]:circ(x+a,y+b,.5,'white',gray,.14)
            for a in (-5.6,5.6):rect(x+a-.75,y-1.4,1.5,2.8,.75,'white')
            ly=LEDY
        else:
            rect(x-9.2,y-9.2,18.4,18.4,1.5,'none',gray,.14,'1 1')
            rect(x-7.05,y-7.05,14.1,14.1,0,faint,gray,.14)
            for a,b,r in [(0,0,2),(-5.08,0,.875),(5.08,0,.875),(-3.81,-2.54,1.5),(2.54,-5.08,1.5)]:circ(x+a,y+b,r,'white',pine,.17)
            ly=y+5.08
        rect(x-1,ly-1,2,2,0,cream,coral,.2);cross(x,y)
for x in [3.9,86.1]:
    for y in [43,76]:rect(x-1,y-1,2,2,0,cream,coral,.19,'0.6 .4')
up()
group(109,17)
rect(0,20.2,W,77.8,2.65,faint)
for x,y in FIX:hole(x,y)
for i,x in enumerate(X):
    for j,y in enumerate(Y):
        if j==0:
            s.append(f'<path d="M{x-7.4} 21.45 h14.8 v17.1 h-5.85 v2.60 h-3.1 v-2.60 h-5.85 Z" fill="white" stroke="{pine}" stroke-width=".22"/>')
            rect(x-1,38.6,2,2,0,cream,coral,.15)
        else:rect(x-7.05,y-7.05,14.1,14.1,0,'white')
        cross(x,y)
        text(x,y+4.85,('E'+str(i+1)) if j==0 else ('K'+str(4*(j-1)+i+1)),2.55,gray,False,'middle')
up()
text(109,122.5,'C    可拆顶盖',3.8,pine,True)
group(109,130)
rect(-2,-2,94,22.8,2.8,cream)
for x,y in LID:
    circ(x,y,2.7,'white');hole(x,y)
circ(*FOOT,2.1,'none',coral,.17)
text(3,7,'USB-C',3,pine,True)
text(3,13,'开口在左',2.75,gray)
text(42,7,'凹座 Ø5.4  深 2.3',3.1,pine,True)
text(42,13,'橙圈为背面支脚',2.9,gray)
up()
text(10,158,'虚线框为键帽外形，橙方块标记 LED。',2.8,gray)
text(108,158,'键孔 14.1 方孔，旋钮开口 14.8 × 17.1。',2.8,gray)
line(10,163,200,163,rule,.35)
text(10,171,'D    侧视装配',3.8,pine,True);text(200,171,'纵向示意   /   部件投影至同一剖面',2.9,gray,False,'end')
group(80,199)
# y increases to the right in this side view. SVG vertical axis is -z.
rect(-2.5,-4.8,103,12.8,.6,faint)
rect(-.5,-5,99,11,0,'white',pine,.2)
rect(-.46,-5.2,98.92,.85,0,'white','none')
rect(-11.5,-4.8,9,12.8,.3,faint)
rect(-15.5,6.2,12,1.8,.3,faint)
rect(-8.7,-4.8,3.4,12.8,0,'white',gray,.18,'1 1')
rect(-47,-7.3,35.5,13.5,.9,'#f7f0dc',pine,.24)
text(-29.25,.5,'USB Hub',3.2,pine,True,'middle')
rect(-48,-8.3,41,17.3,1.9,'none',coral,1)
line(-68.4,-14.5,-11.5,-14.5,gray,.2,'1 1');line(-68.4,-14.5,-68.4,6.2,gray,.2,'1 1');line(-68.4,6.2,-49,6.2,gray,.2,'1 1')
text(-67,-10,'方形备选',2.8,gray)
rect(0,0,98,1.6,.1,pine)
for y in [6.5,91]:rect(y-3.5,8,7,4,.4,'#a4b2a9')
for y in [24.5,94]:
    rect(y-2.9,-3.5,5.8,3.5,0,faint);rect(y-2.9,1.6,5.8,4.4,0,faint)
rect(-2,-11.8,22.8,1.8,.3,pine)
rect(1.2,-4.14,18,1.6,0,mint)
rect(5,-8.6,9,4.46,.4,cream)
rect(20.2,-5,77.8,1.5,.1,mint)
rect(25,-7.2,10,7.2,0,'#b0c9b1')
rect(22.5,-20.2,15,12.8,1.3,'#f3eedb')
text(30,-23,'Ø15',3,gray,False,'middle')
for y in Y[1:]:
    rect(y-7,-8,14,8,.5,'#d1ded1')
    rect(y-9.2,-17.3,18.4,10.4,1,cream)
    rect(y-7.35,1.6,7,3.3,.25,'#d0ded5')
text(69,-20.3,'1U 低平键帽',3,gray,False,'middle')
line(-70,12,116,12,gray,.23)
text(107,10.2,'桌面',2.8,gray)
up()
text(10,220,'织带穿过耳座的竖槽，沿外侧绕回。较重的 Hub 另加脚垫，避免接口承重。',3,gray)
text(10,229,'装配前先量三处',3.7,pine,True)
for n,txt in enumerate(['主控板连排针、BOOT 与 RESET 高度宜 ≤ 9.0，顶盖内高 10.0。','主板背面净空 4.4，焊脚修至 ≤ 3.6。四枚 4 mm 脚垫须避开底灯和螺母。','固定定位板用 M2 × 16 四枚，固定顶盖用 M2 × 20 两枚，底侧配六枚螺母。']):
    text(10,237+n*7,str(n+1).zfill(2),3,coral,True)
    text(18,237+n*7,txt,3,gray)
line(10,259,200,259,rule,.35)
text(10,268,'实长校验',3.5,pine,True);text(199,268,'两端长线相距 100 mm',3.1,pine,True,'end')
line(10,279,110,279,pine,.3)
for j in range(101):line(10+j,279,10+j,279-(6 if j%10==0 else 3 if j%5==0 else 1.7),pine,.19)
for j in range(0,101,10):text(10+j,284,j,2.8,gray,False,'middle')
text(199,280,'仅供套件与孔位比对',3,gray,False,'end');text(199,286,'不可直接用作加工或制板文件',3,gray,False,'end')
s.append('</svg>')
(OUT/'A4-等比例纸样.svg').write_text('\n'.join(s),encoding='utf-8')


