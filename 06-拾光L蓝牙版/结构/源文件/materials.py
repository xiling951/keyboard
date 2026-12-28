"""Read exported STLs, estimate support, group physical colours onto 220 mm beds."""
from parts import *
from build import save3mf
PAINT=HERE/'分色排版'
PAINT.mkdir(exist_ok=True)
MAT=1.27
def geom_support(a):
    # If the downward normal is steeper than the 45 degree criterion,
    # drop a conservative straight column to bed. No occlusion subtraction.
    nz=a.face_normals[:,2]
    z=a.triangles_center[:,2]
    m=(nz<-.708)&(z>.055)
    area=-a.area_faces[m]*nz[m]
    h=z[m]
    gross=(area*h).sum()
    support=(area*(np.minimum(h,.30)+.20*np.maximum(h-.30,0))).sum()
    # Separate rectangular 4 mm brim rings, one 0.20 layer, rounded corners.
    dx,dy=a.extents[:2]
    brim=(8*(dx+dy)+math.pi*4**2)*.20
    return np.asarray([a.volume,gross,support,brim])*.001*MAT
def group(file,spec):
    series=[(p.stem+'-'+str(i+1),tm.load(p,process=True,validate=False),x,y) for i,(p,x,y)in enumerate(spec)]
    save3mf(PAINT/file,series)
    scene=tm.load_scene(PAINT/file,process=True,validate=False)
    m=list(scene.geometry.values())
    assert all(a.is_volume and a.body_count==1 for a in m)
    assert len(m)==len(spec)
    assert abs(sum(a.volume for _,a,_,_ in series)-sum(a.volume for a in m))<.001
    margin=np.min(np.minimum(scene.bounds[0][:2],220-scene.bounds[1][:2]))
    assert margin>4,(margin,file)
    minsep=min(np.max(np.abs(a.bounds.mean(axis=0)-b.bounds.mean(axis=0))[:2]-(a.extents+b.extents)[:2]/2)for a,b in itertools.combinations(m,2))
    assert minsep>8,(minsep,file)
    return [file,len(m),round(sum(a.volume for a in m)*.001*MAT,3),*np.round(scene.extents[:2],2),round(margin,2),round(minsep,2),hashlib.sha256((PAINT/file).read_bytes()).hexdigest()]
def grouping():
    allrows=[]
    for v in 'CS':
        p=OUT/v
        allrows.append(group(v+'-01-面壳与指窝.3mf',[(p/'01-top-shell.stl',8,8),(OUT/'旋钮/E3.stl',158,8)]))
        tray=[(p/'02-tray.stl',7,7),(p/'03-plate-1p50.stl',7,119)]
        for i in range(len(H[v])):tray.append((p/'04-spacer-3p50.stl',156+i%3*14,91+14*(i//3)))
        if v=='S':tray.append((p/'05-left-hot-swap.stl',156,8))
        allrows.append(group(v+'-02-透白底盒与定位板.3mf',tray))
    allrows.append(group('通用-03-银灰三钮.3mf',[(OUT/'旋钮/E4.stl',8,8),(OUT/'旋钮/E1-E2.stl',58,8),(OUT/'旋钮/E1-E2.stl',85,8)]))
    with (PAINT/'回读.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['文件','盘上零件数','实心 g','X 总宽','Y 总高','220 方床边缘留量','件间最小间距','SHA256']);w.writerows(allrows)
def run():
    grouping()
    rows=list(csv.DictReader((CHECK/'零件体积与回读.csv').open(encoding='utf-8-sig')))
    mass={};source={};dims={}
    for r in rows:
        k=r['相对路径'];reps=int(r['用量']);source[k]=reps
        a=tm.load(OUT/k,process=True,validate=False)
        mass[k]=geom_support(a)*reps
        dims[k]=a.extents
    test=tm.load_scene(HERE/'首件试装/K1-单键试装.3mf',process=True,validate=False)
    trial=sum(geom_support(a) for a in test.geometry.values())+sum(mass[k]for k in mass if k.startswith('试配/'))
    summary=[];material=[];family={}
    for v in 'CS':
        for color in ['樱花粉F区','薄荷数字区']:
            kit=[k for k in mass if k.split('/')[0]in (v,'旋钮',color)]
            assert sum(source[k] for k in kit)==29
            model,sraw,sup,brim=sum(mass[k]for k in kit)
            tmass=trial[0]+trial[2]+trial[3]
            total=model+sup+brim+tmass
            summary.append([v,color,*np.round([model,sraw,sup,brim,tmass,total,170-total],3)])
            for k in kit:
                col=['02 透白','01 机身色','03 银灰色','04 樱粉色','05 牌色'][1 if '01-top' in k or '/E3' in k else 2 if k.startswith('旋钮/') else 4 if '/badge-'in k else 3 if k.startswith(color+'/')else 0]
                material.append((v,color,col,k,source[k],*np.round(mass[k][[0,2,3]],3)))
    def write(path,header,body):
        with path.open('w',encoding='utf-8-sig',newline='')as f:
            w=csv.writer(f);w.writerow(header);w.writerows(body)
    write(PAINT/'各套用量.csv',['板型','键帽','成品实心 g','支撑柱全实体等效 g（仅供参考）','稀疏支撑估算 g','外圈估算 g','十件试装含支撑及外圈 g','合计估算 g','距170g余量 g'],summary)
    write(PAINT/'单色零件.csv',['板型','键帽','分色','原 STL','件数','成品实心 g','支撑估算 g','外圈估算 g'],sorted(material))
    for row in summary:print(row,flush=True)
    print('Trial',trial)
if __name__=='__main__':run()
