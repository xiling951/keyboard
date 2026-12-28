"""Photo-specific single-colour alternatives. Keep the base print packages unchanged."""
from parts import *
from build import normalized,save3mf
import io
OPT=HERE/'照片选件'
@lru_cache(None)
def slim():
    body=turned([(0,12.76),(5.48,12.76),(5.90,13.18),(5.90,13.67),(5.57,14.00),(5.0,14.00),(5.0,26.08),(4.7,26.38),(0,26.38)],144)
    notch=solid(Polygon([(-.44,-5.2),(.44,-5.2),(.18,-1.54),(-.18,-1.54)]),25.95,27.2)
    return (body-d_bore())-notch
@lru_cache(None)
def collar():
    # Smooth top with red paint above a diamond-knurled grip.
    body=turned([(0,13.20),(14.58,13.20),(15.04,13.66),(15.04,14.68),(15.4,14.93),(15.4,22.78),(15.96,23.1),(15.96,25.31),(15.38,25.53),(15.25,26.02),(14.92,26.75),(14.47,27.26),(13.87,27.71),(13.30,27.98),(12.62,28.14),(11.82,28.21),(0,28.21)],168)
    body+=knurl(14.91,22.97,80,16,.40,14,True)
    body+=knurl(23.12,25.24,84,16.32,.28)
    body-=rod(0,0,27.2,12.0,24.21,144)-rod(0,0,11.6,11,25,96)
    return body-d_bore()
def icon(i):
    if i==3:
        # Own generic ice-cream silhouette and two wafer grooves.
        top=disc(0,-2.46,3.55,28).intersection(box(-2,-5,2,-2.06))
        rim=rect(0,-1.95,4.17,.64,.25)
        base=Polygon([(-1.52,-1.52),(1.52,-1.52),(.13,1.44),(-.13,1.44)])
        return unary_union([top,rim,base])
    if i==7:
        leaf=af.scale(disc(0,0,2.5),1.3,.65)
        l=af.translate(af.rotate(leaf,34),-1.14,-1.92)
        r=af.translate(af.rotate(leaf,-41),1.09,-2.82)
        return unary_union([l,r,LineString([(-1.75,-2.25),(-.22,-1.18),(1.55,-3.05)]).buffer(.275),LineString([(-.20,-1.24),(.14,1.15)]).buffer(.28)])
    label=CFG['colorways'][1]['caps'][i]
    mark=text_shape(label,0,-1.70,2.78,5.55)
    if i==5:mark=mark.union(rect(0,1.12,3.45,.46,.18))
    return mark
@lru_cache(None)
def alt_cap(i):
    z=20.44-.22*(i//4)
    cutg=solid(icon(i),z-.62,z+1.2)^dish(z-.34)
    return cap_blank(i//4)-cutg,cutg-dish(z-.04)
def make():
    OPT.mkdir(exist_ok=True);rows=[];quant=[]
    def save(folder,n,g,qty=1):
        assert g.status()==mf.Error.NoError and len(g.decompose())==1
        d=OPT/folder;d.mkdir(exist_ok=True)
        dst=d/(n+'.stl')
        for eps in [0,.00003,.0003,.001]:
            a=normalized(g.simplify(eps) if eps else g)
            stream=a.export(file_type='stl')
            test=tm.load(io.BytesIO(stream),file_type='stl',process=True,validate=False)
            if test.is_volume and test.body_count==1 and abs(test.volume-g.volume())<.06:break
        else:raise ValueError(n)
        dst.write_bytes(stream)
        rows.append([str(dst.relative_to(OPT).as_posix()),qty,*np.round(test.extents,3),round(test.volume*.00127*qty,3),len(test.faces),hashlib.sha256(stream).hexdigest()])
        return test
    x=save('04-小旋钮','E1-E2-slim-D10',slim(),2)
    y=save('00-红环无窝','E3-red-ring',collar())
    save3mf(OPT/'04-小旋钮/两枚细钮.3mf',[('E1',x,4,4),('E2',x,26,4)])
    arr=[]
    for i,label in enumerate(['7','8','9','ice','4','5','6','leaf','1','2','3','0']):
        a=save('02-图案数字区',f'K{i+1:02d}-'+label,alt_cap(i)[0])
        arr.append((label,a,4+24*(i%4),4+24*(2-i//4)))
    save3mf(OPT/'02-图案数字区/12颗图案件帽.3mf',arr)
    # Intersect all alternatives against the original moving part envelope.
    for i,d in enumerate([11.8,11.8,32.64]):
        q=slim() if i<2 else collar()
        x,y,_=KNOBS[i]
        stud=ec_shaft(0,0)
        assert (q^stud).volume()<.0001
        sweep=rod(x,y,d,q.bounding_box()[2]-.8,q.bounding_box()[5])
        z=sweep.min_gap(upper('C'),5)
        assert z>1
        # Moving shape is entirely above installed switches. Test adjacent dials,
        # cap row and EC shoulder directly for plausible worst-case alignment.
        rest=q.translate((0,0,-.8)).min_gap(ec_body(0,0),5)
        adjacent=min(math.hypot(u-x,b-y)-(d+(37.4 if j==3 else dd))/2 for j,(u,b,dd) in enumerate(KNOBS)if i!=j)
        key=min(sweep.min_gap(alt_cap(j)[0].translate((u,b,0)),200) for j,(u,b) in enumerate(KEYS) if j%4==3)
        assert min(rest,adjacent,key)>.3
        quant.append([f'E{i+1}',d,round(z,3),round(rest,3),round(adjacent,3),round(key,3)])
    for i in range(12):
        q=alt_cap(i)[0]
        assert (q^mx_slider(0,0)).volume()<.0001
        assert q.translate((0,0,-4)).min_gap(mx_base(0,0),2)>.4
    with (OPT/'加工量与回读.csv').open('w',encoding='utf-8-sig',newline='')as f:
        a=csv.writer(f);a.writerow(['选件 STL','用量','宽','深','高','整组 g@1.27','面数','SHA256']);a.writerows(rows)
    with (OPT/'旋钮运动.csv').open('w',encoding='utf-8-sig',newline='')as f:
        a=csv.writer(f);a.writerow(['替换件','扫掠外径','压下0.8至面壳','压下0.8至座','邻钮最小平面缝','键帽侧最小间距']);a.writerows(quant)
    print('PASS',len(rows),'STLs',quant)
if __name__=='__main__':make()
