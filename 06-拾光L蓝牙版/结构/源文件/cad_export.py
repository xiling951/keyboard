"""Create analytical SG12L STEP assemblies from project's dimensions and R5 CAM. No Blender."""
from cad_kernel import *
from types import FunctionType,SimpleNamespace
from functools import lru_cache
from cad_sources import board_source
import scene
import traceback
OUT=HERE/'MCAD';OUT.mkdir(exist_ok=True)
def d_bore():
    d=rod(0,0,6.12,15.15,24.50)-slab(0,-5.56,10,8,14.5,25)
    return rod(0,0,8.35,11,15.25)+d
def ec_shaft(x,y,travel=0):
    shaft=rod(0,0,6,11.5,24.5)-slab(0,-5.5,10,8,14.5,25)
    return shaft.translate((x,y,-travel))
def grip(start,end,teeth,R,depth,steps=1,diamond=False):
    if diamond:return rod(0,0,2*R,start,end)
    return solid(Polygon([((R-depth*(i%2))*math.cos(i*math.pi/teeth),(R-depth*(i%2))*math.sin(i*math.pi/teeth)) for i in range(2*teeth)]),start,end)
def cap_blank(row,width=1.25):
    # Same shell profile. Merge stem and cavity before carving the socket.
    z=20.44-.22*row
    body=rrloft(0,0,[(11.68,17.54,17.54,1.28),(11.86,17.9,17.9,1.46),(z+.17,14.66,14.66,2.04),(z+.44,14.43,14.43,2.05),(z+.65,14.04,14.04,2.07),(z+.74,13.62,13.62,2.12)])
    cavity=rrloft(0,0,[(10,16.7,16.7,.97),(11.68,16.38,16.38,1.12),(z-1.68,13.59,13.59,1.56),(z-1.42,13.25,13.25,1.57)])
    return ((body-cavity)+rod(0,0,5.56,11.68,z-.90))-solid(P.cross(width=width),10.7,15.0)-dish(z)
def dish(z):
    return rod(0,0,116,-18,18).rotate((90,0,0)).translate((0,0,z+58))
def keycap(row,i,style):
    z=20.44-.22*row
    blank=K.cap_blank(row)
    chars=solid(P.legends(style,i),z-.64,z+1.25)^dish(z-.34)
    return blank-chars,chars-dish(z-.04)
def linked():
    # Bind only local primitive functions to an OCCT backend. Original part
    # definitions and state are untouched, common dimensions live in parts.py.
    use=dict(vars(P))
    use.update({k:globals()[k] for k in ('slab','solid','rod','add','cut','rrloft','rounded_block','turned','ec_shaft','d_bore','dish')})
    use.update(knurl=grip,cap_blank=lru_cache(None)(cap_blank),M=SimpleNamespace(sphere=lambda r,n:sphere(0.,0.,0.,r)))
    funcs=['pilot','countersink','ua_recess','base','port_holes','upper','badge','spacer','index_notch',
        'dial','rect_pin','socket_at','mx_base','mx_slider','ec_body','fastener','connector_feet','port']
    for k in funcs:
        g=getattr(P,k)if k!='port'else scene.port
        h=getattr(g,'__wrapped__',g)
        use[k]=FunctionType(h.__code__,use,k,h.__defaults__)
    return SimpleNamespace(**use)
K=linked()
def plate(v):
    edge,holes=P.plate_features(v)
    cutters=[]
    for typ,g in holes:
        x,y,w,h=g.bounds;w-=x;h-=y;x+=w/2;y+=h/2
        if typ=='MX':c=slab(x,y,w,h,3.35,5.25,.18)
        elif typ in ('M2','LIGHT','H5_FREE'):c=rod(x,y,w,3.35,5.25)
        elif 'SLOT' in typ and (abs(h-1.08)<1e-4 or abs(w-1.08)<1e-4):c=punch(x,y,w,h,3.35,5.25)
        else:c=solid(g,3.35,5.25)
        cutters.append(c)
    part=cut(solid(edge,3.5,5.),cutters)
    return cut(part,[K.countersink(x,y,5+(.31 if i<=2 else 0),False)for i,x,y in P.H[v]])
def wing():
    stock=slab(11,28.825,22,57.65,-1.6,0,1.6)
    cutters=[];rails=[]
    for x,y in P.KEYS[::4]:
        for u,v,d in [(0,0,4.14),(-5.08,0,1.92),(5.08,0,1.92),(3.81,2.54,3.10),(-2.54,5.08,3.10)]:
            cutters.append(rod(x+u,y+v,d,-2.,1.))
        for dx in (-1,1):cutters.append(slab(x+dx*1.06,y-5.08,1.4,3.3,-2,1,.22))
        cutters.append(slab(x,y-5.08,3.1,2.44,-.14,1,.22))
        for a,b in [(-1.32,4.6),(2.24,3.34)]:cutters.append(rod(x+a,y+b,1.25,-1.90,-1.36))
        for a,b,w in [(.10,7.48,7.40),(-3.53,2.00,2.25),(3.14,.16,1.35)]:rails.append(slab(x+a,y+b,w,.84,-2.84,-1.5,.20))
    for i,x,y in P.H['S'][:2]:cutters.append(rod(x,y,2.30,-2,1))
    return add([cut(stock,cutters),*rails])
