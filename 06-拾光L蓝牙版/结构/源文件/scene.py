"""Build metre-scaled Y-up GLB digital mockups directly from the manufacturable meshes.
Also store an intermediate mesh dictionary for the optional Blender/Cycles stills."""
from parts import *
from fit import assembly
from wiring import LINES,path_parts
TMP=PROJECT.parent/'_work'/'sgl'/'mech'/'visual'
TMP.mkdir(parents=True,exist_ok=True)
COL={
'pink':{'shell':'ffd9cd','tray':'fdd0c6','knob':'ffdcdb','keys':'ffbcd1','text':'7c3b62','tag':'49bdc9','mark':'114762','band':'c4839c'},
'mint':{'shell':'6bcbc4','tray':'6bcdc2','knob':'82cbd4','keys':'fbd2de','text':'764c68','tag':'eaded8','mark':'6c5263','band':'52b4cc'}}
BASE={'plate':'f8f6ed','metal':'c0c6cc','dial':'c4cbd4','bronze':'e4b965','white':'f4f4f3','pcb':'f9f5e9',
'chip':'282c35','leg':'adb9ba','brown':'c39a6f','socket':'2b3037','housing':'c3c8cb','body':'233033','cross':'814624','silk':'958b82',
'glow':'c1faea','glow2':'ffb3c9','insert':'e2f1f4','rubber':'474b50','wireGND':'313a48','wireV5':'da5440','wireDI':'5ec5c9',
'wireSW':'d9ae5a','wireCOL':'729bec','copper':'f3da9f','shield':'b6bbc4','black':'0e1b24','cyan':'1e9aa5'}
def port(v,i):
    x=P[v]['parts']['J2']['x']
    if i==3:
        shell=slab(0,4.85,13.1,13.7,-8.5,-2.8,.20)-slab(0,2.7,12.43,10.3,-8.23,-3.07,.1)
        shell+=slab(0,9.3,13.1,4.8,-2.95,-1.6,.16)
        tab=slab(0,2.68,11.9,8.26,-7.57,-5.91,.24)
    else:
        shell=slab(0,2.615,8.94,7.35,-4.86,-1.6,.30)
        hole=slab(0,0,8.37,2.60,-3,4,1.27).rotate((90,0,0)).translate((0,1.7,-3.23))
        shell-=hole;tab=slab(0,2.12,6.68,5.2,-3.55,-2.91,.22)
        shell=shell.translate((0,1.06-TC_REACH,0));tab=tab.translate((0,1.06-TC_REACH,0))
    for n,g in [('metal',shell),('insert' if i<3 else 'body',tab)]:
        if i>1:g=g.rotate((0,0,90)).translate((x,29.15 if i==2 else 48.65,0))
        else:g=g.translate((103.25,0,0))
        yield n,g
