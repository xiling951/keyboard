"""Draw a visual index of the CSV diagnostics. Rebuild after inspect_paths.py."""
from pathlib import Path
import csv,math
def draw(v):
    folder=Path(__file__).resolve().parent/v
    def read(name):
        with (folder/(name+'.csv')).open(encoding='utf-8-sig',newline='') as file:return list(csv.reader(file))[1:]
    pairs={a[0]:a for a in read('端点比较')}
    rows=read('USB逐段');gaps=read('回流缺口')
    names=['J1A','J1B','J2A','J2B','J3','U1','U3']
    ink='#153f3c';red='#d15228';green='#087a67';blue='#315c9d';light='#e8ede7';sand='#f6f4ed'
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1620" height="1340" viewBox="0 0 1620 1340">',
         '<style>text{font-family:"Microsoft YaHei",sans-serif}</style>']
    def t(x,y,msg,size=22,color=ink,bold=400,anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{bold}" text-anchor="{anchor}">{msg}</text>')
    def rect(x,y,w,h,c,r=0):
        svg.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{r}" fill="{c}"/>')
    def ln(x1,y1,x2,y2,c,w=2):
        svg.append(f'<path d="M{x1:.3f} {y1:.3f}L{x2:.3f} {y2:.3f}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>')
    def circ(x,y,r,c):
        svg.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r}" fill="{c}"/>')
    rect(0,0,1620,1340,sand)
    rect(0,0,1620,132,ink)
    t(50,57,f"拾光 L12   /   {'C 整板' if v=='C' else 'S 备用版'}   ·   USB 走线回流核对",38,'white',700)
    t(52,101,"从 U2 对应焊盘中心起算。橙色表示走线正对的另一层没有接地铜。",23,"#cdeade")
    for j,(c,label) in enumerate([('#5dccb5','D+'),('#aacbff','D−'),('#ff8b69','非地投影'),('#f6de8d','换层孔')]):
        left=[924,1043,1165,1373][j];rect(left,58,22,22,c,4);t(left+33,78,label,23,'white')
    rect(38,154,690,1059,'white',22);rect(750,154,830,1059,'white',22)
    t(69,206,"顶视坐标   /   mm",26,ink,700)
    t(786,206,"端点长度与非地投影   /   mm",26,ink,700)
    def proj(x,y):return 122+(float(x)-85)*13,248+float(y)*13
    for x in [85,90,95,100,105,110,115,120,125]:
        l,top=proj(x,0);ln(l,top,l,1158,light,1.5);t(l,239,x,16,ink,400,'middle')
    for y in range(0,71,10):
        l,yy=proj(85,y);ln(l,yy,642,yy,light,1.5);t(94,yy+6,y,17,ink,400,'middle')
    sc=11.0;x0=910
    for d in range(0,46,5):
        x=x0+sc*d;ln(x,248,x,1158,light,1);t(x,239,d,16,ink,400,'middle')
    t(1482,239,"线长 / 缺口",16,ink,400,'middle')
    for a in rows:
        if a[0].endswith("共用"):continue
        if '→' not in a[4]:ln(*proj(a[5],a[6]),*proj(a[7],a[8]),green if a[1]=='P'else blue,2.65)
    # Mini-map projects the complete polyline of each gap, not just the gap's end chord.
    for a in read("非地线段"):
        ln(*proj(a[1],a[2]),*proj(a[3],a[4]),red,3.1)
    for a in rows:
        if '→' in a[4]:
            x,y=proj(*a[5:7]);circ(x,y,5.1,ink);circ(x,y,3.1,'#f6de8d')
    for x,y,label in [(103,4,"J1"),(102,22,"U2"),(119.6,30,"J2"),(114.4,50,"J3"),(86.1,31.1,"U1"),(104.9,65.4,"22 Ω"),(101,72,"U3")]:
        a,b=proj(x,y);t(a,b,label,20,ink,700,'middle')
    for j,name in enumerate(names):
        header=279+130*j
        k=pairs[name]
        desc={"J1A":"J1 A 组","J1B":"J1 B 组","J2A":"J2 A 组","J2B":"J2 B 组","J3":"J3 USB-A","U1":"U1 键盘","U3":"U3 下载"}[name]
        t(788,header,desc,21,ink,700)
        t(1540,header,f" P − M  {float(k[3]):+.4f}     /     换层 {k[4]}、{k[5]} 次",18,ink,400,'end')
        for q,pol in enumerate('PM'):
            y=header+20+32*q
            t(825,y+14,"D+" if q==0 else "D−",18,green if q==0 else blue,700)
            rect(x0,y,sc*float(k[1+q]),16,green if q==0 else blue,2)
            for a in gaps:
                if a[:2]==[name,pol]:rect(x0+sc*float(a[3]),y,sc*float(a[5]),16,red)
            pos=0
            for a in rows:
                if a[1]!=pol or a[0] not in (['R前','R后'] if name=='U3' else [name]):continue
                if '→' in a[4]:
                    circ(x0+sc*pos,y+8,6.6,ink);circ(x0+sc*pos,y+8,4.5,'#f6de8d')
                pos+=float(a[10])
            assert abs(pos-float(k[1+q]))<.0003
            t(1545,y+14,f"{float(k[1+q]):.2f} / {float(k[7+q]):.2f}",17,ink,400,'end')
    t(52,1262,"J1、J2 的 A 和 B 代表两组插接触点。图示仅按平面走线计长，U3 两段在图中相接，未计串阻焊盘间距。",22,ink,700)
    t(52,1301,"非地投影含通孔和信号自身焊盘等区域，不直接代表失效。实际回流还受同面铺铜、旁侧地孔和配对线影响。",21)
    svg.append('</svg>')
    (folder/'回流核对图.svg').write_text('\n'.join(svg)+'\n',encoding='utf8')
    print('PASS',v,'visual index checked against numerical lengths')
if __name__=="__main__":
    for v in 'CS':draw(v)
