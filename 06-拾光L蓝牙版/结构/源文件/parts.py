"""SG12L mechanical construction. Design coordinate X right Y towards user Z up, mm.
Exported STL / GLB use X right Y away Z up (reflection and rewound faces).
No PCB source files are modified. See ../装配说明.md.
"""
from pathlib import Path
import sys,os,math,csv,json,hashlib,collections,itertools
from math import sin,cos,radians,atan2,pi,ceil,hypot
from functools import lru_cache
HERE=Path(__file__).resolve().parent.parent
PROJECT=HERE.parent
DEPS=PROJECT.parent/'_work'/'deps'
if DEPS.exists():sys.path.insert(0,str(DEPS))
sys.dont_write_bytecode=True
import numpy as np
import shapely as sh
from shapely.geometry import Point,box,LineString,Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
import shapely.affinity as af
import manifold3d as mf
import trimesh as tm
M=mf.Manifold
def read(p):return json.loads((PROJECT/p).read_text(encoding='utf-8-sig'))
CFG=read('设计/requirements.json')
P={v:read('电路/'+v+'/placement.json') for v in 'CS'}
KEYS=[(round(CFG['key_origin'][0]+(i%4)*CFG['center_pitch'],4),round(CFG['key_origin'][1]+(i//4)*CFG['center_pitch'],4)) for i in range(12)]
KNOBS=CFG['knobs']
BOARDS={v:Polygon(a['edge']) for v,a in P.items()}
# The C2 shoulder and the antenna pocket are internal cutouts. Preserve the C1 datum
# so the existing two shells, DXF and fasteners remain dimensionally compatible.
SHELL_DATUM=Polygon([(0.0, 2.0), (0.03843, 1.60982), (0.15224, 1.23463), (0.33706, 0.88886), (0.58579, 0.58579), (0.88886, 0.33706), (1.23463, 0.15224), (1.60982, 0.03843), (2.0, 0.0), (123.7, 0.0), (124.09018, 0.03843), (124.46537, 0.15224), (124.81114, 0.33706), (125.11421, 0.58579), (125.36294, 0.88886), (125.54776, 1.23463), (125.66157, 1.60982), (125.7, 2.0), (125.7, 20.7), (122.8, 23.7), (122.8, 90.8), (122.74236, 91.38527), (122.57164, 91.94805), (122.29441, 92.46671), (121.92132, 92.92132), (121.46671, 93.29441), (120.94805, 93.57164), (120.38527, 93.74236), (119.8, 93.8), (89.9, 93.8), (89.31473, 93.74236), (88.75195, 93.57164), (88.23329, 93.29441), (87.77868, 92.92132), (87.40559, 92.46671), (87.12836, 91.94805), (86.95764, 91.38527), (86.9, 90.8), (86.9, 63.25), (81.3, 57.65), (2.0, 57.65), (1.60982, 57.61157), (1.23463, 57.49776), (0.88886, 57.31294), (0.58579, 57.06421), (0.33706, 56.76114), (0.15224, 56.41537), (0.03843, 56.04018), (0.0, 55.65)])
assert SHELL_DATUM.buffer(.00001).covers(BOARDS['C'])
# H5 of S is purposely free. Right edge leaves little room for a head.
H={v:[(i,x,y) for i,x,y in (P['C']['holes'][:2] if v=='S' else [])+P[v]['holes'] if (v,i)!=('S',5)] for v in 'CS'}
BACK=[(-2.38,30),(50,-2.38),(117,-2.38),(125.18,73),(91,96.17),(45,60.02)]
FEET=[(4,5),(4,55),(76,54),(121,4.5),(120,91.8),(89,88.0)]
TRAY=-12.6
FLOOR=-10.6
TOP=10.8
CEIL=8.45
KWIN=(40.775,28.6,77.5,58.45)
BADGETABS=[24.7,70.0]
PORTS=[('J1',103.25,15.0,1.55),('J2',29.15,15.0,1.55),('J3',48.65,18.9,1.35)]
# S left handwired wing supports, plus isolated rests on underside of S board.
REST=[(20.4,19.1),(20.4,38.15),(24.6,6.9),(36,23.75),(35.75,42.75),(38.85,54.93)]
COLORS={'pink':'樱花粉','mint':'薄荷蓝'}
OUT=HERE/'加工'
PRE=HERE/'预览'
CHECK=HERE/'核验'
for path in [OUT,PRE,CHECK]:path.mkdir(exist_ok=True)
def rect(x,y,w,h,r=0):
    b=box(x-w/2+r,y-h/2+r,x+w/2-r,y+h/2-r)
    return b.buffer(r,quad_segs=10) if r else b
def disc(x,y,d,n=16):return Point(x,y).buffer(d/2,quad_segs=n)
def slot(x,y,u,v,d):return LineString([(x,y),(u,v)]).buffer(d/2,quad_segs=12)
def oblong(x,y,w,h):
    d=min(w,h)
    return disc(x,y,d) if w==h else slot(x-(w-d)/2,y-(h-d)/2,x+(w-d)/2,y+(h-d)/2,d)
def pieces(g):
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from pieces(p)
def cs(g):
    loops=[]
    for poly in pieces(g):
        poly=orient(poly,sign=1)
        for ring in [poly.exterior,*poly.interiors]:
            loops.append(np.array(ring.coords[:-1],dtype=np.float64))
    return mf.CrossSection(loops)
def solid(g,a,b):return cs(g).extrude(b-a).translate((0,0,a))
def slab(x,y,w,h,a,b,r=0):return solid(rect(x,y,w,h,r),a,b)
def rod(x,y,d,a,b,n=64,end=None):
    return M.cylinder(b-a,d/2,d/2 if end is None else end/2,n).translate((x,y,a))
def add(objs):return M.batch_boolean(list(objs),mf.OpType.Add)
def cut(obj,tools):return M.batch_boolean([obj,*tools],mf.OpType.Subtract)
def mesh(g):
    d=g.to_mesh64()
    v=np.asarray(d.vert_properties[:,:3])
    return tm.Trimesh(vertices=v,faces=d.tri_verts,process=False)
def toSTL(g):
    a=mesh(g);a.apply_scale([1,-1,1])
    return a
def loft(rings,diamond=False):
    """Skin simple CCW polygon rings with matching vertices, incl. nonconvex profiles."""
    n=len(rings[0]);verts=[];tris=[]
    for j,ring in enumerate(rings):
        assert len(ring)==n
        verts.extend(ring)
        if j:
            for i in range(n):
                a=(j-1)*n+i;b=(j-1)*n+(i+1)%n
                if diamond and (i+j)%2==0:tris.extend([(a,b,a+n),(b,b+n,a+n)])
                else:tris.extend([(a,b,b+n),(a,b+n,a+n)])
    import mapbox_earcut as ear
    for j in [0,len(rings)-1]:
        arr=np.ascontiguousarray(np.asarray(rings[j],dtype=float)[:,:2])
        idx=ear.triangulate_float64(arr,np.array([len(arr)],dtype=np.uint32)).reshape((-1,3))
        tris.extend((idx if j else idx[:,::-1])+j*n)
    g=M(mf.Mesh64(np.array(verts,dtype=np.float64),np.array(tris,dtype=np.uint64)))
    assert g.status()==mf.Error.NoError and g.volume()>0,(g.status(),g.volume())
    return g
def rounded(points,radii,z=0,inset=0,segments=12):
    """Per-vertex tangent fillets and parallel inset. Positive polygon winding."""
    arr=np.asarray(points,dtype=float)
    assert Polygon(arr).exterior.is_ccw
    out=[]
    for i,(b,r) in enumerate(zip(arr,radii)):
        u=arr[i-1]-b;v=arr[(i+1)%len(arr)]-b
        u/=np.linalg.norm(u);v/=np.linalg.norm(v)
        theta=math.acos(np.clip(np.dot(u,v),-1,1));sign=1 if u[0]*v[1]<u[1]*v[0] else -1
        m=(u+v)/np.linalg.norm(u+v)
        c=b+m*r/sin(theta/2);p=b+u*r/math.tan(theta/2)-c
        a=atan2(p[1],p[0]);rr=r-sign*inset
        assert rr>0
        for j in range(segments+1):
            ang=a+j*sign*(pi-theta)/segments
            out.append((c[0]+rr*cos(ang),c[1]+rr*sin(ang),z))
    return out
def rounded_block(p,r,profiles):
    return loft([rounded(p,r,z,offset) for z,offset in profiles])
def rounded_rect(x,y,w,h,r,z,n=10):
    return rounded([(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)],[r]*4,z,segments=n)
def rrloft(x,y,sections):
    return loft([rounded_rect(x,y,w,h,r,z)for z,w,h,r in sections])
EXT=[(-4.3,-4.3),(130,-4.3),(130,21.8),(127.1,24.8),(127.1,98.1),(82.6,98.1),(82.6,65.03),(79.52,61.95),(-4.3,61.95)]
RAD=[6.15,6.15,3.8,3.2,6.4,6.4,3.8,3.8,6.15]
def pilot(x,y,a,b):return rod(x,y,1.66,a,b,40)
def countersink(x,y,z,up=True):
    if up:return rod(x,y,4.18,z-.06,z+.94,64,2.18)
    return rod(x,y,2.18,z-.94,z+.06,64,4.18)
# USB-C side drawing 6.77 minus rear anchor 6.29; second reading
# 2.60 minus front anchor 2.11 gives 0.49. Use the smaller reach.
TC_REACH=.48
TC_Z=-1.60-3.26/2
UA_Z=-1.60-6.90+5.70/2
UA_RECESS_Z=-11.40
def ua_recess():
    # 18.4 x 4.55 flat, sloping return (0.8 in X, 0.15 per side in Y).
    # The tool goes out past the right rim. No bridge or internal support.
    return rrloft(126.5,48.65,[(UA_RECESS_Z,7.9,18.4,.65),
          (FLOOR,9.50,18.70,.80),(FLOOR+.15,9.50,18.70,.80)])
@lru_cache(None)
def base(v):
    floor=rounded_block(EXT,RAD,[(TRAY,.25),(TRAY+.25,0),(FLOOR,0)])
    pillars=[slab(103.25,-2.43,14.3,3.74,FLOOR-.1,-7.72,.18),
             slab(125.24,29.15,3.72,14.3,FLOOR-.1,-7.72,.18)]
    for i,x,y in H[v]:
        od=3.9 if i<3 else 4.28
        pillars.extend([rod(x,y,od,FLOOR-.1,-1.6),rod(x,y,od+1.8,FLOOR-.1,FLOOR+1.1,end=od)])
    if v=='C':
        for x,y in REST[3:5]:pillars.append(rod(x,y,2.9,FLOOR-.1,-1.60))
    if v=='S':
        for x,y in REST:
            pillars.append(rod(x,y,2.9,FLOOR-.1,-1.6))
        for x,y in KEYS[::4]:
            # Soft stop beneath bridge on insert. No contact near the solder tabs.
            pillars.append(slab(x+.48,y+3.73,2.05,2.3,FLOOR-.1,-3.85,.35))
    tools=[ua_recess()]
    for i,x,y in H[v]:tools.append(pilot(x,y,-9.10,-1.4))
    for x,y in BACK:tools.extend([rod(x,y,2.28,TRAY-1,FLOOR+1),countersink(x,y,TRAY)])
    return cut(add([floor]+pillars),tools)
def port_holes(v):
    c=P[v]['parts']['J4']['x']
    gaps=[slab(103.25,-2,15,7,FLOOR-1,1.55),
          slab(127,29.15,10.6,15,FLOOR-1,1.55),slab(127,48.65,10.6,18.9,FLOOR-1,1.35),
          slab(c,60,9.5,6,-.3,2.85)]
    for x in BADGETABS:gaps.append(slab(x,60,4.1,6,FLOOR-1,-7.42))
    return gaps
@lru_cache(None)
def upper(v):
    casing=rounded_block(EXT,RAD,[(FLOOR,0),(9.42,0),(TOP,1.38)])
    cavity=SHELL_DATUM.buffer(.50,quad_segs=8)
    x,y,w,h=KWIN
    tools=[solid(cavity,FLOOR-.5,CEIL),rrloft(x,y,[(7.7,w,h,.86),(9.98,w,h,.86),(11.5,w+3.04,h+3.04,2.38)])]
    for i,(x,y,d) in enumerate(KNOBS):
        tools.append(rod(x,y,9.45,7,12,80))
        if i<=1:
            tools.append(rod(x,y,17.3,10.37,12,100))
        else:
            for dx in [-9,9]:tools.append(rod(x+dx,y,4.5,7,12,60))
    # Clockwise diagonal inlays and side marks, all blind.
    for x,ang in [(87.4,-45),(122.4,45)]:
        tools.append(slab(0,0,5.5,.92,10.02,11.6,.29).rotate((0,0,ang)).translate((x,93.47,0)))
    for x in [3.8,76.65]:
        tools.append(slab(0,0,4.95,1,0,1.4,.25).rotate((90,(-38 if x<20 else 38),0)).translate((x,62.4,4.0)))
    for x,y in BACK:tools.extend([pilot(x,y,FLOOR-.1,-.75),rod(x,y,2.10,FLOOR-.02,FLOOR+.2,end=1.66)])
    return cut(casing,[*tools,*port_holes(v)])
def plate_features(v):
    # Sheet 1.50 at Z=3.50. Same outside and axes for both board options.
    edges=SHELL_DATUM;cuts=[]
    for x,y in KEYS:cuts.append(('MX',rect(x,y,14,14,.18)))
    for i,(x,y,d) in enumerate(KNOBS):
        keep=rect(x,y,12.45,12.58,.26)
        keep=keep.union(rect(x,y+6.4,3.3,1.04,.23))
        # Side clearance for the two folded mounting tabs.
        keep=keep.union(rect(x,y,13.2,3.45,.24))
        cuts.append(('EC11',keep))
        if i>=2:
            for a in [-9,9]:cuts.append(('LIGHT',disc(x+a,y,3.2)))
    for x,y in [(21.725,9.55),(40.775,9.55),(59.825,9.55),(21.725,28.6),(40.775,28.6),(59.825,28.6),(21.725,47.65),(40.775,47.65),(59.825,47.65)]:
        g=slot(x,y-6.15,x,y+6.15,1.08)
        l=P[v]['parts']['L24']
        if hypot(x-l['x'],y+5-l['y'])<1:
            g=g.union(disc(l['x']-(.30 if v=='S' else 0),l['y'],2.24))
        cuts.append(('SLOT_COL',g))
    for y in (19.075,38.125):cuts.append(('SLOT_ROW',slot(6.14,y,75.14,y,1.08)))
    for i,x,y in H[v]:
        cuts.append(('M2',disc(x,y,2.28)))
    if v=='S':
        _,x,y=P['S']['holes'][2];cuts.append(('H5_FREE',disc(x,y,2.3)))
    return edges,cuts
@lru_cache(None)
def plate(v):
    edge,cuts=plate_features(v)
    shape=edge.difference(unary_union([g for t,g in cuts]))
    assert shape.geom_type=='Polygon' and len(shape.interiors)==len(cuts)
    return cut(solid(shape,3.5,5.0),[countersink(x,y,5+(.31 if i<=2 else 0),False) for i,x,y in H[v]])
def spacer(x=0,y=0):return rod(x,y,3.76,0,3.5)-rod(x,y,2.3,-1,5)
@lru_cache(None)
def wing():
    # Same datum planes and switch pockets as 1.60 mm printed circuit board.
    line=rect(11.0,28.825,22.0,57.65,1.6)
    cuts=[];recess=[]
    for x,y in KEYS[::4]:
        for u,v,d in [(0,0,4.14),(-5.08,0,1.92),(5.08,0,1.92),(3.81,2.54,3.10),(-2.54,5.08,3.10)]:
            cuts.append(disc(x+u,y+v,d))
        for dx in (-1,1):cuts.append(rect(x+dx*1.06,y-5.08,1.40,3.3,.22))
        recess.append(slab(x,y-5.08,3.10,2.44,-.14,1,.22))
    for i,x,y in H['S'][:2]:cuts.append(disc(x,y,2.3))
    # Shallow indexing divots on underside for adhesive to grip, clear of pads.
    for x,y in KEYS[::4]:
        for a,b in [(-1.32,4.6),(2.24,3.34)]:
            recess.append(rod(x+a,y+b,1.25,-1.90,-1.36,36))
    body=cut(solid(line.difference(unary_union(cuts)),-1.60,0),recess)
    rails=[]
    for x,y in KEYS[::4]:
        # Three short fences bracket mould faces. Pads and lead exits are not trapped.
        for dx,dy,w in [(.10,7.48,7.40),(-3.53,2.00,2.25),(3.14,.16,1.35)]:
            rails.append(slab(x+dx,y+dy,w,.84,-2.84,-1.5,.20))
    return add([body,*rails])
def pcb(v):
    p=P[v];cuts=[slot(*s)for s in p['slots']]
    for h in p['pads']:
        if h['drill']:
            d=h['drill']
            cuts.append(oblong(h['x'],h['y'],*(d if isinstance(d,list) else [d,d])))
    return solid(BOARDS[v].difference(unary_union(cuts)),-1.6,0)



def text_shape(text,x,y,h,maxw):
    """Solid outlines in plate coordinates. Input glyphs have positive Y upwards."""
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    font=FontProperties(family='DejaVu Sans',weight='bold')
    p=TextPath((0,0),text,size=13,prop=font)
    g=Polygon()
    for loop in p.to_polygons():
        q=Polygon(loop)
        if not q.is_valid:q=q.buffer(0)
        g=g.symmetric_difference(q)
    x0,y0,x1,y1=g.bounds
    k=min(h/(y1-y0),maxw/(x1-x0))
    g=af.scale(g,k,-k,origin='center')
    return af.translate(g,x-(x0+x1)/2,y-(y0+y1)/2)
@lru_cache(None)
def badge_shape(series):
    # A replaceable engraved device tag with a folded corner and paired witness marks.
    tri=LineString([(16.4,66.75),(22.45,66.75),(22.45,72.85),(16.4,66.75)]).buffer(.43,join_style=2)
    bars=[rect(x,78.65,1.3,5,.15) for x in (72.9,76.8)]
    ink=[tri,*bars]
    if series!='blank':
        if series=='pink':
            blossom=unary_union([af.rotate(af.scale(disc(30.35,68.27,3.4),.88,1.53),72*j,origin=(30.35,71.25)) for j in range(5)])
            ink+=[blossom.difference(disc(30.35,71.25,2.25)),text_shape('SAKURA',54.3,71.45,5.1,33.7)]
        elif series=='mint':
            ink+=[text_shape('SG',33,71,5.5,12.8),text_shape('12L',47,71,5.5,13),text_shape('MINT',62.85,71.0,3.15,14.8)]
    return unary_union(ink)
@lru_cache(None)
def badge(series='pink'):
    p=[(12.7,62.22),(80.7,62.22),(80.7,80.3),(19.5,80.3),(12.7,73.5)]
    body=rounded_block(p,[2.6,4,2.1,2.1,2.1],[(-12.45,.28),(-12.17,0),(-9.43,0),(-7.77,1.66)])
    tabs=[slab(x,61.37,3.42,5.68,-10.35,-7.96,.24) for x in BADGETABS]
    return add([body,*tabs])-solid(badge_shape(series),-8.43,-7.0)
def cross(x=0,y=0,length=4.18,width=1.25):
    return rect(x,y,length,width+.10).union(rect(x,y,width-.10,length))
def d_profile(extra=.06):
    return disc(0,0,6+2*extra,32).intersection(box(-4,-1.5-extra,4,4))
def d_bore(extra=.06):
    return add([rod(0,0,8.35,11,15.25),solid(d_profile(extra),15.15,24.5)])
def knurl(start,end,teeth,R,depth,steps=1,diamond=False):
    """Fine axial ribs, or staggered diamonds in a ruled and indexed strip."""
    def ring(j):
        z=start+(end-start)*j/steps
        points=[]
        for i in range(teeth*2):
            angle=i*pi/teeth
            radius=R if (i+(j if diamond else 0))%2 else R-depth
            points.append([radius*cos(angle),radius*sin(angle),z])
        return points
    return loft([ring(i) for i in range(steps+1)],diamond)
def turned(points,n=144):
    return M.revolve(cs(Polygon(points)),n)
def index_notch():
    return solid(Polygon([(-.5,-7.8),(.5,-7.8),(.135,-3.52),(-.135,-3.52)]),26.72,27.90)
@lru_cache(None)
def dial(i,short=False):
    # Shaft length 20 from top of EC11 body, not from PCB. 4.50 + 20.0 = 24.50.
    if i<2:
        body=turned([(0,12.74),(6.47,12.74),(6.96,13.23),(6.96,25.85),(7.36,26.14),(7.36,26.9),(6.97,27.29),(0,27.29)])
        body+=knurl(14.35,25.38,52,7.5,.29)
        body-=index_notch()
    elif i==2:
        body=turned([(0,13.20),(14.78,13.20),(15.35,13.74),(15.35,27.24),(15.86,27.53),(15.86,27.95),(15.78,28.23),(15.51,28.49),(15.23,28.58),(0,28.58)],196)
        body+=knurl(14.05,27.39,105,16,.36)
        # Offset spherical finger dish, 11.48 diameter at the working surface.
        body-=M.sphere(9.2,128).translate((-6.32,6.85,35.77))
        body-=rod(0,0,27.9,12,23.96,132)-rod(0,0,11.6,11,25,92)
    else:
        body=turned([(0,12.75),(18.18,12.75),(18.7,13.27),(18.7,14.58),(17.04,15.98),(15.32,15.98),(15.32,17.0),(16.2,17.48),(16.2,26.78),(16.74,27.05),(16.74,27.77),(16.29,28.22),(0,28.22)],192)
        body+=knurl(17.44,26.82,79,17,.47,14,True)
        body-=rod(0,0,27.38,12,25.76,144)-rod(0,0,11.6,11,27,92)
    if short:
        # Optional L-KLS4-EC1123S-5A-F20. D flat length 7, collar depth 9.
        return cut(body,[rod(0,0,8.35,11,15.8),rod(0,0,6.30,15.7,18.1),solid(d_profile(),18.0,24.5)])
    return body-d_bore()
def raised_symbol(s,x,y,h,w):
    # Hand drawn arrow tails keep the matching figure legends printable.
    if s in ('up','down','left','right','dash'):
        p=LineString([(-1.09,0),(1.1,0)]).buffer(.17)
        if s!='dash':p=p.union(Polygon([(1.45,0),(.35,-.61),(.35,.61)]))
        return af.translate(af.rotate(p,{'up':-90,'down':90,'left':180,'right':0,'dash':0}[s],origin=(0,0)),x,y)
    return text_shape(s,x,y,h,w)
def legends(series,i):
    a=CFG['colorways'][0 if series=='pink' else 1]['caps'][i]
    aux={1:'up',4:'left',5:'dash',6:'right',9:'down',11:'Ins'} if series=='mint' else {}
    y=-2.96 if i in aux else -1.96
    g=raised_symbol(a,0,y,2.71,8.4)
    if i in aux:g=g.union(raised_symbol(aux[i],0,3.32,1.58,4.52))
    return g
def dish(rd):
    # Cylindrical scoop across X, 0.45 drop at centre. Subtract axis parallel to Y.
    return rod(0,0,116,-18,18,384).rotate((90,0,0)).translate((0,0,rd+58))
@lru_cache(None)
def cap_blank(row,width=1.25):
    z=20.44-.22*row
    body=rrloft(0,0,[(11.68,17.54,17.54,1.28),(11.86,17.9,17.9,1.46),(z+.17,14.66,14.66,2.04),(z+.44,14.43,14.43,2.05),(z+.65,14.04,14.04,2.07),(z+.74,13.62,13.62,2.12)])
    cavity=rrloft(0,0,[(10,16.7,16.7,.97),(11.68,16.38,16.38,1.12),(z-1.68,13.59,13.59,1.56),(z-1.42,13.25,13.25,1.57)])
    stem=rod(0,0,5.56,11.68,z-.90)
    crosscut=solid(cross(width=width),10.7,15.0)
    blank=(body-cavity+stem)-crosscut
    return blank-dish(z)
@lru_cache(None)
def cap(series,i,width=1.25):
    row=i//4;z=20.44-.22*row
    a=cap_blank(row,width)
    # The recess follows the sculpted surface. Paint fill stands 0.04 below the surface.
    shape=legends(series,i)
    cutter=solid(shape,z-.62,z+1.2)^dish(z-.34)
    color=solid(shape,z-.62,z+1.2)^dish(z-.34)
    color-=dish(z-.04)
    return (a-cutter,color)
def coupons():
    data=[]
    for i,w in enumerate([1.18,1.25,1.32]):
        # Lead-in test for uncalibrated desktop printers.
        p=rod(0,0,5.56,0,4.82)-solid(cross(width=w),-.15,4)
        data.append(('MX-%03d'%round(w*100),p))
    for i,w in enumerate([0,.06,.12]):
        data.append(('D6-%03d'%round(w*100),rod(0,0,9.6,0,5.2)-solid(d_profile(w),-.1,5.4)))
    return data



# Simplified bought-part envelopes. The socket and MX plastic outlines are NOT mould drawings.
def socket_at(x,y):
    # CPG151101S11-2. The relieved arc between the contacts follows the body
    # in the manufacturer's top-view silhouette. Plan width 10.90, depth 5.89.
    wall=[(-4.815,2.75),(-.26,2.75),(.41,2.61),(.99,2.37),(1.40,2.01),
          (1.79,1.44),(2.04,.86),(6.085,.86),(6.085,4.86),(5.92,5.55),
          (5.50,6.15),(4.90,6.57),(4.22,6.75),(-4.815,6.75)]
    a=solid(Polygon(wall).buffer(-.12).buffer(.12),-3.45,-1.60)
    for dx,dy,sign in [(3.81,2.54,1),(-2.54,5.08,-1)]:
        a+=rod(dx,dy,2.9,-2.1,-.35,40)
        a+=slab(dx+sign*3.1,dy,2.25,1.68,-3.28,-1.6,.16)
        a-=rect_pin(dx,dy)
    return a.translate((x,y,0))
def rect_pin(x,y):return slab(x,y,1.34,1.16,-4,1,.2)
def mx_base(x,y):
    b=slab(0,0,13.95,13.95,0,5.03,.28)
    b-=slab(0,-5.08,9.4,2.7,-1,1.8,.2)
    b+=slab(0,0,13.96,15.60,5,6.03,.41)
    b+=rrloft(0,0,[(6.00,13.9,14.4,.37),(11.0,10.18,10.18,.77)])
    b-=rod(0,0,6.5,6.71,12)
    for u,d in [(0,3.85)]:b+=rod(u,0,d,-2.85,.2,36)
    for u,v in [(3.80,2.54),(-2.54,5.08)]:b+=slab(u,v,.9,.43,-3.12,.2)
    return b.translate((x,y,0))
def mx_slider(x,y,travel=0):
    return (solid(cross(length=4.0,width=1.20),11.27,15.00)+rod(0,0,5.36,10.90,11.4)).translate((x,y,-travel))
def ec_body(x,y):
    body=add([slab(x,y,11.7,12.,0,4.5,.45),slab(x,y,12.76,2.55,.2,4.41,.12),rod(x,y,7.,4.5,11.50)])
    for k in [-1,1]:body+=slab(x+5.5*k,y,.67,2.50,-3.50,1.6)
    for u,v in [(-2.5,7.5),(0,7.5),(2.5,7.5),(-2.5,-7),(2.5,-7)]:
        body+=rod(x+u,y+v,.73,-3.50,1.86)
        body+=slab(x+u,y+.86*v,.76,2.85,.25,1.86)
    return body
def ec_shaft(x,y,travel=0):
    return (rod(0,0,6,11.5,14.5)+solid(d_profile(0),14.5,24.5)).translate((x,y,-travel))
def fastener(x,y,z,up=False):
    """90 degree M2x10 countersunk, 3.80 head. Thread represented separately by its 2 mm major diameter."""
    f=rod(0,0,2,-10,-.88)+rod(0,0,1.98,-.91,0,end=3.80)
    f-=solid(rect(0,0,2.43,.5).union(rect(0,0,.50,2.43)),-.42,.15)
    if up:f=f.rotate((180,0,0))
    return f.translate((x,y,z))
def connector_feet(v):
    # Purchased pin cross-sections are conservative fit proxies. SH height per
    # catalog stack 11.00 - 6.90 - 1.60 = 2.50 above PCB. Signal tail +1.40.
    q=P[v];parts={}
    for j in ('J1','J2','J3'):
        o=q['parts'][j]
        assert o['side']==1
        holes=[a for a in q['pads']if a['ref']==j and a['drill']]
        assert len(holes)==6
        metal=[];separate=[]
        for a in holes:
            x,y,pin=a['x'],a['y'],a['pin']
            if j=='J3':
                shield=pin.startswith('SH')
                yref={'1':-3.5,'2':-1.,'3':1.,'4':3.50,'SH1':-6.55,'SH2':6.55}[pin]
                u=x-o['x'];w=y-o['y']
                assert abs(w-yref)<1e-5 and abs(u-(-7.45 if shield else -10.05))<1e-5
                if shield:metal.append(rod(x,y,2.10,-1.60,2.50))
                else:separate.append(rod(x,y,.73,-1.60,1.40))
            else:
                u,w=(x-o['x'],y-o['y']) if j=='J1' else (y-o['y'],o['x']-x)
                if pin:
                    long=pin in ('SH1','SH3')
                    assert abs(abs(u)-4.325)<1e-5 and abs(w-(6.29 if long else 2.11))<1e-5
                    dims=(.30,1.10 if long else .80)
                    if j=='J2':dims=dims[::-1]
                    metal.append(slab(x,y,*dims,-1.60,-.59,.04))
                else:
                    assert abs(abs(u)-2.89)<1e-5 and abs(w-5.79)<1e-5
                    separate.append(rod(x,y,.50,-1.60,-.86))
        parts[j+'壳脚']=add(metal)
        parts[j+('引脚' if j=='J3' else '定位柱')]=add(separate)
    return parts
def plug(v,i,tcwidth=13.60,reach=TC_REACH,more=0.,az=UA_Z):
    # Conservative squared cable overmould starting at the mating face.
    # A-face projection held at placement minimum +2.0, independent of +3.0 typical.
    x=P[v]['parts']['J2']['x']
    L=19.76+more
    if i==0:return slab(103.25,-reach-L/2,tcwidth,L,TC_Z-3.765,TC_Z+3.765)
    if i==1:return slab(x+reach+L/2,29.15,L,tcwidth,TC_Z-3.765,TC_Z+3.765)
    return slab(x+2.+L/2,48.65,L,17.50,az-5.,az+5.)
def handle(parts,position=(0,0,0)):
    for g in parts:yield g.translate(position)
def plates(v):
    return [spacer(x,y) for i,x,y in H[v]]
def material_signature(v):
    return hashlib.sha256((PROJECT/'电路'/v/'placement.json').read_bytes()).hexdigest()

