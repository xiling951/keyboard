"""Check physical cross-sections of the delivered STL files. No G-code or hardware control.
All sections sampled at the centres of nominal 0.10 mm strata. Model axis is print Z.
"""
from parts import *
def layer(a):
    obj=M(mf.Mesh64(np.asarray(a.vertices).copy(),np.asarray(a.faces,dtype=np.uint64)))
    assert obj.status()==mf.Error.NoError and abs(a.volume-obj.volume())<.0001
    h=a.extents[2];n=math.ceil(round(h,5)*10.)
    total=0.;areas=[];peak=(.0,.0);det=[];lost=[0.,0.];missing=[]
    for j in range(n):
        t=j*.1;dh=min(h-t,.1);z=t+dh*.5
        s=obj.slice(z)
        A=s.area()
        if A<1e-7:missing.append(j);continue
        total+=A*dh;areas.append(A)
        for index,r in enumerate((.125,.20)):
            keep=s.offset(-r,quality=12).offset(r,quality=12)
            lost[index]+=max(0,A-keep.area())*dh
        if j:
            # Overhang projection outside a 45 degree self-support cone. Internal bridges
            # are listed too. Do not treat every overhang as a print failure.
            beyond=s-previous.offset(.101,quality=12)
            if not beyond.is_empty():
                area=beyond.area()
                peak=max(peak,(area,z))
                if area>.05:
                    for g in s.decompose():
                        if g.area()>.02 and (g^previous).area()<.00001:det.append([z,g.area()])
        previous=s
    assert not missing,missing
    return [n,round(areas[0],3),round(peak[0],3),round(peak[1],3),len(det),
            round(lost[0]/total*100,4),round(lost[1]/total*100,4),round(100*abs(total-a.volume)/a.volume,4)]
def main():
    paths=[*OUT.rglob('*.stl'),*(HERE/'照片选件').rglob('*.stl')]
    records=[]
    for file in sorted(paths):
        a=tm.load(file,process=True,validate=False)
        assert a.is_volume and a.is_winding_consistent
        out=layer(a)
        print(file.name,out,flush=True)
        records.append([file.relative_to(HERE).as_posix(),*out])
    with (CHECK/'逐层截面.csv').open('w',encoding='utf-8-sig',newline='')as f:
        c=csv.writer(f);c.writerow(['STL 路径','0.10 mm 层数','首层面积 mm²','悬空投影峰值 mm²','峰值高度 mm','新孤岛数','0.25 线宽损失 %','0.40 线宽损失 %','体积中点积分偏差 %']);c.writerows(records)
    print('Sections',len(records),sum(row[1] for row in records),sum(row[5] for row in records))
if __name__=='__main__':main()
