"""Reference-specific scene variants. All visible custom pieces use delivered print geometry.
Adds measured cameras and colour splits to temporary Blender inputs only.
"""
from scene import *
from options import collar,slim,alt_cap
from measure import SAMPLES,fit
from scipy.spatial.transform import Rotation
def scene_option(style,collection):
    colors={**BASE,**COL['mint' if style in ('00','02','04') else 'pink']}
    if style=='03':
        colors.update(knob='87dfcd',dial='eeded1',band='ebc7bf',shell='f7dacd',tray='fed8ca',tag='3994bd')
    elif style=='04':
        colors.update(knob='5eb7ce',dial='c4d1da',band='3778a8',shell='69c0c5',tray='69c0c5',tag='399cba')
    else:
        colors.update(knob='f2f3ea',band='efdfd3',shell='79d8c6',tray='bce9e4',tag='f5ebdc',keys='f7c3d3' if style=='00' else 'eff6eb')
    colors.update(ring='af0b23',silver='cbd3d6',keyart='bc5862',fresh='486653',pearl='f5f7ee')
    records=[]
    def put(layer,name,mat,a):records.append((layer,name,mat,toSTL(a)))
    for layer,name,mat,g in collection:
        if style in ('03','04'):
            if layer==3 or (layer==5 and name.startswith('K')):continue
            if name=='E3 D轴' or name=='E3 指窝旋钮':
                x,y,_=KNOBS[2]
                f=ec_shaft(0,0) if name=='E3 D轴' else dial(2)
                put(layer,name,mat,f.rotate((0,0,54.)).translate((x,y,0)))
                continue
            if style=='04' and name[:2]in ('E1','E2') and layer==5:
                if name.endswith('直纹'):
                    i=int(name[1])-1;x,y,_=KNOBS[i]
                    put(5,name[:2]+' 细钮','silver',slim().translate((x,y,0)))
                    put(5,name[:2]+' 指示','text',solid(Polygon([(-.424,-4.90),(.424,-4.90),(.19,-1.55),(-.19,-1.55)]),25.96,26.18).translate((x,y,0)))
                continue
        if style in ('00','02'):
            if name=='E3 指窝旋钮':
                a=collar().translate((*KNOBS[2][:2],0))
                b,under=a.split_by_plane((0,0,1),23.05)
                top,ring=b.split_by_plane((0,0,1),25.32)
                put(5,'E3 下滚花','silver',under);put(5,'E3 红环','ring',ring);put(5,'E3 平顶','pearl',top)
                continue
            if name=='可换铭牌':
                put(layer,name,mat,badge('blank'));continue
            if name=='铭牌凹字':continue
            if style=='02' and layer==5 and name.startswith('K'):
                i=int(name.split(' ')[0][1:])-1
                if name.endswith('键帽'):
                    x,y=KEYS[i]
                    a,t=alt_cap(i)
                    put(5,name,'keys',a.translate((x,y,0)))
                    put(5,name+'字符','keyart' if i==3 else 'fresh' if i==7 else 'text',t.translate((x,y,0)))
                continue
        records.append((layer,name,mat,g))
    files={};meta=[];datas=dict(materials=colors,parts=meta,style=style)
    if style in SAMPLES:
        p=fit(*map(np.asarray,SAMPLES[style]))[0]
        # OpenCV measurement basis uses y down, z away. Camera in Blender looks down -Z.
        M=np.diag([1.,-1.,-1.])
        r=Rotation.from_rotvec(p[:3]).as_matrix()
        datas['R']=(M@r.T@M).tolist()
        datas['centre']=(-M@r.T@p[3:6]).tolist()
        datas['lens']=p[6]/907*36.
    for idx,(group,n,mat,g)in enumerate(records):
        key='P%03d'%idx
        files[key+'v']=g.vertices.astype(np.float32);files[key+'f']=g.faces.astype(np.int32)
        meta.append([key,group,n,mat])
    path=TMP/('C-photo'+style)
    np.savez_compressed(path.with_suffix('.npz'),**files)
    path.with_suffix('.json').write_text(json.dumps(datas,ensure_ascii=False),encoding='utf-8')
    print(path.name,len(records),'objects')
if __name__=='__main__':
    items=assembly('C')
    c1=collect('C','mint',items)
    c2=collect('C','pink',items)
    for s in ('00','02','03','04'):
        scene_option(s,c1 if s in ('00','02','04')else c2)
