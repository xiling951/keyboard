"""DFM measurements from local JLC Pro Gerber and layout. No uploads or external calls.
python -B 工艺对照.py --tag R5
Default source is <revision>/reopen/export/Gerber.zip and the matching layout.
Requires Python 3.10+, shapely 2.x, numpy and gerbonara. Front view mm, y positive down.
"""
from pathlib import Path
import sys,os,csv,math,hashlib,collections,json,itertools,re,zipfile,argparse,warnings
import shapely as sh
from shapely.geometry import Point,LineString,box,Polygon
import numpy as np
ROOT=Path(__file__).resolve().parent
L=ROOT.parents[1]
for location in [L.parent/'_work'/'deps',L.parent/'_work'/'sgl'/'toolpy'/'Lib'/'site-packages']:
 if location.is_dir():sys.path.append(str(location))
import gerbonara as gb
from gerbonara import graphic_primitives as gp
warnings.filterwarnings("ignore",category=SyntaxWarning,module="gerbonara")
def rd(p):return json.loads(p.read_text('utf-8-sig'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def savecsv(n,items):
 with (ROOT/n).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(items[0]))
  w.writeheader();w.writerows(items)
def write(n,s):(ROOT/n).write_text(s.strip()+'\n',encoding='utf8')
def require(cond,n):
 if not cond:raise RuntimeError(n)
def area_geom(p):
 q=40
 if isinstance(p,gp.Circle):return Point(p.x,-p.y).buffer(p.r,quad_segs=q)
 if isinstance(p,gp.Rectangle):
  geom=box(p.x-p.w/2,-p.y-p.h/2,p.x+p.w/2,-p.y+p.h/2)
  return sh.affinity.rotate(geom,-p.rotation,use_radians=True) if p.rotation else geom
 def arc(a,b,c,w):return list(gp.approximate_arc(*c,*a,*b,w,max_error=.0003))
 if isinstance(p,(gp.Line,gp.Arc)):
  pts=[(p.x1,p.y1),(p.x2,p.y2)]
  if isinstance(p,gp.Arc):pts=arc(*pts,(p.cx,p.cy),p.clockwise)
  return LineString([(x,-y)for x,y in pts]).buffer(p.width/2,quad_segs=q)
 if isinstance(p,gp.ArcPoly):
  pts=[]
  for a,b,(cw,c)in p.segments:pts.extend([a]if cw is None else arc(a,b,c,cw)[:-1])
  return sh.make_valid(Polygon([(x,-y)for x,y in pts]))
 raise TypeError(type(p))
def layer(z,suffix):
 name,=[n for n in z.namelist()if n.endswith('.'+suffix)]
 raw=z.read(name).decode('utf8')
 require('%FSLAX45Y45*%'in raw and '%MOMM*%'in raw, 'Unsupported scale')
 f=gb.GerberFile.from_string(raw,filename=name)
 prim=[p for ob in f.objects for p in ob.to_primitives(unit=gb.MM)]
 result=Polygon()
 for dark,chunk in itertools.groupby(prim,key=lambda p:p.polarity_dark):
  sub=sh.union_all([area_geom(p)for p in chunk])
  result=result.union(sub)if dark else result.difference(sub)
 return result,raw
def polys(g):
 if isinstance(g,Polygon) and g.area>1e-9:yield g
 elif hasattr(g,'geoms'):
  for t in g.geoms:yield from polys(t)
def min_disjoint(g):
 shapes=list(polys(g));tree=sh.STRtree(shapes)
 (ii,jj),d=tree.query_nearest(shapes,return_distance=True,exclusive=True)
 k=int(np.argmin(d))
 line=sh.shortest_line(shapes[ii[k]],shapes[jj[k]])
 return (round(float(d[k]),6),[round(float(p),4)for p in line.centroid.coords[0]])
def drills(raw):
 data=raw.decode('utf-8-sig')
 assert 'METRIC' in data and 'G90'in data
 dim={k:float(v)for k,v in re.findall(r'^T(\d+)C([\d\.]+)',data,re.M)}
 pat=r'X([-\d.]+)Y([-\d.]+)'
 for line in data.splitlines():
  if m:=re.fullmatch(r'T(\d+)',line):d=dim[m[1]]
  if line.startswith('X'):
   m=re.fullmatch(pat+'(?:G85'+pat+')?',line);assert m,line
   x,y,x2,y2=(float(v)if v else None for v in m.groups())
   if x2 is None:x2=x;y2=y
   yield tuple(round(t,4)for t in ((x+x2)/2,-(y+y2)/2,d+abs(x-x2),d+abs(y-y2)))
def check_drill(l,z):
 ref=collections.Counter();vref=collections.Counter()
 for p in l['pads']:
  d=p['drill']
  if d:
   wh=d if isinstance(d,list)else[d,d]
   ref[(p['plated'],)+tuple(round(t,4)for t in (p['x'],p['y'],*wh))]+=1
 for n,x,y,do,di in l['vias']:
  ref[(True,x,y,di,di)]+=1;vref[(x,y,di,di)]+=1
 measured=collections.Counter()
 for typ in ('PTH','NPTH'):
  for obj in drills(z.read('Drill_'+typ+'_Through.DRL')):measured[(typ=='PTH',)+obj]+=1
 require(ref==measured,'Drill coordinates differ: '+str(list((ref-measured).items())[:3]))
 require(vref==collections.Counter(drills(z.read('Drill_PTH_Through_Via.DRL'))),'Via subset differs')
 return {name:len(list(drills(z.read(name)))) for name in z.namelist()if name.endswith('.DRL')}

import shapely as sh, math,itertools
from shapely.geometry import Point,LineString,box
def capsule(x,y,w,h):
 a=max(w-h,0)/2;b=max(h-w,0)/2
 return (LineString([(x-a,y-b),(x+a,y+b)])if a+b else Point(x,y)).buffer(min(w,h)/2,quad_segs=48)
def holes(s):
 d=[]
 for p in s['pads']:
  if p['drill']:
   h=p['drill'];w,hh=h if isinstance(h,list) else(h,h)
   d.append((('槽' if isinstance(h,list)else'PTH')if p['plated']else'NPTH',p['ref']+'.'+p['pin']+'@'+str(p['x'])+','+str(p['y']),capsule(p['x'],p['y'],w,hh)))
 for i,(net,x,y,outer,drill)in enumerate(s['vias']):d.append(('VIA',str(i+1)+'/'+net,capsule(x,y,drill,drill)))
 for i,(x,y,x1,y1,w)in enumerate(s['slots']):d.append(('SLOT',str(i+1),LineString([(x,y),(x1,y1)]).buffer(w/2,quad_segs=48)))
 return d
def centerline(shape):
 x,y,X,Y=shape.bounds
 r=.5*min(X-x,Y-y)
 return LineString([(x+r,y+r),(X-r,Y-r)]) if abs(X-x-Y+y)>.00001 else Point((x+X)/2,(y+Y)/2),r
def calc(s):
 d=holes(s);gs=[x[2]for x in d]
 tree=sh.STRtree(gs); left,right=tree.query(gs,predicate='dwithin',distance=25)
 best={};cl=[centerline(i)for i in gs]
 for i,j in zip(left,right):
  if i>=j:continue
  a,u,x=d[i];b,v,y=d[j];k=tuple(sorted((a,b)))
  g=cl[i][0].distance(cl[j][0])-cl[i][1]-cl[j][1]
  val=(round(g,6),u,v)
  if k not in best or val<best[k]:best[k]=val
 return best

import numpy as np, math
def silk_info(l,z):
 silk=[]
 for layer,n in [(3,'Gerber_TopSilkscreenLayer.GTO'),(4,'Gerber_BottomSilkscreenLayer.GBO')]:
  st=z.read(n).decode()
  data=st.split('G04 Text Start*')[1].split('G04 Text End*')[0]
  aps={k:float(v)for k,v in re.findall('%ADD(\\d+)C,([.0-9]+)',st)}
  used=set(re.findall('G54D(\\d+)\\*',data));assert len(used)==1
  stroke=aps[next(iter(used))]
  rec=[s for s in l['text']if s[0]==layer]
  if layer==3 and l.get('stamp'):
   r=l['stamp']; rec.append([3,r['x'],r['y'],r['text'],r['size'],0])
  coord=np.array([[int(x)*1e-5,-int(y)*1e-5,int(dc)]for x,y,dc in re.findall(r'X(-?\d+)Y(-?\d+)D0([12])\*',data)])
  assert all(r[5]in(0,90)for r in rec)
  centers=np.array([r[1:3]for r in rec]);size=np.array([s[4]for s in rec])
  seg=np.where(coord[:,2]==1)[0];segs=np.stack([coord[seg-1,:2],coord[seg,:2]],axis=1)
  dist=(segs.mean(axis=1)[:,None,:]-centers[None,:,:])
  rev=np.array([bool(r[5])for r in rec])
  cross=np.where(rev,dist[:,:,0],dist[:,:,1])
  along=np.where(rev,dist[:,:,1],dist[:,:,0])
  width=np.array([len(s[3])*s[4]for s in rec])
  score=(cross/size)**2+(along/width)**2
  owner=np.argmin(score,axis=1)
  for i,r in enumerate(rec):
   pos=segs[owner==i]
   assert len(pos),(i,r,n)
   if r[5]:pos=pos[:,:,[1,0]]
   vs=pos[:,:,1];us=pos[:,:,0]
   h=float(np.ptp(vs));w=float(np.ptp(us))
   intervals=sorted((min(xx),max(xx))for xx in us);glyph=[]
   for lo,hi in intervals:
    if not glyph or glyph[-1][1]<lo-.00005:glyph.append([lo,hi])
    else:glyph[-1][1]=max(hi,glyph[-1][1])
   char=r[3].replace(' ','')
   reverse=(r[5]==90)
   if reverse:glyph=glyph[::-1]
   dims=[]
   if len(glyph)==len(char):
    for (lo,hi),c in zip(glyph,char):
     gh=float(np.ptp(vs[(us.min(axis=1)>=lo-.00001)&(us.max(axis=1)<=hi+.00001)]))
     dims.append([c,round(float(hi-lo)/r[4],4),round(gh/r[4],4),round(gh+stroke,5)])
   silk.append(dict(layer=r[0],x=r[1],y=r[2],title=r[3],sz=r[4],rot=r[5],stroke=stroke,h=round(h+stroke,5),w=round(w+stroke,5),fc=round(h/r[4],4),wc=round(w/r[4]/len(r[3]),4),ng=len(glyph),dims=dims))
 return silk


def pad_data(raw):
 ap={k:(typ,float(w),float(h or w))for k,typ,w,h in re.findall(r'%ADD(\d+)([ROC]),([\d.]+)(?:X([\d.]+))?\*%',raw)}
 pads={}; counts=0
 for x in raw.split('G04 Pad Start*')[1].split('G04 Pad End*')[0].splitlines():
  if m:=re.fullmatch(r'G54D(\d+)\*',x):kind=ap[m[1]]
  elif m:=re.fullmatch(r'(?:G01)?X(-?\d+)Y(-?\d+)D03\*',x):
   pads[(int(m[1])/100000,-int(m[2])/100000)]=kind;counts+=1
  else:require(not x.strip(),'unexpected flash '+x)
 require(len(pads)==counts,'duplicate flash')
 return pads
def copper_stats(raw,m,l,side):
 cu=pad_data(raw);mk=pad_data(m)
 require(set(cu)==set(mk),'mask XY mismatch')
 rings=[];size_changes=[]
 holes=[p for p in l['pads']if p['plated'] and p['z']in ('TB'.index(side),2)]
 require(len(cu)==len(holes),'pad count differs')
 for p in holes:
  center=min(cu,key=lambda q:(q[0]-p['x'])**2+(q[1]-p['y'])**2)
  err=math.dist(center,(p['x'],p['y']))
  require(err<.003,'pad center error')
  typ,w,h=cu[center]; mt,mw,mh=mk[center]
  require(typ==mt,'mask form')
  size_changes.extend([(mw-w)/2,(mh-h)/2])
  if p['drill']:
   dh=p['drill'];dw,dh=(dh,dh)if not isinstance(dh,list)else dh
   rings.append([metric(min((w-dw)/2,(h-dh)/2)-err),p['ref']+'.'+p['pin'],'PTH'if dw==dh else '槽'])
 return {'PTH_ring':min(r for r in rings if r[2]=='PTH'),'slot_ring':min(r for r in rings if r[2]=='槽'),'mask_pad_delta':[metric(min(size_changes)),metric(max(size_changes))],'flashes':len(cu)}

def outline(z,l):
 from shapely.ops import polygonize
 fname,=[k for k in z.namelist()if k.endswith('.GKO')]
 data=gb.GerberFile.from_string(z.read(fname).decode('utf8'),filename=fname)
 lines=[]
 for obj in data.objects:
  for p in obj.to_primitives(unit=gb.MM):
   require(isinstance(p,(gp.Line,gp.Arc)),'Unknown GKO geometry')
   xy=[(p.x1,p.y1),(p.x2,p.y2)]
   if isinstance(p,gp.Arc):xy=list(gp.approximate_arc(p.cx,p.cy,p.x1,p.y1,p.x2,p.y2,p.clockwise,max_error=.00025))
   path=LineString([(x,-y)for x,y in xy])
   if path.length>.00001:lines.append(sh.set_precision(path,.00001))
 polys=sorted(polygonize(sh.union_all(lines)),key=lambda p:-p.area)
 expected=Polygon(l['edge'])
 for x,y,u,v,w in l['slots']:
  expected=expected.difference(LineString([(x,y),(u,v)]).buffer(w/2,quad_segs=64))
 require(len(polys)==1+len(l['slots'])and len(polys[0].interiors)==2,'Unexpected number of holes')
 err=expected.boundary.hausdorff_distance(polys[0].boundary)
 require(err<.003,'Native GKO differs from layout')
 return {'area_mm2':metric(polys[0].area),'max_deviation_mm':metric(err),'internal_paths':len(polys[0].interiors)}


def metric(a):return round(float(a),6)
def padshape(p):
 x,y,w,h=(p[i]for i in ['x','y','w','h'])
 return box(x-w/2,y-h/2,x+w/2,y+h/2) if p['form']=='rect'else capsule(x,y,w,h)
def distances(l):
 outputs={}
 for z in range(2):
  refs=[]
  for p in l['pads']:
   if p['plated']and p['z']in(z,2):
    who=p['ref']+'.'+p['pin']
    refs.append(('P',p['net']or who,who,padshape(p)))
  for i,(net,xx,yy,d,h)in enumerate(l['vias']):
   refs.append(('V',net,f'v{i+1}',capsule(xx,yy,d,d)))
  for i,(net,side,w,x,y,u,v)in enumerate(l['tracks']):
   if side==z:refs.append(('T',net,f't{i+1}',LineString([(x,y),(u,v)]).buffer(w/2,quad_segs=33)))
  g=[o[3]for o in refs];tree=sh.STRtree(g)
  aa,bb=tree.query(g,predicate='dwithin',distance=.85)
  idx=(aa<bb)
  for i,j in zip(aa[idx],bb[idx]):
   kind,net,who,shape=refs[i];qkind,qnet,qwho,qshape=refs[j]
   if net==qnet:continue
   tag=''.join(sorted((kind,qkind)))
   dist=shape.distance(qshape)
   if tag not in outputs or dist<outputs[tag][0]:
    line=sh.shortest_line(shape,qshape)
    outputs[tag]=[metric(dist),['正','反'][z],who+' '+net,qwho+' '+qnet,[round(k,4)for k in line.centroid.coords[0]]]
 return outputs
def layer_stats(z,l,c,side,drillitems):
 cur={}
 cu,raw=layer(z,'G'+side+'L')
 openings,m=layer(z,'G'+side+'S')
 st,sk=layer(z,'G'+side+'O')
 cur.update(copper_stats(raw,m,l,side))
 cur['gap']=min_disjoint(cu)
 cur['mask']=min_disjoint(openings)
 cur['silk_gap']=metric(st.distance(openings))
 cur['silk_out_area']=metric(st.difference(Polygon(l['edge'])).area)
 cur['copper_edge']=metric(cu.distance(Polygon(l['edge']).boundary))
 cur['mask_open_area']=metric(cu.intersection(openings).area)
 cur['widths']=sorted({float(re.search(r'%ADD'+d+r'C,([\d.]+)',raw)[1])for d in re.findall(r'G54D(\d+)\*',raw.split('G04 Track Start*')[1].split('G04 Track End*')[0])})
 ap=re.findall(r'G54D(\d+)\*',raw.split('G04 Via Start*')[1].split('G04 Via End*')[0])
 cur['via_dia']=sorted({float(re.search(r'%ADD'+d+r'C,([\d.]+)',raw)[1])for d in ap})
 for label in ('VIA','NPTH','SLOT'):
  obj=[(n,s) for ty,n,s in drillitems if ty==label]
  target=openings if label=='VIA'else cu
  tree=sh.STRtree(list(polys(target)))
  (a,b),vals=tree.query_nearest([d[1]for d in obj],return_distance=True)
  idx=int(np.argmin(vals))
  cur[label]=[metric(vals[idx]),obj[int(a[idx])][0]]
 if c:
  require(abs(min(cur['copper_edge'],cur['SLOT'][0])-c[side+'_copper_to_edge_mm'])<.003,'Copper to edge differs')
  for val,key in ((cur['mask'][0],'min_web_mm'),(cur['silk_gap'],'silk_mask_distance_mm'),(cur['VIA'][0],'via_to_aperture_mm')):
   require(abs(val-c[side+'_mask'][key])<.003,'Mask or silk readback inconsistent')
 return cur
def data(v,tag):
 base='SG12L'+('-S'if v=='S'else'')+'-project'
 lp=L/'电路'/v/'layout.json'
 n=ROOT.parent/v/'native'
 require(re.fullmatch(r'[A-Za-z0-9]+',tag),'Invalid revision')
 p=n/(base+tag)/'reopen'
 zpath=p/'export'/'Gerber.zip'
 c=rd(p/'CAM.json')if(p/'CAM.json').is_file()else None
 if c:
  require(c['gerber_sha256']==digest(zpath)and c['layout_sha256']==digest(lp)and c['ok'],'Mismatched or failed CAM revision')
 require(rd(p/'export.json')['ok'] and rd(p/'export.json')['files']['Gerber.zip']['sha256']==digest(zpath),'Export check failed')
 require(rd(p/'manifest.json')['design_sha256']==digest(lp),'Layout does not match native manifest')
 l=rd(lp)
 with zipfile.ZipFile(zpath)as z:
  require(z.testzip()is None,'Gerber zip failed CRC')
  gko=outline(z,l)
  drill=check_drill(l,z);seth=holes(l);side={s:layer_stats(z,l,c,s,seth) for s in ('T','B')}
  silk=silk_info(l,z)
 obj={}
 for (a,b),r in calc(l).items():obj[a+'-'+b]=r
 rings=[]
 for i in l['pads']:
  if i['plated']and i['drill']:
   w,h=i['drill']if isinstance(i['drill'],list)else (i['drill'],)*2
   rings.append([metric(min((i['w']-w)/2,(i['h']-h)/2)),i['ref']+'.'+i['pin'],w,h,i['w'],i['h']])
 vias=sorted(set(tuple(t[-2:])for t in l['vias']))
 require(vias==[(.6,.3)]and all(r['via_dia']==[.6]for r in side.values()),'Via changed')
 poly=Polygon(l['edge'])
 for x,y,u,vv,diam in l['slots']:poly=poly.difference(LineString([(x,y),(u,vv)]).buffer(diam/2,quad_segs=48))
 p=poly.bounds
 pos={'variant':v,'gko':gko,'path':zpath.parent.parent.parent.name,'zip_hash':digest(zpath),'layout_hash':digest(lp),'cam':c is not None,'size':[metric(p[2]-p[0]),metric(p[3]-p[1])],'effective_area':metric(poly.area),'drill_tables':drill,'via_count':len(l['vias']),'distance_by_net':distances(l),'side':side,'ring':sorted(rings),'gaps':obj,'silk':silk,'slots':l['slots'],'cam_ok':c['ok']if c else None}
 require(pos['layout_hash']==digest(lp),'Layout changed during readback')
 pos['cam_report']=None if not c else {key:c[key]for key in ['area_mm2','outline_error_mm','coverage_pct','incl_full_hole_walls_pct','opens','shorts','floating']}
 require(all(row['dims']for row in silk),'Unidentified glyph, check manually')
 return pos


def savevariant(v,tag):
 r=data(v,tag)
 print(v,r['path'],r['distance_by_net'],flush=True)
 for k,b in r['side'].items():print(k,b,flush=True)
 write(v+'-工艺读数.json',json.dumps(r,ensure_ascii=False,indent=1))
 return r
def run(tag):
 d={v:savevariant(v,tag)for v in 'CS'}
 return d


def cleanunits(value):
 return f"{value:.5f}".rstrip('0').rstrip('.')
def verify_loaded(v,r):
 require(r['variant']==v,'variant mismatch')
 lp=L/'电路'/v/'layout.json'
 q=ROOT.parent/v/'native'/r['path']/'reopen'; gp=q/'export'/'Gerber.zip'
 require(digest(lp)==r['layout_hash']and digest(gp)==r['zip_hash']and rd(q/'manifest.json')['design_sha256']==r['layout_hash'],'Source changed, rerun geometry for '+v)
 drc=rd(q/'drc.json')
 require(drc['detail']['state']=='passed'and drc['detail']['failedItems']==0 and drc['rats']['total']==0,'Native DRC changed')
 e=rd(q/'export.json')
 require(e['ok'] and e['files']['Gerber.zip']['sha256']==r['zip_hash'],'Export log differs')
 for side in r['side'].values():
  require(side['mask_pad_delta']==[0.,0.] and side['silk_out_area']==0.,'Review mask expansion or legend outside edge')
 require(len(r['ring'])==42 and len([p for p in r['ring']if p[2]!=p[3]])==16,'Recheck plug and slot counts')
 if not(q/'CAM.json').is_file():
  r['cam']=False;r['cam_report']=None
 if (q/'CAM.json').exists():
  c=rd(q/'CAM.json')
  require(c['gerber_sha256']==digest(gp)and c['layout_sha256']==digest(lp)and c['ok'],'CAM mismatch')
  r['cam_report']={k:c[k]for k in ('area_mm2','outline_error_mm','coverage_pct','incl_full_hole_walls_pct','opens','shorts','floating','slots')}
  require(not c['opens'] and not c['shorts'] and not c['floating'],'Recheck netlist')
  r['cam']=True
  require(c['slots']==len(r['slots']) and c['outline_error_mm']<.006,'profile')
  for side in ('T','B'):
   value=r['side'][side]
   require(abs(min(value['copper_edge'],value['SLOT'][0])-c[side+'_copper_to_edge_mm'])<.003,'Copper to edge differs')
   for val,key in ((value['mask'][0],'min_web_mm'),(value['silk_gap'],'silk_mask_distance_mm'),(value['VIA'][0],'via_to_aperture_mm')):
    require(abs(val-c[side+'_mask'][key])<.003,'Mask or silk readback inconsistent')
  write(v+'-工艺读数.json',json.dumps(r,ensure_ascii=False,indent=1))
def copper(r,f):
 return min(f(t)for t in r['side'].values())
def summarize(d):
 cond=[];cut=[];txt=[];flags=[];notes=[]
 for v,r in d.items():
  verify_loaded(v,r)
  if not r['cam']:notes.append(v+' 尚无与文件哈希匹配的原生 CAM 回读，待核 GKO 轮廓和导通。')
  for k,(g,a,b) in sorted(r['gaps'].items()):
   cut.append(dict(版本=v,孔型=k,最小边距毫米=g,对象一=a,对象二=b))
  for t in r['silk']:
   txt.append(dict(版本=v,面='正'if t['layer']==3 else'反',文字=t['title'],字号=t['sz'],笔宽=t['stroke'],含笔宽高度=t['h'],含笔宽总长度=t['w'],高度中心线系数=t['fc'],原点X=t['x'],原点Y=t['y'],角度=t['rot'],常规高度结果='符合'if t['h']>=1 and t['stroke']>=.15 else '需改字'))
 def add(name,f,lim,criterion,unit='mm',annotation='',check=None,fmt=cleanunits):
  values={v:f(r)for v,r in d.items()}
  passed={v:check(val)if check else val>=lim for v,val in values.items()}
  failed=[v for v,k in passed.items()if not k]
  if failed:flags.append('、'.join(failed)+' 的 '+name)
  cond.append(dict(项目=name,要求=criterion,单位=unit,C=fmt(values['C']),S=fmt(values['S']),结论='需修改或确认'if failed else ('建议复核'if annotation.startswith('复核')else'符合'),说明=annotation))
 add('最小设计走线宽',lambda r:copper(r,lambda a:min(a['widths'])),.10,'≥0.10','mm','实际 GTL / GBL 走线使用的圆形光圈。')
 add('不同网络走线间距',lambda r:r['distance_by_net']['TT'][0],.10,'≥0.10')
 add('不同网络焊盘到走线',lambda r:r['distance_by_net']['PT'][0],.10,'≥0.10')
 add('不同网络焊盘到焊盘',lambda r:r['distance_by_net']['PP'][0],.10,'≥0.10')
 add('不同网络过孔铜环到走线',lambda r:r['distance_by_net']['TV'][0],.10,'≥0.10')
 add('不同网络过孔铜环到焊盘',lambda r:r['distance_by_net']['PV'][0],.10,'≥0.10')
 add('不同网络过孔铜环到过孔铜环',lambda r:r['distance_by_net']['VV'][0],.10,'≥0.10')
 add('光绘不连通铜区间距',lambda r:copper(r,lambda a:a['gap'][0]),.10,'≥0.10','mm','包含铺铜；同面独立多边形最短距离，不等于板厂的整套最小线宽检查。')
 add('最小白油桥',lambda r:copper(r,lambda a:a['mask'][0]),.13,'≥0.13','mm','1 oz 黑、白油按较严标准，另核阻焊桥是否保留。')
 add('过孔孔边至阻焊开窗',lambda r:copper(r,lambda a:a['VIA'][0]),0,'正值、无开窗','mm','不要求堵孔或不透光。',lambda n:n>0)
 add('单边过孔铜环',lambda r:(min(copper(r,lambda a:min(a['via_dia'])),.60)-.3)/2,.05,'≥0.05','mm','按直径差的一半换算，推荐直径差至少 0.15。')
 add('单边插件圆孔焊环',lambda r:copper(r,lambda a:a['PTH_ring'][0]),.25,'建议≥0.25，极限0.18')
 add('单边电镀槽焊环',lambda r:copper(r,lambda a:a['slot_ring'][0]),.25,'建议≥0.25，极限0.18')
 add('过孔孔边到孔边',lambda r:r['gaps']['VIA-VIA'][0],.2,'≥0.20')
 add('插件圆孔/槽相互孔边距',lambda r:min(k[0]for t,k in r['gaps'].items()if set(t.split('-'))<=set(['PTH','槽'])),.45,'≥0.45')
 add('插件圆孔/槽到过孔',lambda r:min(k[0]for t,k in r['gaps'].items()if 'VIA'in t and ('PTH'in t.replace('NPTH','')or '槽'in t)),.45,'按0.45复核','mm','按更严的插件孔间距筛查。')
 add('NPTH 到有铜插件孔或槽',lambda r:min(k[0]for t,k in r['gaps'].items()if 'NPTH'in t and ('PTH'in t.replace('NPTH','')or '槽'in t)),.45,'按0.45复核')
 add('NPTH 到过孔',lambda r:r['gaps']['NPTH-VIA'][0],.45,'按0.45筛查','mm','复核旧问答 0.50 和实际钻孔要求。')
 add('NPTH 到 NPTH',lambda r:r['gaps']['NPTH-NPTH'][0],.45,'按0.45筛查','mm','复核 MX 侧定位孔与过脚孔的残余板材，旧问答 0.50。')
 add('电镀槽宽',lambda r:min(min(p[2:4])for p in r['ring']if p[2]!=p[3]),.5,'≥0.50')
 add('电镀槽全长',lambda r:min(max(p[2:4])for p in r['ring']if p[2]!=p[3]),1.0,'≥1.00')
 add('电镀槽长宽比',lambda r:min(max(p[2:4])/min(p[2:4])for p in r['ring']if p[2]!=p[3]),2,'建议≥2','倍')
 add('无铜通铣槽宽',lambda r:min(p[-1]for p in r['slots']),1,'≥1.00')
 add('铜到外形边',lambda r:copper(r,lambda a:a['copper_edge']),.2,'≥0.20，建议0.30')
 add('铜到内铣槽',lambda r:copper(r,lambda a:a['SLOT'][0]),.2,'≥0.20，建议0.30')
 add('铜到 NPTH 孔边',lambda r:copper(r,lambda a:a['NPTH'][0]),.20,'≥0.20，建议0.30','mm','复核 USB-C 非金属定位孔旁接地脚接近极限。')
 add('丝印笔画',lambda r:min(t['stroke']for t in r['silk']),.15,'≥0.15','mm','取常规字符专门规范，较总览的0.10更严。')
 add('含笔宽字高',lambda r:min(t['h']for t in r['silk']),1,'≥1.00','mm','按每条标签的大写字母和数字量取，板号在内。')
 add('丝印到阻焊开窗',lambda r:copper(r,lambda a:a['silk_gap']),.15,'≥0.15')
 savecsv('两板工艺能力对照.csv',cond); savecsv('各类孔槽边距.csv',cut);savecsv('丝印字高回读.csv',txt)
 return cond,cut,txt,flags,notes


def audit_purchase(d):
 from decimal import Decimal
 b=L/'采购'/'采购清单.csv'
 with b.open('r',encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
 out={}; verify=[]
 for v,r in d.items():
  parts=rd(L/'电路'/v/'layout.json')['parts']
  fit={k for k in parts if not re.fullmatch('TP[0-9]+|H[0-9]+|J[456]',k)}
  chosen=[p for p in rows if p['方案']==v and p['类别']!='工具']
  p01,=[p for p in chosen if p['编号']=='P01']
  geometry=' × '.join(f'{dim:.1f}'for dim in r['size'])
  require('SG12L '+v+' · '+geometry+' mm · FR-4 双面 1.6 mm 1 oz 白油 1 µin 沉金'==p01['料号或规格'],'PCB specification drift')
  m01,=[p for p in chosen if p['编号']=='M01']
  require(all(m01[k]=='170'for k in ('计划购买量','降本询购量','合单购买量')),'M01 print allowance')
  low=sum(Decimal(p['预算整行元']if p['编号']=='P01'else(p['降本目标整行元'] or '0'))for p in chosen)
  reg=sum(Decimal(p['合单预算整行元']or '0')for p in chosen)
  items=[p for p in chosen if p['类别']=='电子与轴体']
  require(len(items)==36,'Unexpected BOM change')
  cnt=collections.Counter();extras=set();total=0
  for p in items:
   refs=[k for k in p['板上位号'].split(',')if k]
   add=[k for k in p['板外手焊'].split(',')if k]
   n=int(p['单台用量']); total+=n
   if refs or add:require(n==len(refs)+len(add),'BOM quantity drift')
   else:require(n==12 and '轴' in p['名称'],'Extra BOM item')
   extras.update(add)
   for k in refs:
    part=parts[k]
    require((p['名称'],p['封装'])==(part['value'],part['pkg']),'Part mismatch '+k)
    cnt[k]+=1
   verify.append(dict(方案=v,编号=p['编号'],名称=p['名称'],封装=p['封装'],板上位号=p['板上位号'],板上数=len(refs),板外手焊=p['板外手焊'],插入轴体=n if not refs and not add else 0,单台用量=n,核对='板上值及封装匹配' if refs else '轴体装入热插拔座'))
  require(cnt==collections.Counter(fit) and total==157,'Component placement not bijective')
  require(extras==({'K1','K5','K9','L1','L5','L9'}if v=='S'else set()),'Check manual assembly list')
  out[v]={'amount':p01['预算整行元'],'low':f'{low:.2f}','reg':f'{reg:.2f}','refs':len(fit),'n':len(items),'off':len(extras),'area':geometry,'what':p01['说明']}
 savecsv('采购与两板位号对照.csv',verify)
 return out,digest(b)


def limit_samples(d):
 checks=[]; counts={}
 for v,r in d.items():
  l=rd(L/'电路'/v/'layout.json')
  # No approximation for the centres, slot radii or the outside of a rectangular USB pad.
  def mark(why,a,b,gap,min_rule,unit='mm'):
   t={'版本':v,'复核项':why,'对象甲':a,'对象乙':b,'边距毫米':round(gap,6),'参考毫米':min_rule}
   checks.append(t)
  groups=holes(l)
  cl=[centerline(shp)for _,_,shp in groups]
  for i,(ca,ra) in enumerate(cl):
   A,a,_=groups[i]
   if A!='NPTH':continue
   for j,(cb,rb) in enumerate(cl):
    B,b,_=groups[j]
    if B=='NPTH' and i>=j:continue
    gap=ca.distance(cb)-ra-rb
    if gap<.50-1e-7:mark('NPTH 至 '+B+'，旧问答',a,b,gap,.50)
   for p in l['pads']:
    if p['plated']:
     gap=ca.distance(padshape(p))-ra
     if gap<.30-1e-7:mark('NPTH 至焊盘，设计安全距离',a,p['ref']+'.'+p['pin']+' '+str(p['net']),gap,.30)
  sub=[p for p in checks if p['版本']==v]
  counts[v]=[sum(1 for p in sub if k in p['复核项'])for k in ['至 NPTH','至 VIA','至焊盘']]
  nom=min(p['边距毫米']for p in sub if '至焊盘' in p['复核项'])
  require(abs(nom-copper(r,lambda a:a['NPTH'][0]))<.001,'New NPTH critical copper, audit again')
  require(nom>=.2-1e-7,'NPTH to pad below .2 mm')
  require(all('J1.' in p['对象甲'] or 'J2.'in p['对象甲'] or 'K' in p['对象甲']for p in sub),'Review new mounting hole')
 savecsv('待确认孔位.csv',checks)
 return counts


def billing(v,r):
 l=rd(L/'电路'/v/'layout.json')
 # Perimeter deliberately follows both sides of the two mechanical cutouts.
 outline_mm=Polygon(l['edge']).length
 routes_mm=sum(2*math.dist((x,y),(u,vv))+math.pi*w for x,y,u,vv,w in r['slots'])
 gko=r['gko']['area_mm2']
 bore=0.;sidewalls=0.; extra=0; drillcount=0
 for kind,n,geo in holes(l):
  if kind=='SLOT':continue
  center,rad=centerline(geo)
  bore+=math.pi*rad**2+2*rad*center.length
  if kind!='NPTH':sidewalls+=1.6*(2*math.pi*rad+2*center.length)
  if kind=='槽':extra+=2*math.pi*rad+2*center.length
  drillcount+=1
 require(drillcount==sum(r['drill_tables'][f'Drill_{ty}_Through.DRL']for ty in ('PTH','NPTH')),'Drill count differs')
 exposed=sum(s['mask_open_area']for s in r['side'].values())
 top=100*(exposed+sidewalls)/(2*(gko-bore))
 gold=100*exposed/(2*gko)
 if r['cam_report']:
  require(abs(gold-r['cam_report']['coverage_pct'])<.01 and abs(top-r['cam_report']['incl_full_hole_walls_pct'])<.01,'Coverage check failed')
 require(top<30.,'Review ENIG cost')
 return dict(版别=v,外框毫米=round(outline_mm,3),无铜铣槽周长合计毫米=round(routes_mm,3),扣两长槽面积平方毫米=round(gko,3),单板钻孔记录=drillcount,钻孔记录每平方米=round(drillcount*1e6/gko),锣程米每平方米=round((outline_mm+routes_mm)*1000/gko,2),双面开窗铜平方毫米=round(exposed,3),双面开窗占比百分数=round(gold,4),计入全部镀孔孔壁占比百分数=round(top,4),外接矩形五片平米=round(math.prod(r['size'])*5/1e6,6),若触发键盘费按外接矩形五片估算元=round(100+300*math.prod(r['size'])*5/1e6,2))


def printed_parts():
 def load_csv(p):
  with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
 def key(t):return (t['板型'],t['键帽'])
 base=L/'结构'/'分色排版'
 mass=load_csv(base/'各套用量.csv')
 subsets=load_csv(base/'单色零件.csv')
 quoted=load_csv(L/'采购'/'分色代打询价.csv')
 checked=[]
 require(len(mass)==4 and len(quoted)==28,'Print sets changed')
 for st in mass:
  rows=[r for r in quoted if key(r)==key(st)]
  require(len(rows)==7 and sum(int(r['件数'])for r in rows[:5])==29 and sum(int(r['件数'])for r in rows[5:])==10,'Print count differs')
  for i,row in enumerate(rows,start=1):
   require((L/'结构'/row['文件位于结构文件夹']).is_file() and int(row['打印份数'])==1,'Print path or quantity mismatch')
   if i>5:continue
   parts=[r for r in subsets if key(r)==key(st)and int(r['分色'][:2])==i]
   require(sum(int(p['件数'])for p in parts)==int(row['件数']),'Tray part count')
   net=sum(float(p['成品实心 g'])for p in parts)
   gross=net+sum(float(p['支撑估算 g'])+float(p['外圈估算 g'])for p in parts)
   require(abs(net-float(row['成品实心克']))<.005 and abs(gross-float(row['含支撑及外圈估克']))<.005,'Print mass differs '+row['文件位于结构文件夹'])
  booked=sum(float(p['含支撑及外圈估克'])for p in rows[:5])+float(st['十件试装含支撑及外圈 g'])
  total=float(st['合计估算 g'])
  require(abs(booked-total)<.025 and total<=170.,'Print mass or allowance')
  checked.append(dict(板型=key(st)[0],键帽=key(st)[1],正式件=29,试样=10,文件数=7,分色估算克=total,预留克=170,余量克=round(170-total,3)))
 savecsv('分色代打用量核对.csv',checked)
 return '～'.join(str(fn(x['分色估算克']for x in checked))for fn in [min,max])


def reportfigures(d):
 rows=[]
 for v,r in d.items():
  for lab in ['数字','大写字母']:
   ok='0123456789'if lab=='数字'else'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
   vals=[x for t in r['silk']for x in t['dims']if x[0]in ok]
   def lim(i):
    data=[t[i]for t in vals]
    return f'{min(data):.4f}～{max(data):.4f}'
   rows.append(dict(方案=v,字符集=lab,字符数=len(vals),含笔画高毫米=lim(3),中心线高除以字号=lim(2),中心线宽除以字号=lim(1)))
   require(min(t[3]for t in vals)>=1,'Glyph too short')
 savecsv('数字与字母尺寸.csv',rows)
def doc(d,cond,cut,txt,flags,notes):
 c,s=d['C'],d['S']
 count=limit_samples(d)
 buy,bomhash=audit_purchase(d)
 reportfigures(d)
 bills={v:billing(v,r)for v,r in d.items()}
 savecsv('制板附加费几何筛查.csv',list(bills.values()))
 cc,ss=bills.values()
 b,y=buy.values()
 tbl='\n'.join(f"| {t['项目']} | {t['要求']} | {t['C']} | {t['S']} | {t['结论']} |"for t in cond)
 def row(v):
  a=d[v];q=buy[v];u=a['drill_tables'];sk=a['silk']
  gr='通过' if a['cam']else'待生成'
  return f"| {v} | {q['area']} | {u['Drill_PTH_Through.DRL']} | {a['via_count']} | {u['Drill_NPTH_Through.DRL']} | {len(sk)} | {gr} |"
 links=[]
 for v,r in d.items():
  path=f"../{v}/native/{r['path']}/reopen"
  cp=(f"[CAM]({path}/CAM.json)"if r['cam']else'待生成 CAM')
  links.append(f"- {v}　[重开导出包]({path}/export/Gerber.zip) · [DRC]({path}/drc.json) · {cp} · [设计](../../电路/{v}/layout.json) · [完整读数]({v}-工艺读数.json)\n  - Gerber SHA-256　{r['zip_hash']}\n  - 设计 SHA-256　{r['layout_hash']}")
 def sl(r):
  x,y,X,Y,w=r['slots'][0]
  require(len(r['slots'])==2 and w==1.6 and r['slots'][1][4]==1.6,'Recheck slot values')
  return math.dist((x,y),(X,Y))+w
 reasons='、'.join([*notes,*flags])
 if reasons:verdict='**仍有未通过或未完成项。** '+reasons
 else:verdict='**两版通过本地几何和文件一致性筛查，制板前需确认孔位和铣边费。** 已检查的现行公开数值下限未发现明确越线。键轴孔距低于一条历史问答的要求，连接器定位孔至铜也低于优化指南建议，不能按无条件通过处理。'
 due=('重开工程 DRC 各 0 条失败、0 根飞线。两份本地 CAM 检查通过，开路、短路、悬空铜均为 0。'if all(r['cam']for r in d.values())else'已核重开工程 DRC，缺失的 CAM 结果待验证。')
 txt=f"""# 拾光 L · 嘉立创两层沉金板工艺核验

{verdict}

主推 C 整板，S 仅作备选。两者均为单板独立交货，每款试算 5 片，只装其中一片。{due} 本地检查未上传文件、未提交生产、未付费。板厂审核、装配公差、上电、USB 与射频性能均未由这一检查证明。

## 下单前先确认三件事

1. **USB-C 定位孔。** J1、J2 共 4 个 Ø0.60 无铜定位孔。每个孔离相邻地脚约 0.200100 mm，离相邻电源脚约 0.234883 mm。前者相对[无铜孔到线边的 0.20 mm 问答](https://www.jlc.com/portal/q1i49951.html)几乎没有余量，两者都低于[锣边及无铜孔安全距离指南](https://www.jlc.com/portal/server_guide_39801.html)的 0.30 mm。逐一核对生产稿中 A1B12、A12B1、A4B9、A9B4 是否因避孔缩铜、缩窗，确认有效焊接面积仍能满足 HRO 插座。若不接受，先改封装并试插，再重新导出和复核。
2. **MX 安装孔。** Ø1.75 定位孔与 Ø3.00 过脚孔中心横纵偏移 1.27 和 2.54 mm，按中心距减半径和，剩余 {c['gaps']['NPTH-NPTH'][0]:.6f} mm。C 有 {count['C'][0]} 对，S 有 {count['S'][0]} 对。C 另有 K11 定位孔到第 82 颗 GND 过孔 {c['gaps']['NPTH-VIA'][0]:.6f} mm。均低于[2020 年嘉立创无铜孔问答](https://m.jlc.com/portal/q1i19245.html)的 0.50 mm。当前[工艺总览](https://www.jlc.com/portal/vtechnology.html)分别给出有铜插件孔间距 0.45 mm 和过孔间距 0.20 mm，未明确统一取消上述无铜孔口径。应请工程确认孔间残料完整、成品孔径可靠。如需 0.50 mm，需连同轴脚、轴座与定位板公差重新配合。勿直接缩小安装孔。详见[全部临界坐标](待确认孔位.csv)。
3. **键盘板是否加价。** [硬板附加费第七节](https://www.jlc.com/portal/server_guide_53841.html)对密集镂空锣槽型键盘板另列工艺费。本设计只有两条内铣槽，按键孔为圆钻，仍需板厂按文件判定。若归类，该条目给出的外形公差仍为 ±0.20 mm。按工程费 ¥100 加 ¥300/m²、以五片外接矩形示算，C 约 ¥{cc['若触发键盘费按外接矩形五片估算元']:.2f}、S 约 ¥{ss['若触发键盘费按外接矩形五片估算元']:.2f}。这是可能的附加费用量级，不与已见的普通参数报价直接相加。最终以审单面积、工艺类别和报价为准。

## 板厂参数和图纸识别

按[硬板工艺能力](https://www.jlc.com/portal/vtechnology.html)、[白油黑字答复](https://m.jlc.com/portal/q1i12049.html)和[沉金单位说明](https://www.jlc.com/portal/server_guide_51001.html)，选 FR-4 双层、成品厚度 1.6 mm、外层 1 oz、白色阻焊、黑色字符、1 U″ 沉金、普通过孔盖油、单片出货。1 U″ 指 1 微英寸，约 0.0254 µm。颜色、金厚、基材和铜厚是下单参数，Gerber 无法证明实物厚度和颜色。默认不加 SMT、钢网、拼板、背钻、填孔或金属包边。

| 版本 | 外接尺寸 mm | PTH 主表总数 | 其中过孔 | NPTH 圆孔 | 丝印标签 | 配对 CAM |
|---|---|---:|---:|---:|---:|---|
{row('C')}
{row('S')}

- **钻孔主表。** 每版 26 个有铜圆孔和 16 个电镀长槽，另有 Ø0.30/0.60 的过孔。Drill_PTH_Through_Via.DRL 是 Drill_PTH_Through.DRL 中过孔的子集，已按孔径与坐标对照，勿重复加工。Drill_NPTH_Through.DRL 全为无铜圆孔。
- **有铜槽。** J1/J2 固定脚各两只 0.65 × 1.45 和两只 0.65 × 1.75，E1～E4 每只两个 1.55 × 3.80。尺寸包含两个半圆端。均在 PTH 钻孔表用 G85 描述，需要槽壁金属化。核对槽宽、全长和数量，尤其 USB-C 最小单边焊环仅 0.26 mm。
- **无铜槽。** GKO 有一个外轮廓和两个闭合内轮廓。两条均宽 1.60，单槽全长 C {sl(c):.2f}、S {sl(s):.2f} mm，槽间距按边至边为 {c['gaps']['SLOT-SLOT'][0]:.2f} mm，贯穿铣空。请确认预览实际挖空，保留两端圆角。无铜槽不在 PTH 钻孔表。
- **拼板和邮票孔。** 当前无拼板、V 割、邮票孔连接或半孔。四个 Ø0.60 孔用于 USB-C 定位。若另做拼板，按[邮票孔制作规范](https://www.jlc.com/portal/server_guide_10181.html)重排，一组建议 5～8 个 Ø0.60 无铜孔。常用板间空隙 1.6 或 2 mm，普通工艺边至少 3 mm，嘉立创 SMT 按 5 mm 并重核光点与定位孔。改 V 割的铜距需另按 0.40 mm 检查。现有报价不适用于改版拼板。

## 几何实测

根据[嘉立创双层板能力及公差表](https://www.jlc.com/portal/vtechnology.html)、[常规字符设计规范](https://www.jlc.com/portal/server_guide_10417.html)与[过孔处理要求](https://www.jlc.com/portal/server_guide_15544.html)筛查。除槽长宽比外单位均为 mm，取双面最小值。NPTH 的 0.45 仅作横向筛查，按上文旧问答另行送审。“符合”仅针对本行列出的规则。

| 项目 | 公开限值或本次筛查值 | C | S | 结论 |
|---|---|---:|---:|---|
{tbl}

- [逐项数据和限值说明](两板工艺能力对照.csv) · [孔与槽各组合最近一对](各类孔槽边距.csv) · [每个标签](丝印字高回读.csv) · [字符高度与宽度系数](数字与字母尺寸.csv)
- 编辑器字号 1.86～1.92 mm，输出实际笔画 0.16 mm。总览的字粗 0.10 mm 与专门规范不同，普通字符按更严的 0.15 mm。字高取数字、大写字母的墨迹外包高度，连接号等标点只按笔画判断。字宽随字符变化，位号范围以实际光绘笔画为准。
- USB-C 临界距离直接按圆心到矩形的距离减孔半径。表中 Gerber 圆弧离散约为 0.20014 mm，与解析值差小于 0.001 mm。此处优先采用解析值 0.20010，不能把显示精度当作板厂加工精度。

## 生产稿与补偿

- [制造工艺要求](https://www.jlc.com/portal/1/serviceGuide)区分插件孔和导通过孔。普通有铜插件圆孔成品直径公差为 +0.13/−0.08 mm，NPTH 为 ±0.10 mm。先按器件公差评估成品可插入性。工厂对有铜插件孔作孔径补偿，导通过孔未必按相同方式补偿，勿二次放大钻孔。电镀长槽的端部、角度和镀后可用宽度另请确认。
- [阻焊设计说明](https://www.jlc.com/portal/server_guide_34402.html)列出 LDI 新工艺常规开窗与焊盘等大。两版铜焊盘与对应阻焊光圈中心、形状及尺寸已比对，单边扩展为 0，窄处白油桥 0.16 mm。送审后重点核对 E1.MP2 附近与 R9、USB-C 密脚、U2、U6 处是否保留油桥。过孔设计为盖油，无开窗，孔壁和孔心仍可能透光，不要求塞孔或填平。
- [公差表](https://www.jlc.com/portal/vtechnology.html)列有 1.6 mm 板厚 ±10%（1.44～1.76 mm）、线宽 ±20%、普通铣边 ±0.20 mm。外壳定位与端口插入要在公差范围内试装。普通稿的外形与内铣槽铜距已高于 0.30 mm。复核生产稿时再看缩铜、移字、客编位置、两处内槽、USB 外壳槽与过孔盖油，保留人工确认。

## 工艺与首购费用交叉核实

| 同一台，只选一版 | C 主推 | S 备选 |
|---|---:|---:|
| 五片正常参数试算，运费另计 | ¥{b['amount']} | ¥{y['amount']} |
| 无券小批整套目标，含板费和预留运费 | ¥{b['low']} | ¥{y['low']} |
| 无券合单整套预算，含板费和预留运费 | ¥{b['reg']} | ¥{y['reg']} |
| 每台板上实装 / 板外补焊 / 插入轴体 | {b['refs']} / {b['off']} / 12 | {y['refs']} / {y['off']} / 12 |
| 钻孔表记录折每平方米 | {cc['钻孔记录每平方米']} | {ss['钻孔记录每平方米']} |
| 外轮廓及无铜铣槽估算锣程 m/m² | {cc['锣程米每平方米']:.2f} | {ss['锣程米每平方米']:.2f} |
| 双面开窗铜占比 | {cc['双面开窗占比百分数']:.2f}% | {ss['双面开窗占比百分数']:.2f}% |
| 将所有镀孔孔壁也计入并扣除孔洞 | {cc['计入全部镀孔孔壁占比百分数']:.2f}% | {ss['计入全部镀孔孔壁占比百分数']:.2f}% |

[嘉立创硬板试算入口](https://www.jlc.com/newOrder/)的普通参数报价已含两次手动确认。C 为工程费 20、板费 31.83、喷镀 108.25、确认 3，S 为板费 20、喷镀 106.56、确认 3。试算未含板厂可能根据文件审核新增的难度费。两种采购路径均按五片板整笔付款，均使用可共享的焊接工具。省钱路径还依赖共享焊材、拆包小批料价和代打起价，合单路径已单列焊材。均非结算价，无优惠券假设。

[附加费标准](https://www.jlc.com/portal/server_guide_53841.html)列出高密度钻孔（超过 15 万孔/m²）、大于 1 mm 的锣槽锣程（达到 120 m/m²）与大面积沉金（超过 30%）。[几何筛查](制板附加费几何筛查.csv)三项均低于对应参考值。分母用扣除两内槽后的板面积，钻孔表一条 G85 计一个槽记录，有铜槽按钻孔处理，锣程按外轮廓加两个内槽周长。实际逐刀孔数、刀路、沉金面积和收费按工程处理结果。以上三项均无法排除第七节的键盘板单独归类。

每版采购表 36 组电子料和轴体的单台需求共 157 件。按位号逐一比对设计值、封装与单台数量，S 的 K1/K5/K9 和 L1/L5/L9 在左支架另焊，H、TP 及 J4/J5/J6 无需另买器件。对照未替代具体供应商图纸、替代料和库存核实。可从[采购路径](../../采购/C整板采购路径.md)、[动态核价](../../采购/采购清单.html)、[逐项选型](../../采购/36项选型复核.csv)、[本次位号对照](采购与两板位号对照.csv)和[另计的代焊方案](../../采购/焊接选项.md)查明细。

[按采购分色单逐一核对](分色代打用量核对.csv)，四种板型与配色组合均为 29 件成品加 10 件试装件。按[结构用量表](../../结构/分色排版/各套用量.csv)计入支撑与外圈后，每套约 {printed_parts()} g，采购表均预留 170 g。该值取自几何估计，实际打印和选材以切片确认。\n\n## 追溯与复算

{chr(10).join(links)}
- [采购明细](../../采购/采购清单.csv) SHA-256　{bomhash}

[本地脚本](工艺对照.py)只读重开导出的 Gerber、Excellon 与同版设计、核验及采购数据。铜箔与阻焊按正负极性合并。异网线、焊盘和过孔用设计数据按面遍历，另用光绘图形计算独立铜区的最短间距。线宽取实际使用的走线光圈，不涵盖同网络所有铺铜颈部、尖角或板厂光绘补偿。孔距按中心线和半径解析计算，GKO 和光绘圆弧用折线近似。两套程序之间允许极小离散差异。

在本目录用 Python 3.10+、NumPy、Shapely 2.x 和 gerbonara 执行下列命令。优先使用本机环境，缺少 gerbonara 时会尝试本地依赖。改版后请重跑完整程序，新机型或新封装还应同步审查说明文字和限值。

    python -B 工艺对照.py --tag R5

只刷新采购或匹配同一几何的新 CAM 报告时可在末尾加 --report。该模式核验导出包、设计摘要与 DRC，再复算采购和筛查表。输出数据不应在脱离原文件后作为板厂审核凭证。
"""
 write('工艺合规说明.md',txt)
 print(verdict)
 print('BOM checked',b['reg'],y['reg'],'critical locations',count)
 if flags:raise SystemExit(1)


if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('--tag',default='R5')
 ap.add_argument('--one',choices=('C','S'))
 ap.add_argument('--report',action='store_true',help='Recheck hashes, DRC and CAM, then refresh only the report')
 args=ap.parse_args()
 if args.one:savevariant(args.one,args.tag)
 else:
  d={v:rd(ROOT/(v+'-工艺读数.json'))for v in 'CS'} if args.report else run(args.tag)
  require(all(r['path'].endswith('-project'+args.tag)for r in d.values()),'Cached revisions mismatch')
  doc(d,*summarize(d))