def collect(v,series,allparts):
    records=[]
    def put(group,name,material,g):
        if isinstance(g,list):
            a=tm.util.concatenate([toSTL(o) for o in g if not o.is_empty()])
        else:a=toSTL(g)
        records.append((group,name,material,a))
    def arr(n):return allparts[n]
    put(0,'底板','tray',arr('底'))
    put(-1,'壳栓','metal',[arr('壳栓'+str(i))for i in range(1,7)])
    put(-1,'脚垫','rubber',[arr('脚'+str(i))for i in range(1,7)])
    put(1,'主板','pcb',arr('板'))
    put(2,'定位板','plate',arr('定位板'))
    put(2,'垫高套','plate',[arr('套'+str(i))for i,x,y in H[v]])
    put(2,'沉头螺丝','bronze',[arr('栓'+str(i)) for i,x,y in H[v]])
    put(4,'面壳','shell',arr('壳'))
    put(0,'可换铭牌','tag',badge(series))
    put(0,'铭牌凹字','mark',solid(badge_shape(series).intersection(rect(47.,70.79,64,11.8)), -8.42,-8.01))
    for i,(x,y,d) in enumerate(KNOBS,1):
        put(1,'E%d 固定座'%i,'metal',arr('E%d'%i))
        put(1,'E%d D轴'%i,'metal',arr('柄%d'%i))
        g=arr('钮%d'%i)
        if i<3:
            put(5,'E%d 直纹'%i,'dial',g)
            put(5,'E%d 指示'%i,'text',solid(Polygon([(-.4,-7.16),(.4,-7.16),(.10,-3.86),(-.10,-3.86)]),26.73,27.02).translate((x,y,0)))
        elif i==3:put(5,'E3 指窝旋钮','knob',g)
        else:
            g1,g2=g.split_by_plane((0,0,1),16.55)
            put(5,'E4 菱纹旋钮','dial',g1)
            put(5,'E4 下环','band',g2)
    for i,(x,y)in enumerate(KEYS,1):
        put(1,'K%d 轴座'%i,'socket',arr('座'+str(i)))
        g1,g2=arr('轴'+str(i)).split_by_plane((0,0,1),5.93)
        put(3,'K%d 轴下壳'%i,'body',g2)
        put(3,'K%d 轴上盖'%i,'housing',g1)
        put(3,'K%d 十字'%i,'cross',arr('轴芯'+str(i)))
        key,ink=cap(series,i-1)
        put(5,'K%d 键帽'%i,'keys',key.translate((x,y,0)))
        put(5,'K%d 字符'%i,'text',ink.translate((x,y,0)))
    if v=='S':
        put(1,'左列载架','plate',arr('左架'))
        for j,(net,a,b,path) in enumerate(LINES):
            mat='wireV5' if net=='V5' else 'wire'+net.rstrip('0123456789')
            put(1,net+'-'+str(j+1),mat,path_parts(path))
    for i in range(1,4):
        for mat,g in port(v,i):put(1,'J'+str(i)+mat,mat,g)
    for name,item in connector_feet(v).items():put(1,name,'body' if '定位柱' in name else 'metal',item)
    fixed={'chip':[],'brown':[],'leg':[]}
    for ref,side,l,t,r,b,h in P[v]['bodies']:
        if ref[0] in 'KEJL' or ref=='U3':continue
        fixed['brown' if ref[0]=='C' else 'chip'].append(arr(ref))
    for mat,items in fixed.items():
        if items:put(1,mat,mat,items)
    # Thin antenna end above the open PCB notch. Omit antenna artwork, show package only.
    put(1,'C3 模组','body',slab(97.15,59.95,20,18,-2.42,-1.60,.15))
    put(1,'C3 屏蔽罩','shield',slab(100.18,59.95,13.16,15.8,-4.95,-2.42,.45))
    for i in range(1,25):
        k='L'+str(i)
        put(1,k,['glow','glow2'][i%2],arr(k))
    gold=[];leg=[]
    for p in P[v]['pads']:
        if not p['plated']:continue
        x,y,w,h=[p[c] for c in ('x','y','w','h')]
        g=(rect if p['form']=='rect' else oblong)(x,y,w,h)
        d=p['drill']
        if d:g=g.difference(oblong(x,y,*(d if isinstance(d,list)else [d,d])))
        for z in ([0,1] if p['z']==2 else [p['z']]):
            el=solid(g,*([0,.035] if z==0 else [-1.635,-1.6]))
            (gold if p['ref'][0]in 'EKTJ' else leg).append(el)
    put(1,'焊盘','bronze',gold);put(1,'焊脚','leg',leg)
    q=read('电路/'+v+'/layout.json')
    assert q['pads']==P[v]['pads'] and q['edge']==P[v]['edge']
    marks=[]
    for ref,z,x,y,u,w,d in q['silk']:
        if math.dist([x,y],[u,w])<.01:continue
        g=LineString([(x,y),(u,w)]).buffer(d/2,quad_segs=2)
        marks.append(solid(g,*([0,.012] if not z else [-1.612,-1.6])))
    put(1,'PCB线框','silk',marks)
    return records
def export(v,series,parts):
    files={};data=[];scene=tm.Scene()
    color={**BASE,**COL[series]}
    for idx,(grp,n,mat,a) in enumerate(parts):
        key='P%03d'%idx
        files[key+'v']=a.vertices.astype(np.float32)
        files[key+'f']=a.faces.astype(np.int32)
        data.append([key,grp,n,mat])
        rgb=list(bytes.fromhex(color[mat]))
        metal=.73 if mat in ['bronze','metal','dial','shield','leg'] else .04
        material=tm.visual.material.PBRMaterial(name=mat,baseColorFactor=rgb+[255],metallicFactor=metal,roughnessFactor=.34 if metal>.5 else .49)
        a.visual=tm.visual.texture.TextureVisuals(material=material)
        # Model units. The glTF uses metres and Y up.
        t=tm.transformations.rotation_matrix(-pi/2,(1,0,0))
        t[:3,:3]*=.001
        scene.add_geometry(a,geom_name=key+'-'+n,node_name=key+'-'+n,transform=t)
    dst=PRE/(v+'-'+COLORS[series]+'-装配.glb')
    scene.export(dst)
    readback=tm.load_scene(dst)
    assert len(readback.geometry)==len(parts)
    assert np.max(np.abs(readback.extents-np.array([.1343,.04268,.1024])))<.00045,readback.extents
    print('Read GLB',dst.name,len(data),readback.extents,flush=True)
    np.savez_compressed(TMP/(v+'-'+series+'.npz'),**files)
    (TMP/(v+'-'+series+'.json')).write_text(json.dumps(dict(materials=color,parts=data),ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':
    for v,series in [('C','pink'),('S','mint')]:
        if len(sys.argv)>1 and v not in sys.argv[1:]:continue
        ap=assembly(v)
        export(v,series,collect(v,series,ap))

