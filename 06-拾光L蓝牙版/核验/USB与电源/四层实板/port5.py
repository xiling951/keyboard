"""Inspect S J3 D- projection across PORT5 pair. Uses only archived copper and design geometry."""
from pathlib import Path
import os,sys,csv,itertools
import shapely as sh
import gerbonara as gb
d=Path(__file__).resolve().parent
root=d.parents[2]
sys.dont_write_bytecode=True
os.environ['SG12L_VARIANT']='compact'
sys.path.insert(0,str(root/'设计'))
import camcheck as cam
c=cam.CAM('SG12L-S-projectG4',reopened=True)
assert c.stats['gerber_sha256']=='0f0db9907b864afe24ea55711a4e503c6217f94f1fd9368ca0a45cc346472524'
adj=[]
for name in ('Gerber_InnerLayer1.G1','Gerber_InnerLayer2.G2'):
    layer=gb.GerberFile.from_string(c.z.read(name).decode('utf-8-sig'),filename=name)
    items=[p for ob in layer.objects for p in ob.to_primitives(unit=gb.MM)]
    copper=sh.Polygon()
    for sign,p in itertools.groupby(items,key=lambda q:q.polarity_dark):
        poly=cam.union(cam.geometry(q) for q in p)
        copper=copper.union(poly)if sign else copper.difference(poly)
    adj.append(max(cam.pieces(copper),key=lambda p:p.area))
assert adj[0].symmetric_difference(adj[1]).area<1e-6
g=adj[1]
cx=109.89
assert ['HAM',1,.25,cx,43.98,cx,41.36]in c.s['tracks']
via=[(109.2,42.4),(110.5,42.4)]
assert all(['PORT5',x,y,.6,.3]in c.s['vias']for x,y in via)
trial=sh.box(cx-.125,41.36,cx+.125,43.98)
missing=trial.difference(g)
depth=missing.bounds[3]-missing.bounds[1]
cross=sh.LineString(via).intersection(g).length
assert cross<1e-6
rows=[['相对HAM中心横移/mm','顶视X/mm','缺地长度/mm','区域首Y/mm','区域末Y/mm']]
for i in range(-25,26):
    x=cx+i*.005
    cut=sh.LineString([(x,41.36),(x,43.98)]).difference(g)
    rows.append([f'{x-cx:.3f}',f'{x:.3f}',f'{cut.length:.6f}',f'{cut.bounds[1]:.6f}',f'{cut.bounds[3]:.6f}'])
print('S',rows[1],rows[26],rows[-1],missing.area,depth,cross)
assert abs(float(rows[26][2])-.01965)<.00001
with (d/'S'/'PORT5横向扫描.csv').open('w',encoding='utf-8-sig',newline='')as out:csv.writer(out).writerows(rows)
report=['S 版 J3 D−。底面 0.25 mm 直线，顶视坐标，单位 mm。',
f'X={cx}，Y=41.36…43.98。相邻 G2 内地面，扣除非地过孔避空。',
f'中心线缺地 {rows[26][2]}，左缘 {rows[1][2]}，右缘 {rows[-1][2]}。',
f'宽度内无地投影面积 {missing.area:.6f} mm²，沿 Y 包络长度 {depth:.6f}。',
f'PORT5 两孔中心连线上的内地长度 {cross:.6f}。',
'上述为 Gerber 几何计算。微小开口受离散化和制造公差影响，不能解读为实物尺寸保证。']
(d/'S'/'PORT5检查.txt').write_text('\n'.join(report)+'\n',encoding='utf-8')
view=sh.box(107.55,41.58,111.16,43.22)
def X(x):return 44+290*(x-107.55)
def Y(y):return 144+290*(y-41.58)
def path(poly):
    return ' '.join('M'+' '.join(f'{X(x):.2f},{Y(y):.2f}' for x,y in ring.coords)+' Z'for p in cam.pieces(poly)for ring in (p.exterior,*p.interiors))
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1134" height="826" viewBox="0 0 1134 826">','<style>text{font-family:"Microsoft YaHei",sans-serif;fill:#133e36}</style>',
'<rect width="1134" height="826" fill="#f7f6ef"/>',
'<text x="44" y="57" font-size="32" font-weight="700">S 版 J3   /   D− 经过 PORT5 两孔之间</text>',
'<text x="44" y="104" font-size="21">底面线投影到 G2，顶视。绿色为内地，蓝色为 D−，红色为 D+，橙色为线宽内的缺地部分。</text>',
f'<path fill="#146554" fill-rule="evenodd" d="{path(view.intersection(g))}"/>']
for xx,col in ((107.99,'#d6544e'),(cx,'#3b70cb')):
    svg.append(f'<rect x="{X(xx-.125)}" y="144" width="72.5" height="475.6" fill="{col}"/>')
svg.extend([f'<path fill="#ffbb4c" d="{path(missing)}"/>',f'<line x1="{X(cx)}" y1="144" x2="{X(cx)}" y2="619.6" stroke="white" stroke-dasharray="5 5" stroke-width="2"/>'])
for x,y in via:
    svg.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="87" fill="none" stroke="#b57824" stroke-width="2"/><circle cx="{X(x)}" cy="{Y(y)}" r="43.5" fill="#ffcc77"/><text x="{X(x)}" y="{Y(y)+5}" text-anchor="middle" font-size="16" font-weight="700">PORT5</text>')
for i,t in enumerate(report[2:5]):svg.append(f'<text x="44" y="{669+43*i}" font-size="22">{t}</text>')
svg.append('<text x="44" y="798" font-size="18">尺寸单位 mm。此图来自光绘几何，外层只标出相关焊盘和数据线。未计算阻抗和眼图。</text></svg>')
(d/'S'/'PORT5避空.svg').write_text('\n'.join(svg),encoding='utf-8')
