"""Three printable A4 vector sheets. All geometry from parts.py, no tracing or downloaded art."""
from parts import *
from html import escape
from wiring import NODES,LINES
from fit import assembly
INK='#153f40';PETROL='#007766';MUTED='#476767';LINE='#b2c6be';RUST='#a04336';GOLD='#d59a4c'
class Sheet:
    def __init__(self,page,title,desc):
        self.h=['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297" font-family="Microsoft YaHei UI,Microsoft YaHei,SimSun,sans-serif">',
                '<rect width="210" height="297" fill="white"/>']
        self.text(12,12,'SG12L    /    ASSEMBLY     ·     '+page,2.68,PETROL,True)
        self.text(198,12,'拾光   /   L 蓝牙版',3.05,INK,True,'end')
        self.text(12,22,title,6.1,INK,True)
        self.text(12,29,desc,2.94,MUTED)
        self.line(12,33,198,33,LINE,.25)
    def text(self,x,y,label,size=3,color=INK,bold=False,anchor='start'):
        self.h.append(f'<text x="{x}" y="{y}" fill="{color}" font-weight="{700 if bold else 400}" font-size="{size}" text-anchor="{anchor}">{escape(str(label))}</text>')
    def line(self,x,y,x1,y1,color=MUTED,width=.2,dash=''):
        self.h.append(f'<line x1="{x}" y1="{y}" x2="{x1}" y2="{y1}" stroke="{color}" stroke-width="{width}" '+(f'stroke-dasharray="{dash}"'if dash else '')+'/>')
    def r(self,x,y,w,h,f,stroke='none',sw=.20,rx=.0):
        self.h.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{f}" stroke="{stroke}" stroke-width="{sw}"/>')
    def dot(self,x,y,r,f,c='none',sw=.2):
        self.h.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{c}" stroke-width="{sw}"/>')
    def contour(self,loops,f='none',c=INK,sw=.15):
        d=' '.join('M'+' '.join('%.4f,%.4f'%(x,y)for x,y in pts)+'Z'for pts in loops)
        self.h.append(f'<path d="{d}" stroke="{c}" stroke-width="{sw}" fill="{f}" fill-rule="evenodd" stroke-linejoin="round"/>')
    def shape(self,g,*a):
        self.contour([ring.coords for p in pieces(g)for ring in [p.exterior,*p.interiors]],*a)
    def begin(self,x,y,s=1):self.h.append(f'<g transform="translate({x} {y}) scale({s})">')
    def end(self):self.h.append('</g>')
    def title(self,y,s):self.text(12,y,s,3.8,PETROL,True)
    def save(self,name,footer):
        self.line(12,279,198,279,LINE,.25)
        self.text(12,285,footer,2.62,MUTED)
        self.line(148,285,198,285,INK,.28)
        for x in range(148,199,10):self.line(x,283.9,x,286.1,INK,.22)
        self.text(173,282.98,'50 mm',2.22,MUTED,False,'middle')
        self.h.append('</svg>')
        (PRE/(name+'.svg')).write_text('\n'.join(self.h),encoding='utf8')
