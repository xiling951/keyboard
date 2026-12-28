"""Write each print-ready mesh, grouped 3MF trays, DXF, assembly meshes, then verify."""
from parts import *
import io,zipfile
from xml.etree import ElementTree as et
def normalized(g,flip=False):
    a=toSTL(g)
    if flip:
        a.apply_transform(tm.transformations.rotation_matrix(pi,[1,0,0]))
    a.apply_translation(-a.bounds[0])
    return a
def write_stl(folder,name,g,qty=1,flip=False):
    folder=OUT/folder;folder.mkdir(exist_ok=True,parents=True)
    dst=folder/(name+'.stl')
    assert g.status()==mf.Error.NoError and len(g.decompose())==1 and g.volume()>0, name
    for eps in [0,.00003,.0003,.001,.002]:
        a=normalized(g.simplify(eps) if eps else g,flip)
        raw=a.export(file_type='stl')
        test=tm.load(io.BytesIO(raw),file_type='stl',process=True,validate=True)
        if test.is_volume and abs(test.volume-g.volume())<max(.06,g.volume()*.0001):break
    else:raise ValueError((name,test.euler_number,test.volume,g.volume()))
    dst.write_bytes(raw)
    print(name,round(test.volume,2),test.is_volume,eps,flush=True)
    report.append([dst.relative_to(OUT).as_posix(),qty,*np.round(test.extents,3),round(test.volume/1000,5),round(qty*test.volume*.00127,3),len(test.faces),eps,'PASS'])
    return test
def save3mf(dst,objects):
    # Native Core 3MF, distinct objects laid out on the bed, no slicer presets.
    model=et.Element('model',{'unit':'millimeter','xml:lang':'en-US','xmlns':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'})
    res=et.SubElement(model,'resources');build=et.SubElement(model,'build')
    for i,(name,a,x,y)in enumerate(objects,1):
        obj=et.SubElement(res,'object',{'id':str(i),'type':'model','name':name})
        me=et.SubElement(obj,'mesh');vs=et.SubElement(me,'vertices');fs=et.SubElement(me,'triangles')
        for xx,yy,zz in a.vertices:
            et.SubElement(vs,'vertex',dict(x=f'{xx+x:.8f}',y=f'{yy+y:.8f}',z=f'{zz:.8f}'))
        for u,v,w in a.faces:et.SubElement(fs,'triangle',dict(v1=str(u),v2=str(v),v3=str(w)))
        et.SubElement(build,'item',{'objectid':str(i)})
    with zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>''')
        z.writestr('_rels/.rels','''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>''')
        z.writestr('3D/3dmodel.model',et.tostring(model,encoding='utf-8',xml_declaration=True))
    check=tm.load_scene(dst)
    assert len(check.geometry)==len(objects)
    assert all(a.is_volume for a in check.geometry.values()),dst
def dxf(v):
    edge,loops=plate_features(v)
    out=[]
    def put(*p):out.extend(map(str,p))
    def polygon(g):
        xy=list(g.exterior.coords[:-1])
        put(0,'LWPOLYLINE',100,'AcDbEntity',8,'CUT',100,'AcDbPolyline',90,len(xy),70,1)
        for x,y in xy:put(10,f'{x:.6f}',20,f'{93.8-y:.6f}')
    put(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1015',9,'$INSUNITS',70,4,0,'ENDSEC')
    put(0,'SECTION',2,'TABLES',0,'TABLE',2,'LAYER',70,1,0,'LAYER',100,'AcDbSymbolTableRecord',100,'AcDbLayerTableRecord',2,'CUT',70,0,62,7,6,'CONTINUOUS',0,'ENDTAB',0,'ENDSEC')
    put(0,'SECTION',2,'ENTITIES')
    for n,g in loops:
        if n in ['M2','H5_FREE','LIGHT']:
            x0,y0,x1,y1=g.bounds
            put(0,'CIRCLE',100,'AcDbEntity',8,'CUT',100,'AcDbCircle',10,round((x0+x1)/2,6),20,round(93.8-(y0+y1)/2,6),30,0,40,round((x1-x0)/2,6))
        else:polygon(g)
    polygon(edge)
    put(0,'ENDSEC',0,'EOF')
    (OUT/v/'03-plate-1p50-then-countersink.dxf').write_text('\n'.join(out)+'\n',encoding='ascii')
report=[]
def build():
    for v in 'CS':
        write_stl(v,'01-top-shell',upper(v),flip=True)
        write_stl(v,'02-tray',base(v))
        write_stl(v,'03-plate-1p50',plate(v))
        dxf(v)
        a=write_stl(v,'04-spacer-3p50',spacer(),len(H[v]))
        save3mf(OUT/v/'04-spacers.3mf',[(f'H{h}',a,2+6*(i%3),2+6*(i//3)) for i,(h,x,y) in enumerate(H[v])])
    write_stl('S','05-left-hot-swap',wing(),flip=True)
    group=[]
    for n,i,qty,x,y in [('E1-E2',0,2,4,45),('E3',2,1,3,3),('E4',3,1,40,3)]:
        a=write_stl('旋钮',n,dial(i),qty)
        group.append((n,a,x,y))
        if qty>1:group.append(('E2',a,x+19,y))
    save3mf(OUT/'旋钮'/'四旋钮.3mf',group)
    for n,i,qty in [('E1-E2',0,2),('E3',2,1),('E4',3,1)]:
        write_stl('备选短扁位7',n+'-20F7',dial(i,True),qty)
    caps=[('pink','樱花粉F区'),('mint','薄荷数字区')]
    for series,folder in caps:
        group=[]
        for i in range(12):
            legend=CFG['colorways'][0 if series=='pink' else 1]['caps'][i]
            name='K%02d-'%(i+1)+legend.replace('><','pair')
            a=write_stl(folder,name,cap(series,i)[0])
            group.append((name,a,3+(i%4)*21,3+(2-i//4)*21))
        save3mf(OUT/folder/'12颗键帽.3mf',group)
        write_stl(folder,'badge-'+series,badge(series))
    write_stl('通用选件','badge-blank',badge('blank'))
    for w in [1.18,1.25,1.32]:
        write_stl('通用选件',f'blank-cap-{w:.2f}',cap_blank(1,w))
    group=[]
    for i,(name,g)in enumerate(coupons()):
        group.append((name,write_stl('试配',name,g),3+(i%3)*14,3+14*(i//3)))
    save3mf(OUT/'试配'/'六种孔试片.3mf',group)
    with (CHECK/'零件体积与回读.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['相对路径','用量','X mm','Y mm','Z mm','单件 cm³','整组实心 g@1.27','三角面','简化精度 mm','STL 有效实体'])
        w.writerows(report)
    for v in 'CS':
        for s,folder in caps:
            rows=[q for q in report if q[0].split('/')[0] in [v,'旋钮',folder]]
            print(v,folder,'volume',sum(a[5]*a[1] for a in rows),'mass',sum(a[6] for a in rows))
if __name__=='__main__':build()

