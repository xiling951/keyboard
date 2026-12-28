"""Additional print first-article measurements. Does not replace slicer or tolerance tests."""
from parts import *
from options import icon
from build import normalized
import io
def main():
    rows=[];letters=[];records=[]
    for v in 'CS':
        z=plate(v)
        file=OUT/v/'03-plate-1p50.stl'
        data=file.read_bytes()
        m=tm.load(io.BytesIO(data),file_type='stl',process=True,validate=False)
        assert m.is_volume and m.body_count==1
        assert abs(z.volume()-m.volume)<.06
        records.append([file.relative_to(OUT).as_posix(),round(m.volume*.00127,3),len(m.faces),hashlib.sha256(data).hexdigest()])
        for i,x,y in H[v][:2]:
            # STL axes: X normal, Y measured from the bottom. Test the lip and the through hole.
            for h,d in ((1.50,3.44),(0.,2.28)):
                xy=m.vertices[np.abs(m.vertices[:,2]-h)<.0001,:2]
                radii=np.linalg.norm(xy-(x,93.80-y),axis=1)
                assert (np.abs(radii-d/2)<1e-4).sum()>=60
            ref=0 if i==1 else 8
            u,w=KEYS[ref]
            e=fastener(x,y,5.18)
            mc=cap('pink',ref)[0].translate((u,w,-4))
            wall=u-7-(x+1.72)
            assert wall>.4 and (e^z).volume()<.00001
            vals=[e.min_gap(m,10)for m in (upper(v),mx_base(u,w),mc,spacer(x,y))]
            assert min(vals[:3])>.2
            rows.append((v,'H'+str(i),round(wall,3),.18,3.22,*np.round(vals[:3],3)))
    for series,folder in [('pink','F区'),('mint','数字'),('fruit','图案')]:
        for i in range(12):
            a=icon(i) if series=='fruit' else legends(series,i)
            # Morphological opening indicates how much paint-groove area survives a
            # round tool of that diameter. It is an indicator, not a slicer result.
            ratios=[a.buffer(-d*.5).buffer(d*.5).intersection(a).area/a.area*100 for d in (.25,.40,.50)]
            letters.append([folder,'K'+str(i+1),round(a.area,3),*np.round(ratios,2)])
    def out(name,header,items):
        with (CHECK/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
            a=csv.writer(f);a.writerow(header);a.writerows(items)
    out('浅沉头回读',['相对加工目录','实心 PETG g','面数','SHA256'],records)
    out('浅沉头验证',['板型','孔','口边到窗','头顶高于定位板','入柱','至面壳','至轴壳','至压到底键帽'],rows)
    out('字模细节',['键型','键号','凹字面积 mm²','直径0.25可到达 %','直径0.40可到达 %','直径0.50可到达 %'],letters)
    print('Shallow',rows)
    for series in ('F区','数字','图案'):
        print(series,*(min((r[k],r[1]) for r in letters if r[0]==series) for k in (3,4,5)))
if __name__=='__main__':main()