def plateview():
    a=Sheet('A1','定位板与固定点','两版壳体同形、轴心相同。正看，USB-C 上游口朝上。实线为切割中心，细十字为中心参考。')
    for j,v in enumerate('CS'):
        off=45+119*j
        a.title(off-5,v+'  /  '+('一体 PCB' if v=='C' else '主板 + 左列手焊架'))
        a.text(136,off-5,'1 ∶ 1     /     mm',2.65,MUTED,False,'end')
        a.begin(12,off)
        edge,cuts=plate_features(v)
        a.shape(edge,'#e9f3ee',INK,.2)
        for k,g in cuts:a.shape(g,'white',RUST if k in ['M2','H5_FREE'] else INK,.16)
        for i,(x,y)in enumerate(KEYS,1):
            a.line(x-1.3,y,x+1.3,y,LINE,.13);a.line(x,y-1.3,x,y+1.3,LINE,.13)
            a.text(x,y-2.1,'K'+str(i),2.28,PETROL,True,'middle')
        for i,(x,y,d)in enumerate(KNOBS,1):
            a.text(x,y-1.32,'E'+str(i),2.29,PETROL,True,'middle')
            a.line(x-1.2,y,x+1.2,y,LINE,.16);a.line(x,y-1.2,x,y+1.2,LINE,.16)
        for i,x,y in H[v]:
            a.dot(x,y,1.72 if i<=2 else 2.03,'none',RUST,.1)
            a.text(x,y+3.65 if i not in [8,9]else y-2.8,'H'+str(i),1.87,RUST,True,'middle')
        if v=='S':
            a.line(22.5,0,22.5,57.65,'#3698bd',.22,'1.1 1.1')
            a.text(120.36,5.25,'空',1.94,RUST,True,'middle')
        a.text(0,66,'125.70 × 93.80 × 1.50',3.5,INK,True)
        a.text(0,72,'K1–K12   □14.00    /    节距 19.05    /    圆角 R0.18',2.76)
        a.text(0,77.3,'E1–E4    12.45 × 12.58    /    两侧增宽至 13.20',2.76)
        a.text(0,82.6,'E3、E4 两侧灯孔 Ø3.2，中心距轴心 9.00。',2.76)
        a.text(0,87.9,'行槽 2 条，列槽 9 条，槽宽 1.08。',2.76)
        a.text(0,93.2,'第三行短槽局部扩宽，对应 L24。',2.76)
        a.end()
        a.text(145,off+2,'孔位',2.65,INK,True)
        a.text(171,off+2,'X',2.65,INK,True,'end')
        a.text(193,off+2,'Y',2.65,INK,True,'end')
        for i,x,y in (P['C']['holes'][:2] if v=='S' else [])+P[v]['holes']:
            yy=off+2+5.75*i
            a.line(145,yy-3.9,194,yy-3.9,LINE,.15)
            for xx,txt,an in [(145,'H'+str(i), 'start'),(171,f'{x:.2f}','end'),(193,f'{y:.2f}','end')]:
                a.text(xx,yy,txt,2.8,RUST if v=='S' and i==5 else INK,False,an)
        a.text(145,off+62,'从板框左上角起算',2.9,PETROL,True)
        a.text(145,off+67,'X 向右，Y 向下。',2.7)
        a.text(145,off+74,'先开 Ø2.28 通孔。',2.9)
        a.text(145,off+79,'90° 口，H1 / H2 为 Ø3.44。',2.9)
        a.text(145,off+85,('其余 Ø4.06，H5 除外。' if j else '其余 Ø4.06。'),2.8,RUST)
        a.text(145,off+90,('H5 Ø2.30 空孔，不沉。' if j else 'H1–H9 均配隔套。'),2.8,RUST)
    a.line(12,149,198,149,LINE,.25)
    a.text(12,269,'切割请用各版本的 DXF，机械图中位号、中心线和备注不参与加工。切后修方孔，去毛刺，单独加工沉头。',2.86)
    a.save('A1-两版定位板实尺','打印 A4，缩放设为 100%。用右侧标尺核对实际比例。')
