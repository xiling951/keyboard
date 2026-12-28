"""Reference fan-out for S carrier. Centreline routes and optical/mechanical checks."""
from parts import *
from itertools import combinations
NODES={}
for p in P['C']['pads']:
    if p['ref'] in ['K1','K5','K9','L1','L5','L9'] and p['pin']:
        NODES[p['ref']+'.'+p['pin']]=(p['net'],p['x'],p['y'],-3.42 if p['ref'][0]=='K' else -.38)
for p in P['S']['pads']:
    if p['ref'] in ['J5','J6']:
        NODES[p['ref']+'.'+p['pin']]=(p['net'],p['x'],p['y'],-1.82)
LINES=[]
def wire(a,b,z,*via):
    n,x,y,h=NODES[a]
    m,u,v,k=NODES[b]
    assert m==n,(a,b,n,m)
    path=[(x,y,h),(x,y,z),*[(i,j,z) for i,j in via],(u,v,z),(u,v,k)]
    LINES.append((n,a,b,np.array(path)))
wire('K1.1','K5.1',-7.33,(17.25,16),(17.25,23.25))
wire('K5.1','K9.1',-7.33,(17.25,35),(17.25,42))
wire('K9.1','J5.4',-7.33,(22.65,47.42),(22.65,32.01))
wire('K1.2','J5.1',-8.03,(8.05,19.18),(15.89,26.25))
wire('K5.2','J5.2',-8.73,(10.3,28.92),(14.76,27.75))
wire('K9.2','J5.3',-9.42,(5.49,48.53),(5.49,37.1),(14.60,35.65),(17.42,29.25))
wire('J6.2','L9.4',-4.36,(15.6,44.20),(12.6,44.2))
wire('L9.4','L5.4',-4.36,(10.12,41.7),(10.12,25.26))
wire('L5.4','L1.4',-4.36,(10.12,22.65),(10.12,6.30))
wire('J6.1','L9.2',-5.15,(16.72,41.62))
wire('L9.2','L5.2',-5.15,(15.09,39.92),(15.09,25.24))
wire('L5.2','L1.2',-5.15,(15.09,21.02),(15.09,6.35))
wire('J6.3','L9.3',-5.91,(18.34,46.55),(9.48,46.55),(9.48,42.02))
wire('L9.1','L5.3',-5.92,(16.16,39.52),(16.16,26.36),(12.04,25.40))
wire('L5.1','L1.3',-5.92,(16.16,20.47),(16.16,7.05),(12.04,6.35))
wire('L1.1','J6.4',-6.66,(18.21,7.28),(18.21,14.10),(17.51,16.31),(17.51,22.84),(18.11,30),(17.55,35.09),(17.55,41.7),(20.62,46.11))
def tube(a,b,d=.54):
    t=np.array(b)-np.array(a);length=np.linalg.norm(t)
    m=tm.geometry.align_vectors([0,0,1],t/length)
    m[:3,3]=a
    return rod(0,0,d,0,length,12).transform(m[:3,:])
def path_parts(path,d=.54):
    return [tube(a,b,d)for a,b in zip(path,path[1:])]+[M.sphere(d/2,12).translate(p)for p in path[1:-1]]
def distance(p,q):
    """Distance between two finite 3D segments. Include boundary extrema."""
    a,b=p;c,d=q
    u,v=b-a,d-c
    f=np.stack([u,-v],axis=1)
    j,k=np.linalg.lstsq(f,c-a,rcond=None)[0]
    vals=[]
    if 0<=j<=1 and 0<=k<=1:vals.append(np.linalg.norm(a+j*u-c-k*v))
    for x,y,z in [(a,c,v),(b,c,v),(c,a,u),(d,a,u)]:
        vals.append(np.linalg.norm((x-y)-np.clip(np.dot(x-y,z)/np.dot(z,z),0,1)*z))
    return min(vals)
def inspect():
    from fit import assembly
    fixed=assembly('S')
    rows=[];near=100;within=[];breach=0
    omit=['L1','L5','L9']
    for (n,a,b,p),(m,e,f,q) in combinations(LINES,2):
        if n==m:continue
        gap=min(distance(t,h) for t in zip(p,p[1:]) for h in zip(q,q[1:]))-.54
        if gap<.03:print('wire',n,a,b,m,e,f,gap)
        near=min(near,gap)
    print('Inter-net gap',near)
    for n,a,b,path in LINES:
        g=add(path_parts(path))
        bounds=g.bounding_box()
        dmin=999.
        for ref,h in fixed.items():
            if ref in omit:continue
            r=h.bounding_box()
            if any(bounds[i]-r[i+3]>1 or r[i]-bounds[i+3]>1 for i in range(3)):continue
            if (ref=='板' and (a[0]=='J' or b[0]=='J')) or (ref.startswith('座') and ('K'+ref[1:] in [a.split('.')[0],b.split('.')[0]])):continue
            gap=g.min_gap(h,2.)
            if gap<.01:
                print('obstacle',a,b,ref,(g^h).volume())
                breach+=1
            dmin=min(dmin,gap)
        length=np.linalg.norm(np.diff(path,axis=0),axis=1).sum()
        rows.append([n,a,b,round(length,2),round(dmin,3),str(path.tolist())])
    print('Wire nominal',sum(r[3]for r in rows),'mm')
    if breach or near<0:raise ValueError('Review lead routes')
    with (CHECK/'S版手焊路径.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['网名','端一','端二','路径 mm','至其他结构 mm','正视基准 X Y Z 折线 mm'])
        writer.writerows(rows)
    (CHECK/'S版走线检查.txt').write_text(f'SG12L S 版 / 离线空间推算\nA3 仅示 {len(rows)} 条连接关系 / {len(NODES)} 接点 / 线外径 0.54 mm\n跨网导线最小间隔 {near:.3f} mm\n至非接点实体最小间隔 {min(r[4]for r in rows):.3f} mm\n按接线关系计长 {sum(r[3]for r in rows):.1f} mm，含共用段。只按 A6 的 S版分支裁线.csv 下料，初裁 22 段共 754 mm。\n未计去皮段、同网共焊点、焊锡弧面、绝缘收缩、弯曲半径与装拆余量。折线表示排布可用的空间，实际可改用弧线，合盖时须确认没有夹线。\n',encoding='utf-8-sig')
if __name__=='__main__':inspect()

