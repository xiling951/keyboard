"""Read exported meshes and mm DXF back independently, check solids, web widths and counts."""
from parts import *
sys.path.append(str(PROJECT.parent/'_work'/'sgl'/'mech'))
import ezdxf
import struct,zipfile
from xml.etree import ElementTree as ET
def check():
    notes=[];entries=[];vols={}
    def note(s):
        notes.append(s)
        print(s,flush=True)
    note('拾光 SG12L  /  成品加工文件二次回读')
    note('单位 mm。按 STL 二进制顶点重新合并，禁止自动修模。3MF 使用毫米单位，逐件检查并核对数量和总体积。')
    rows=list(csv.DictReader((CHECK/'零件体积与回读.csv').open(encoding='utf-8-sig')))
    paths={row['相对路径']:row for row in rows}
    assert len(paths)==51
    def addrow(f,n,stat):
        entries.append((f.relative_to(OUT).as_posix(),n,stat,hashlib.sha256(f.read_bytes()).hexdigest()))
    for file in sorted(OUT.rglob('*.stl')):
        key=file.relative_to(OUT).as_posix()
        data=file.read_bytes()
        count=struct.unpack_from('<I',data,80)[0]
        assert len(data)==84+count*50,key
        a=tm.load(file,process=True,validate=False)
        assert len(a.faces)==count and a.is_volume and a.body_count==1 and a.nondegenerate_faces(height=1e-8).all(),key
        assert abs(a.bounds[0]).max()<.0001,key
        row=paths[key]
        assert abs(a.volume/1000.-float(row['单件 cm³']))<.000006,key
        assert max(abs(a.extents[i]-float(row[k+' mm']))for i,k in enumerate('XYZ'))<.00051,key
        vols[key]=a.volume/1000.
        addrow(file,1,'单一闭合实体')
    assert set(paths)==set(vols)
    note(f'{len(vols)} 个 STL 通过。面数、绕序、封闭性、非退化面、单一连通体、原点、实心体积与包围尺寸符合清单。')
    trays=0;objs=0
    for file in sorted(OUT.rglob('*.3mf')):
        with zipfile.ZipFile(file)as z:
            assert z.testzip() is None and ET.fromstring(z.read('3D/3dmodel.model')).attrib['unit']=='millimeter'
        s=tm.load_scene(file,process=True,validate=False)
        folder=file.parent.name
        members=[f for f in vols if f.split('/')[0]==folder and ('spacer' in f if folder in 'CS' else not 'badge' in f)]
        models=list(s.geometry.values())
        assert len(models)==sum(int(paths[f]['用量'])for f in members)
        assert all(a.is_volume and a.body_count==1 for a in models)
        assert abs(sum(a.volume for a in models)*.001-sum(int(paths[f]['用量'])*vols[f] for f in members))<.00001,file
        for a,b in itertools.combinations(models,2):
            assert np.max(np.abs(a.bounds.mean(axis=0)-b.bounds.mean(axis=0))[:2]-(a.extents+b.extents)[:2]/2)>1.,file
        addrow(file,len(models),'完整排版')
        trays+=1;objs+=len(models)
    assert trays==6
    note(f'{trays} 个 3MF 共 {objs} 个零件通过。每套排版独立，物件包围框的平面间距均大于 1.0。')
    for v in 'CS':
        file=next((OUT/v).glob('*.dxf'))
        doc=ezdxf.readfile(file)
        assert doc.header['$INSUNITS']==4 and not doc.audit().has_errors
        ref,cuts=plate_features(v)
        compare=cuts+[('FRAME',ref)]
        decoded=[]
        for e in doc.modelspace():
            assert e.dxf.layer=='CUT'
            if e.dxftype()=='CIRCLE':
                x,y,_=e.dxf.center
                g=disc(x,93.80-y,2*e.dxf.radius)
            else:
                assert e.dxftype()=='LWPOLYLINE' and e.closed
                g=Polygon([(x,93.8-y)for x,y in e.get_points('xy')])
            assert g.is_valid
            decoded.append(g)
        assert len(decoded)==len(compare)==41
        errs=[a.hausdorff_distance(b) for a,(n,b) in zip(decoded,compare)]
        assert max(errs)<.00001
        loops=decoded[:-1];frame=decoded[-1]
        assert all(frame.contains(a)for a in loops)
        near=min(a.distance(b) for a,b in itertools.combinations(loops,2))
        border=min(a.distance(frame.boundary)for a in loops)
        assert near>.799 and border>.709
        assert sum(n=='MX' for n,g in cuts)==12 and len(frame.interiors)==0
        lips=[min(disc(x,y,3.44 if i<=2 else 4.06).distance(g)for n,g in cuts if n not in ('M2','H5_FREE')) for i,x,y in H[v]]
        assert min(lips[:2])>.429 and min(lips)>.40
        if v=='C':note(f'    C 版 H5 沉口至 E2 开口余料 {lips[4]:.3f}，手工限深。')
        addrow(file,41,'外框 1 加内孔 40')
        note(f'{v} 定位板 DXF 通过。41 个闭合轮廓，最大边界偏差 {max(errs):.7f}。孔间最细桥 {near:.3f}，到板边最小 {border:.3f}。')
        note(f'    H1、H2 采用 Ø3.44 浅沉头， 靠轴窗的表层余料 {lips[0]:.3f}、{lips[1]:.3f}。仅沉头上缘，通孔深处更宽。用 Ø3.8 头，限制深度，不要扩成 Ø4.5。')
        for folder in ['樱花粉F区','薄荷数字区']:
            vol=sum(vols[f]*int(paths[f]['用量'])for f in paths if f.split('/')[0]in [v,'旋钮',folder])
            note(f'    {folder} 一套 {vol:.3f} cm³，按 1.27 g/cm³ 实心约 {vol*1.27:.2f} g。')
    assert len(entries)==59
    with (CHECK/'加工文件索引.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['加工目录下的路径','文件内个数','回读','SHA256']);w.writerows(entries)
    note('结果  PASS，共 59 份拓扑或几何检查。此处不代替切片、材料收缩、螺钉夹紧强度及实物试插。')
    (CHECK/'加工文件复核.txt').write_text('\n'.join(notes)+'\n',encoding='utf-8-sig')
if __name__=='__main__':check()