def section():
    a=Sheet('A2','纵向堆叠与接口避让','剖面直接取自 C 版装配几何。读数单位 mm，Z0 为 PCB 正面。开口和间隙以制造文件为准。')
    g=assembly('C')
    def color(name):
        if name in ['壳','底']:return '#efd1c3'
        if name in ['定位板','板']:return '#569b8c' if name=='板' else '#b2dbd7'
        if name.startswith(('帽','钮')):return '#eda8bb'
        if '栓' in name or name.startswith('套'):return '#deae65'
        if name.startswith('轴'):return '#7d91a4'
        if name.startswith('线插'):return '#bfd2e3'
        return '#8b928c'
    def cut(y,origin,axis=1,scale=1.32):
        a.begin(*origin,scale)
        for name,obj in g.items():
            bounds=obj.bounding_box()
            if not bounds[axis]<y<bounds[axis+3]:continue
            trans=obj.rotate((90,0,0)) if axis==1 else obj.transform([[0,1,0,0],[0,0,-1,0],[1,0,0,0]])
            p=trans.slice(y).to_polygons()
            if p:a.contour(p,color(name),INK,.105)
        a.line(-6,0,131 if axis==1 else 99,0,'#1a6663',.16,'1.9 1.2')
        a.end()
    a.title(42,'01     X = 103.25     /     上游口与 E3')
    cut(103.25,(43.4,86),0,1.36)
    a.text(15,70,'J1',3,PETROL,True);a.text(95,44.8,'E3',3,PETROL,True)
    a.text(151,44.8,'E4',3,PETROL,True)
    a.text(13,113,'正面到轴尖 24.50。按下 0.80 后旋钮仍能转动。轴扁位与孔径先做试配，名义孔 Ø6.12。',3.05)
    a.title(125,'02     Y = 48.65     /     K9–K12 与下游 USB-A')
    cut(48.65,(18,157),1,1.215)
    a.text(13,181,'定位板距 PCB 3.50。轴体下壳从 14 mm 方孔插入，键帽向下 4 mm 后裙边到定位板还余 2.68。',3.05)
    a.title(194,'03     高度表与壳体开口')
    for x,y,c,name in [(13,201,'#efd1c3','壳体'),(44,201,'#eda8bb','帽与钮'),(78,201,'#b2dbd7','定位板'),(110,201,'#569b8c','PCB'),(137,201,'#7d91a4','轴体'),(166,201,'#bfd2e3','线头包胶')]:
        a.r(x,y-2.82,5.1,3.45,c,INK,.1,.34);a.text(x+7.2,y,name,2.8)
    for j,(n,z) in enumerate([('脚垫下表面','−14.10'),('底板与地板','−12.60 / −10.60'),('PCB 底 / 顶','−1.60 / 0'),('定位板底 / 顶','+3.50 / +5.00'),('上壳内顶 / 外顶','+8.45 / +10.80'),('键帽裙边','+11.68'),('E3 顶面','+28.58')]):
        yy=211+j*7.43
        a.line(13,yy+1.8,88,yy+1.8,LINE,.15);a.text(13,yy,n,2.95);a.text(88,yy,z,2.95,INK,True,'end')
    for j,t in enumerate(['装脚垫后外包络 134.30 × 102.40 × 42.68。','J1 上沿 USB-C，J2 右侧 USB-C，开口宽 15。','J3 右侧 USB-A，开口宽 18.9。三口均为底装。','J1 / J2 底唇 Z−7.72，窗顶 Z+1.55。','J3 浅槽底 Z−11.40，口心 Z−5.65。','J2 口沿前伸 0.48，优先 ≤12 宽直头。','装壳前用实际插头查全插深度与锁止。']):
        a.text(96,211+j*7.43,t,2.92,RUST if j==5 else INK,j==5)
    a.text(13,270,'名义尺寸不含打印误差、胶层、锡高和工艺收缩。剖面中线头和元件按空间包络简化。',2.9,MUTED)
    a.save('A2-装配剖面与接口','剖面放大显示，请按标注尺寸加工。')