def bare(v,holes):
    board=solid(P.BOARDS[v],-1.60,0)
    tools=[punch(*r)for r in holes]
    for x,y,u,w,d in P.P[v]['slots']:tools.append(punch((x+u)/2,(y+w)/2,abs(x-u)+d,abs(y-w)+d))
    return cut(board,tools)
def register(v,doc):
    # Keep each removable part as a named component. Physical copies reuse a master.
    style='pink' if v=='C'else 'mint'
    put=doc.put
    print(v,'housing',flush=True)
    g='01_Enclosure'
    put(g,'Tray_USB_A_step_0p80','tray',K.base(v))
    put(g,'L_Frame','shell',K.upper(v))
    put(g,'Locator_Plate_1p50','plate',plate(v))
    if v=='S':put(g,'Left_hot_swap_bridge','plate',wing())
    put(g,'Tag_removable','tag',K.badge(style))
    ink=P.badge_shape(style).intersection(P.rect(47,70.79,64,11.80))
    put(g,'Tag_fill','mark',solid(ink,-8.42,-8.01))
    print(v,'mounts',flush=True)
    g='02_Fasteners';seat=K.spacer();screw=K.fastener(0,0,0);reverse=K.fastener(0,0,0,True);foot=rod(0,0,8,P.TRAY-1.50,P.TRAY)
    for i,x,y in P.H[v]:
        put(g,'H%d_sleeve'%i,'plate',seat,(x,y,0),'Sleeve_3p50')
        put(g,'H%d_screw'%i,'bronze',screw,(x,y,5.18 if i<=2 else 4.87),'ST2x10_top')
    for i,(x,y)in enumerate(P.BACK,1):put(g,'Rear_%d'%i,'metal',reverse,(x,y,-12.47),'ST2x10_bottom')
    for i,(x,y)in enumerate(P.FEET,1):put(g,'Foot_%d'%i,'rubber',foot,(x,y,0),'Rubber_D8')
    print(v,'switches',flush=True)
    g='03_Keys'
    socket=K.socket_at(0,0);mx=K.mx_base(0,0);slide=K.mx_slider(0,0)
    for i,(x,y)in enumerate(P.KEYS,1):
        o=(x,y,0);k='K%02d_'%i
        put(g,k+'socket','socket',socket,o,'Hot_swap')
        put(g,k+'switch','housing',mx,o,'MX_fixed')
        put(g,k+'stem','cross',slide,o,'MX_stem')
        print(k,'legends',flush=True)
        body,ink=keycap((i-1)//4,i-1,style)
        put(g,k+'cap','keys',body,o);put(g,k+'fill','text',ink,o)
    print(v,'rotaries',flush=True)
    g='04_Dials';seat=K.ec_body(0,0);shaft=K.ec_shaft(0,0)
    for i,(x,y,d)in enumerate(P.KNOBS,1):
        o=(x,y,0);k='E%d_'%i
        put(g,k+'seat','metal',seat,o,'EC11_fixed')
        put(g,k+'shaft','metal',shaft,o,'EC11_D6')
        print(k,'dial',flush=True)
        knob=K.dial(i-1)
        if i==4:
            split_tool=slab(0,0,50,50,0,16.55)
            put(g,'E4_ring','band',knob^split_tool,o);put(g,'E4_grip_envelope','dial',knob-split_tool,o)
        else:put(g,k+'knob','knob' if i==3 else 'dial',knob,o,('D15_pointer'if i<=2 else 'D32_dish'))
        if i<=2:put(g,k+'index','text',solid(Polygon([(-.4,-7.16),(.4,-7.16),(.10,-3.86),(-.10,-3.86)]),26.73,27.02),o,'Knob_mark')
    print(v,'ports',flush=True)
    g='05_USB';feet=K.connector_feet(v)
    for i in range(1,4):
        for mat,geom in K.port(v,i):put(g,f'J{i}_'+mat,mat,geom)
    for name,shape in feet.items():
        key=name[:2] + ('_shield' if '壳脚' in name else '_pins')
        put(g,key,'body'if '定位柱'in name else'metal',shape)
    g='06_Population'
    for ref,side,l,t,r,b,h in P.P[v]['bodies']:
        if ref[0] in 'KEJ' or ref=='U3':continue
        a,z=(-1.6-h,-1.6)if side else(0.,h)
        mat='glow'if ref[0]=='L'else'brown'if ref[0]=='C'else'chip'
        put(g,ref,mat,slab((l+r)/2,(t+b)/2,r-l,b-t,a,z))
    put(g,'U3_module','body',slab(97.15,59.95,20,18,-2.42,-1.60,.15))
    put(g,'U3_shield','shield',slab(100.18,59.95,13.16,15.8,-4.95,-2.42,.45))
    for p in P.P[v]['pads']:
        if p['ref'].startswith('TP') or p['ref'] in ('J4','J5','J6'):
            a,z=(-1.635,-1.6) if p['z']==1 else (0,.035)
            fn=punch if p['form']!='rect' else slab
            put(g,p['ref']+'_land'+p['pin'],'bronze',fn(p['x'],p['y'],p['w'],p['h'],a,z))
    if v=='S':
        for i in (1,5,9):
            x,y=P.KEYS[i-1];put(g,f'L{i}_wired','glow',slab(x,y-5.08,2.14,2.14,-.14,.81,.08))
        print(v,'wires',flush=True)
        harness(put)
def harness(put):
    # One STEP part per A6 cut. T-joins occupy the full 0.90 mm local ball
    # checked by branches.py. Near each T, taper to a 0.24 mm stripped tip.
    # This visual convention does not specify conductor or solder dimensions.
    with (HERE/'核验'/'S版分支裁线.csv').open(encoding='utf-8-sig') as f:
        cuts=list(csv.reader(f))[1:]
    assert len(cuts)==22
    joins={};rays={}
    for net,a,b,tag,_,_,pts in cuts:
        if tag!='单根短尾':continue
        p=json.loads(pts)[-1]
        joins[b]=sphere(*p,.45);rays[b]=[]
        put('07_Wire_routes',b.replace('.','_'),'metal',joins[b])
    assert len(joins)==6
    for j,(net,a,b,tag,_,_,pts)in enumerate(cuts,1):
        c='wireV5'if net=='V5'else'wire'+net.rstrip('0123456789')
        path=np.array(json.loads(pts),dtype=float)
        pieces=[sphere(*p,.27)for p in path[1:-1]]
        cutters=[]
        for terminal,idx,inward in [(a,0,1),(b,-1,-2)]:
            if terminal.startswith('J'):
                # Reach the surface of the modeled 35 um copper.
                assert terminal.startswith(('J5.','J6.')) and path[idx,2]==-1.82
                path[idx,2]=-1.635
            if terminal not in joins:continue
            u=path[idx].copy()
            delta=path[inward]-u
            length=np.linalg.norm(delta)
            assert length>1.15
            unit=delta/length
            rays[terminal].append(unit)
            tail=u+.50*unit;end=u+1.10*unit
            cone=Part(BRepPrimAPI_MakeCone(gp_Ax2(pnt(tail),gp_Dir(*unit)),.12,.27,.60).Shape())
            pieces.extend([segment(u,tail,.12),cone])
            path[idx]=end
            cutters.append(joins[terminal])
        wire=cut(add(pieces+[segment(u,w,.27)for u,w in zip(path,path[1:])]),cutters)
        assert count(wire.obj)==1,(a,b)
        put('07_Wire_routes',f'W{j:02}_{net}',c,wire)
    for name,dirs in rays.items():
        assert len(dirs)==3
        assert min(math.acos(np.dot(u,v)) for u,v in itertools.combinations(dirs,2))>2*math.asin(.12/.45)

def generate(v,kind='unit'):
    record,holes,openings=board_source(v);print(v,record,flush=True)
    palette={**scene.BASE,**scene.COL['pink' if v=='C' else 'mint']}
    name=('SG12L-projectR5'if v=='C'else'SG12L-S-projectR5')
    suffix='-Assembly' if kind=='unit' else '-StencilCheck'
    doc=Product(name+suffix,palette)
    board=bare(v,holes)
    doc.put('00_PCB',name+'_1p60','pcb',board)
    if kind=='unit':register(v,doc)
    else:
        # Positive aperture solids aid alignment. Neither a stencil frame nor an
        # as-mounted layer. Never include these volumes in the finished keyboard.
        for k,ops in openings.items():
            z=(0,.125)if k=='GTP' else (-1.725,-1.60)
            for j,(x,y,w,h,rad)in enumerate(ops,1):
                key=f'{k}_{w:.4f}x{h:.4f}_R{rad:.3f}'
                doc.put(k+'_apertures',f'{k}_{j:03}','bronze' if k=='GTP'else 'dial',slab(0.,0.,w,h,*z,rad),(x,y,0),key)
    path=OUT/(name+suffix+'.step')
    doc.save(path)
    record.update(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),instances=len(doc.register),solids=sum(r[3]for r in doc.register))
    path.with_suffix('.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
if __name__=='__main__':generate(*sys.argv[1:])
