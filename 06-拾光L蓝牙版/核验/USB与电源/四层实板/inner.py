"""R5/G4 planar projections using archived Gerbers and audited CAD subsegments.
Python 3.11+, gerbonara & shapely. All writes local. No modification of input.
"""
import os,sys,csv,json,math,hashlib,subprocess
from pathlib import Path
from collections import defaultdict
import shapely as sh
from shapely.ops import substring
if not __debug__:raise SystemExit('Do not use -O')
out=Path(__file__).resolve().parent
root=out.parents[2]
if len(sys.argv)==1:
    for board in 'CS':
        subprocess.run([sys.executable,'-X','utf8','-B',str(Path(__file__).resolve()),board],check=True)
    raise SystemExit()
v=sys.argv[1]
assert v in ('C','S')
os.environ['SG12L_VARIANT']='full' if v=='C' else 'compact'
sys.dont_write_bytecode=True
sys.path.insert(0,str(root/'设计'))
import camcheck as cam
assert cam.NAME==('SG12L' if v=='C' else 'SG12L-S')
src=out.parent/v
dst=out/v;dst.mkdir(exist_ok=True)
def write(label,rows):
    with (dst/(label+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:csv.writer(f).writerows(rows)
def read(label):
    with (src/(label+'.csv')).open(encoding='utf-8-sig',newline='')as f:return list(csv.reader(f))[1:]
def f(x):return f"{x:.5f}"
origins=[['项目','文件','SHA256']]
def origin(k,p):origins.append([k,p.relative_to(root).as_posix(),cam.digest(p)])
origin('输入',root/'电路'/v/'layout.json')
origin('输入',root/'设计'/'camcheck.py')
for doc in ('USB逐段','端点比较'):origin('输入',src/(doc+'.csv'))
def archive(tag):
    c=cam.CAM(cam.NAME+'-project'+tag,reopened=True)
    c.layers()
    c.connection()
    assert not c.errors,c.errors
    h=cam.read(c.q/'CAM.json')
    assert h['gerber_sha256']==c.stats['gerber_sha256']
    assert h['layout_sha256']==c.stats['layout_sha256']
    assert not h['opens'] and not h['shorts'] and not h['floating']
    for n in ('HUM','HUP','HCM','HCP','HAM','HAP','HDM','HDP','HKM','HKP'):
        assert h[n]['reference_gap_mm']==c.stats[n]['reference_gap_mm']
    origin(tag,c.d/'Gerber.zip')
    for name in c.z.namelist():
        if name.endswith(('.G1','.G2','.GTL','.GBL','.GKO','.DRL')):
            origins.append([tag,name,hashlib.sha256(c.z.read(name)).hexdigest()])
    print(v,tag,h['gerber_sha256'],flush=True)
    return c
a=archive('R5')
b=archive('G4')
assert a.s==b.s and a.inner==[] and b.inner==['G1','G2']
s=b.s
deltas=[['回读几何','对称差面积/mm²']]
for k,left,right in [('板框',a.board,b.board),('钻孔',a.cut,b.cut),('GTL',a.layer['GTL'],b.layer['GTL']),('GBL',a.layer['GBL'],b.layer['GBL'])]:
    diff=left.symmetric_difference(right).area
    deltas.append([k,f'{diff:.9f}'])
    assert diff<1e-5,(k,diff)
write('输入摘要',origins)
g=[]
pins=[]
for n,x,y,d,h in s['vias']:pins.append((n,sh.Point(x,y),d/2,h/2,f'V({x:g},{y:g})'))
for p in s['pads']:
    if not (p['plated'] and p['drill']):continue
    h=p['drill']; h=h[0] if isinstance(h,list)else h
    pins.append((p['net'],sh.Point(p['x'],p['y']),p['w']/2,h/2,p['ref']+'.'+p['pin']))
def polygons(poly):
    if poly.is_empty:return
    if poly.geom_type=='Polygon':yield poly
    elif hasattr(poly,'geoms'):
        for part in poly.geoms:yield from polygons(part)
plane_rows=[['内层','地面积/mm²','面积占比','接地孔数','非地镀孔数','地孔0.020~0.085mm环全覆盖','最窄对异网圆孔余量/mm']]
for z,label in enumerate(b.inner):
    # Reconstruct largest plane directly from dark-clear geometry and physical drills.
    # Verify it against ground inferred by copper connectivity, then check hole polarity.
    plane=max(polygons(b.layer[label].difference(b.cut)),key=lambda x:x.area)
    assert plane.symmetric_difference(b.reference[z]).area<1e-6
    g.append(plane)
    sh.prepare(plane)
    passing=wrong=0; clearance=[]
    for n,centre,_,h,t in pins:
        if n=='GND':
            # Use the actual drill shape for oblong or round ground pads.
            part,= [q for q in b.through if q.covers(centre)]
            assert plane.covers(part.buffer(.085).difference(part.buffer(.020))),t
            passing+=1
        else:
            assert not plane.intersects(centre.buffer(h+.19)),t
            wrong+=1
            clearance.append(plane.distance(centre)-h)
    plane_rows.append([label,f(plane.area),f'{plane.area/b.board.area:.2%}',passing,wrong,'是',f(min(clearance))])
deltas.append(['G1↔G2地',f'{g[0].symmetric_difference(g[1]).area:.9f}'])
assert g[0].symmetric_difference(g[1]).area<1e-6
write('外层差分与双内层比对',deltas)
write('内地核对',plane_rows)
print(v,plane_rows[1:],deltas[1:],flush=True)
voids=[p for p in polygons(b.board.difference(g[0]))]
usb={'HUP','HUM','HCP','HCM','HAP','HAM','HDP','HDM','HKP','HKM','C3_DP','C3_DM'}
signal=[p for p in pins if p[0] in usb]
anti={}
group=defaultdict(list)
for n,c,r,h,k in signal:
    i,=[i for i,v0 in enumerate(voids)if v0.covers(c)]
    anti[k]=i
    group[i].append(k)
for i,labels in group.items():
    members=[k for n,c,r,h,k in pins if voids[i].covers(c)]
    print(v,labels,members,voids[i].bounds)
rows=[['孔位','网络','中心X','中心Y','孔径/mm','外层盘径/mm','中心至最近内地/mm','开窗内同域孔','最近跨层地孔','中心距/mm','孔邻域内地开窗号']]
for n,c,r,h,k in signal:
    d,t=min((c.distance(cc),t) for nn,cc,_,_,t in pins if nn=='GND')
    rows.append([k,n,c.x,c.y,2*h,2*r,f(c.distance(g[0])),' / '.join(t for nn,cc,_,_,t in pins if voids[anti[k]].covers(cc)),t,f(d),sorted(group).index(anti[k])+1])
write('USB避空',rows)
for (n,c,r,h,k),(nn,cc,rr,hh,kk) in [(x,y)for x in signal for y in signal if x[0].endswith('P') and y[0].endswith('M') and x[1].distance(y[1])<=3.5]:
    print(v,n,nn,'spacing',c.distance(cc),'bridge',sh.LineString([c,cc]).intersection(g[0]).length)

# Traverse exactly the same endpoint paths as the R5 audit. Do not re-count A/B tails.
both=[['路径','极性','平面长度/mm','过孔数','R5缺地/mm','G4缺地/mm','投影减少/mm','R5最长/mm','G4最长/mm','G4缺地段数','G4地覆盖','G4非本信号孔缺地/mm']]
sections=[['路径','极性','走线层','相邻地层','起点里程/mm','终点里程/mm','间断/mm','起点X','起点Y','终点X','终点Y','局部避空','同窗孔网','信号盘投影/mm','盘外/mm']]
parts=defaultdict(list)
for row in read('USB逐段'):
    tag,pol,idx,n,side,*values=row
    x,y,u,t,w,length,old=map(float,values)
    z='TB'.index(side[0]);via=len(side)>1
    seg=sh.LineString([(x,y),(u,t)]) if not via else sh.Point(x,y)
    if via:
        assert int(idx)==-1 and [x,y]==[u,t] and [n,x,y,.6,.3]in s['vias']
    else:
        net,layer,d,*q=s['tracks'][int(idx)]
        assert (net,layer,d)==(n,z,w)
        orig=sh.LineString([q[:2],q[2:]])
        assert orig.buffer(.000002).covers(seg)
        assert abs(seg.length-length)<.000006 and abs(seg.difference(a.reference[z]).length-old)<.000006
    parts[tag,pol].append((seg,n,z,via))
for pol in 'PM':
    parts['U3',pol]=parts['R前',pol]+parts['R后',pol]
for row in read('端点比较'):
    tag=row[0]
    for i,pol in enumerate('PM'):
        segments=parts[tag,pol]
        total=prior=0;change=0;defects=[]
        for seg,n,z,via in segments:
            if via:change+=1;continue
            prior+=seg.difference(a.reference[z]).length
            subgaps=[]
            for member in sh.get_parts(seg.difference(g[z])):
                if member.length<1e-7:continue
                j,k=sorted(seg.project(sh.Point(member.coords[zz])) for zz in(0,-1))
                subgaps.append((j,k))
            for j,k in sorted(subgaps):
                coords=list(substring(seg,j,k).coords)
                if defects and defects[-1][2]==z and abs(defects[-1][1]-total-j)<1e-6 and math.dist(defects[-1][3][-1],coords[0])<1e-6:
                    defects[-1][1]=total+k;defects[-1][3].extend(coords[1:])
                else:defects.append([total+j,total+k,z,coords,n])
            total+=seg.length
        assert abs(float(row[1+i])-total)<.00001 and change==int(row[4+i]) and abs(float(row[7+i])-prior)<.00001
        missing=sum(q-p for p,q,*_ in defects);longest=max([q-p for p,q,*_ in defects]or[0]);extra=0
        for start,end,z,coords,n in defects:
            geom=sh.LineString(coords)
            assert abs(geom.length-(end-start))<1e-6
            region,=[ix for ix,area in enumerate(voids) if area.covers(geom.interpolate(.5,normalized=True))]
            outside=geom.difference(voids[region].buffer(.00005)).length
            assert outside<.0001,(outside,tag,pol,n,geom.wkt)
            names=[u+' '+str(nn)for nn,c,_,_,u in pins if voids[region].covers(c)]
            candidates=[(c.distance(geom),t,c,r)for nn,c,r,h,t in signal if nn==n and anti[t]==region]
            onpad=0;mark='另孔'
            if candidates:
                d,t,c,r=min(candidates)
                if d<1e-6:
                    onpad=geom.intersection(c.buffer(r,quad_segs=96)).length;mark=t
            if mark=='另孔':
                extra+=geom.length
                print('additional gap',v,tag,pol,n,geom.wkt,names,flush=True)
            sections.append([tag,pol,'TB'[z],b.inner[z],f(start),f(end),f(geom.length),*[f(q) for q in(*coords[0],*coords[-1])],mark,' / '.join(names),f(onpad),f(geom.length-onpad)])
        both.append([tag,pol,f(total),change,f(prior),f(missing),f(prior-missing),row[9+i],f(longest),len(defects),f'{1-missing/total:.2%}',f(extra)])
write('同路径比对',both)
write('局部避空投影',sections)
bridges=[['孔1','网络1','孔2','网络2','中心距/mm','连线地长/mm','同一地避空域','地避空边缘间距/mm']]
for n,c,r,h,k in signal:
    for nn,cc,rr,hh,kk in pins:
        if c==cc or c.distance(cc)>3.5 or nn=='GND' or (nn in usb and k>=kk):continue
        j,=[i for i,v0 in enumerate(voids)if v0.covers(cc)]
        bridges.append([k,n,kk,nn,f(c.distance(cc)),f(sh.LineString([c,cc]).intersection(g[0]).length),'是'if anti[k]==j else '否',f(voids[anti[k]].distance(voids[j]))])
write('临近非地孔',bridges)
print(v,'PASS',len(both)-1,'endpoint rows,',len(sections)-1,'projected intervals,',sum(float(p[-1])for p in both[1:]),'mm away from own holes',flush=True)

# Illustration uses the physical reference plane and actual CAD centreline shapes only.
ink='#133e36';bg='#f5f4ed';green='#146554';gold='#ffca70';red='#df5e4e';blue='#4678cd';white='#ffffff'
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1520" height="1180" viewBox="0 0 1520 1180">','<style>text{font-family:"Microsoft YaHei",sans-serif}</style>']
def label(x,y,t,sz=20,color=ink,wt=500,align='start'):
    svg.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{sz}" font-weight="{wt}" fill="{color}">{t}</text>')
def box(x,y,w,h,col,r=0):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{col}"/>')
def dot(x,y,r,c,stroke=ink,sw=1.5):
    svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{c}" stroke="{stroke}" stroke-width="{sw}"/>')
box(0,0,1520,1180,bg);box(0,0,1520,133,ink)
label(46,56,'USB 局部回流投影   /   '+v+' 版 G4 实际光绘',36,white,700)
label(46,101,'顶视坐标，单位 mm。两层内地形状一致，绿色为地，奶白为孔及避空。正反走线均投到同一平面。',20,'#d1ede6')
for i,(c,t) in enumerate([(red,'D+'),(blue,'D−'),(gold,'相邻非地孔'),('#c4f2e4','地孔')]):
    pos=932+[0,98,196,386][i];dot(pos,49,9,c);label(pos+20,56,t,18,white)
j3=next(c.x for _,c,_,_,k in signal if k=='J3.2')
specs=[('J3  ·  USB-A 端子',j3-.9,48.65,8.2,
        '两数据脚间距 2.00。孔间无地，两脚共用局部避空。'),
       ('U1  ·  HKP 单边两次换层',92.1,32.33,6.25,
        '第一孔与'+(' E3A 'if v=='C'else' BLE_TX、E4A ')+'同窗。D− 留在背面。'),
       ('U3  ·  串阻前',101.36,26.7,4.55,
        '孔距 0.90。共用局部避空，右侧有接地过孔。'),
       ('U3  ·  串阻后',101,66.86,4.55,
        '孔距 1.50。孔中心连线上保留约 0.387 的地铜。')]
for i,(title,cx,cy,h,note) in enumerate(specs):
    ox=37+731*(i%2);oy=156+488*(i//2);sc=340/h
    left=ox+20;top=oy+57
    def X(x):return left+335+(x-cx)*sc
    def Y(y):return top+170+(y-cy)*sc
    def points(ls):return ' '.join(f'{X(x):.2f},{Y(y):.2f}' for x,y in ls.coords)
    area=sh.box(cx-335/sc,cy-h/2,cx+335/sc,cy+h/2)
    box(ox,oy,710,472,white,16);label(ox+20,oy+38,title,23,ink,700)
    label(ox+686,oy+36,f'中心 ({cx:.2f}, {cy:.2f})',16,ink,500,'end')
    box(left,top,670,340,'#f8f6ec')
    svg.append(f'<defs><clipPath id="tile{i}"><rect x="{left}" y="{top}" width="670" height="340"/></clipPath></defs><g clip-path="url(#tile{i})">')
    for polygon in polygons(area.intersection(g[0])):
        seq=[polygon.exterior,*polygon.interiors]
        ps=' '.join('M '+points(side)+' Z'for side in seq)
        svg.append(f'<path d="{ps}" fill="{green}" fill-rule="evenodd"/>')
    for n,z,w,x,y,xx,yy in s['tracks']:
        if n not in usb:continue
        line=sh.LineString([(x,y),(xx,yy)]).intersection(area)
        if line.length<1e-7:continue
        color=red if n.endswith('P')else blue
        svg.append(f'<polyline fill="none" points="{points(line)}" stroke="{color}" stroke-width="{w*sc:.2f}" stroke-linecap="round"/>')
        if z==0:svg.append(f'<polyline fill="none" points="{points(line)}" stroke="#fff" stroke-width="1.8" stroke-dasharray="5 4"/>')
    for n,c,r,dr,k in pins:
        if not area.covers(c):continue
        x=X(c.x);y=Y(c.y)
        cl=(red if n.endswith('P') else blue)if n in usb else '#c4f2e4'if n=='GND'else gold
        dot(x,y,dr*sc,cl)
        if n in usb:dot(x,y,r*sc,'none',cl,2)
    box(left+16,top+307,sc,4,white);label(left+18+sc,top+315,'1 mm',16,white,700)
    svg.append('</g>')
    label(ox+23,oy+440,note,20)
label(48,1154,'以圆圈表示 USB 焊盘和过孔，正面走线加白色虚线。该图未画全体元件和外层铺铜，不能据此投板或判断阻抗合规。',20)
svg.append('</svg>')
(dst/'内地与针脚.svg').write_text('\n'.join(svg)+'\n',encoding='utf8')