def wiring():
    a=Sheet('A3','S 版手焊架  /  从背面看','沿竖轴翻面，USB 上游口仍在上方。图中主板在左、手焊架在右。左列按键由下向上串灯。')
    colors={'COL0':'#2157a0','SW1':'#955118','SW5':'#b47520','SW9':'#9a4369','GND':'#163036','V5':'#dc3930','DI9':'#019280','DI5':'#019280','DI1':'#019280','DI13':'#77399b'}
    def panel(cx,oy,rgb):
        a.begin(cx,oy,2.64)
        X=lambda x:33-x
        a.r(0,0,10.5,57.65,'#e0f1ee',PETROL,.13,.43);a.r(11,0,22,57.65,'#f4efdd',INK,.16,1.4)
        for i,x,y in H['S'][:2]:a.dot(X(x),y,1.15,'white',INK,.1)
        for x,y in REST[:2]:a.dot(X(x),y,1.45,'#e4d9cf',RUST,.12)
        for i in [1,5,9]:
            x,y=KEYS[i-1]
            a.dot(X(x),y,2.07,'white',INK,.13)
            a.r(X(x)-5.43,y+.82,11.2,5.88,'#e7e7df',MUTED,.13,.67)
            a.r(X(x)-1.36,y-6.42,2.72,2.68,'#fffdf5',MUTED,.11,.21)
            a.text(31.24,y+.55,('L'if rgb else 'K')+str(i),1.19,PETROL,True,'end')
            a.r(X(x)-1.52,y+2.60,2.05,2.30,'#decfc6',RUST,.11,.23)
        for n,c,d,p in LINES:
            if n.startswith(('SW','COL'))==rgb:continue
            d='M'+' '.join('%.3f,%.3f'%(X(u),v)for u,v,w in p)
            for col,s in [('white',.60),(colors[n],.31)]:
                a.h.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{s}" stroke-linejoin="round"/>')
        for k,(n,x,y,z) in NODES.items():
            if n.startswith(('SW','COL'))==rgb:continue
            p=k.split('.')[1];ref=k.split('.')[0]
            a.dot(X(x),y,.33,colors[n],INK,.055)
            if k[0]=='J':
                a.text(7.5,y+.36,ref+'.'+p+'   '+n,1.05,colors[n],True,'end')
            elif k[0]=='L':
                a.text(X(x)+(1.10 if int(p)>2 else -1.10),y+(.75 if p in ['1','4'] else -.33),p,1.0,colors[n],True,'middle')
            else:a.text(X(x),y-1.21,p,1.12,colors[n],True,'middle')
        a.end()
    a.title(41,'J5   /   轴座')
    a.text(110,41,'J6   /   灯珠',3.8,PETROL,True)
    panel(12,46,False);panel(110,46,True)
    a.text(12,205,'深蓝为 COL0 共线，2 脚依次接 SW1、SW5、SW9。',2.77)
    a.text(110,205,'红为 V5，黑为 GND，青为灯链，紫回 DI13。',2.77)
    a.title(216,'焊接顺序')
    for j,t in enumerate(['先在载架外给 2020 灯预焊 4 条细线，正面发光，背面看 1 脚在左下。线头穿两条长孔，灯心固定在窄桥。','灯的 1、2、3、4 脚分别为输出、地、输入、电源。V5 与 GND 并联，数据按 L9 → L5 → L1 的顺序串联。','J6.3 接 L9.3，L9.1 接 L5.3，L5.1 接 L1.3，L1.1 回 J6.4。勿把 J6.4 当作另一条输入。','给轴座焊尾预焊线，套入背面孔后点胶。灰红轮廓为柱和托台位置，导线交叉处须保留绝缘，避开柱顶。','A3 仅示 16 条连接关系。只按 A6 初裁 22 段，共 754 mm，含六根短尾，备线 1 m。']):
        a.text(12,225+j*8.15,'0'+str(j+1),3.03,PETROL,True);a.text(19,225+j*8.15,t,2.89)
    a.text(12,270,'本图示意接点关系，三维路径见 S 版手焊路径表。分支、初裁与每个灯脚的接法见 A6，避免重复裁线。',2.84,MUTED)
    a.save('A3-S版背面手焊接线','载架图按 2.64 倍放大。接头按实际背面针序编号。')
if __name__=='__main__':
    plateview();wiring();section()

