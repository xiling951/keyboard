"""Read-only R5 / G4 review of manufacturer dimensions and spacing. Python 3.10+, stdlib only."""
from pathlib import Path
from collections import Counter
from math import hypot,dist
import csv,hashlib,sys,ctypes,math,re,zipfile,json,os
out=Path(__file__).resolve().parent
root=out.parents[3]
L=root/'06-拾光L蓝牙版'
D=root/'_work/sgl/docs';W=root/'_work/sgl/buy'
def peak_mb():
 if os.name=='nt':
  class MemInfo(ctypes.Structure):
   _fields_=[('cb',ctypes.c_uint32),('faults',ctypes.c_uint32),('peak',ctypes.c_size_t),('rest',ctypes.c_size_t*7)]
  data=MemInfo()
  data.cb=ctypes.sizeof(data)
  fn=ctypes.windll.psapi.GetProcessMemoryInfo
  fn.argtypes=[ctypes.c_void_p,ctypes.POINTER(MemInfo),ctypes.c_uint32]
  if not fn(ctypes.c_void_p(-1),ctypes.byref(data),data.cb):raise ctypes.WinError()
  return round(data.peak/1048576,1)
 import resource
 return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1048576 if sys.platform=='darwin'else 1024),1)
def check(cond,mes):
 if not cond:raise ValueError(mes)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  while d:=f.read(512*1024):h.update(d)
 return h.hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def write(n,data):
 with (out/n).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def gel(text):
 check('%FSLAX45Y45*%'in text and '%MOMM*%'in text,'Gerber scale')
 sizes={k:(letter,float(x),float(y or x))for k,letter,x,y in re.findall(r'%ADD(\d+)([COR]),([0-9.]+)(?:X([0-9.]+))?\*%',text)}
 rects={}
 for line in text.split('G04 Pad Start*')[1].split('G04 Pad End*')[0].splitlines():
  if not line.strip():continue
  if a:=re.fullmatch(r'G54D(\d+)\*',line):shape=sizes[a[1]];continue
  p=re.fullmatch(r'(?:G01)?X(-?\d+)Y(-?\d+)D03\*',line)
  check(p,line)
  xy=int(p[1])/1e5,-int(p[2])/1e5
  check(xy not in rects,'Duplicate flash')
  rects[xy]=shape
 return rects
def bore(text):
 check('METRIC'in text and 'G90'in text,'Excellon')
 size={i:float(d)for i,d in re.findall(r'^T(\d+)C([\d.]+)',text,re.M)}
 for line in text.splitlines():
  if t:=re.fullmatch(r'T(\d+)',line):d=size[t[1]]
  elif line.startswith('X'):
   if 'G85'in line:continue
   m=re.fullmatch(r'X(-?[\d.]+)Y(-?[\d.]+)',line)
   check(m,line)
   yield float(m[1]),-float(m[2]),d
def boxgap(x,y,cx,cy,w,h):return hypot(max(abs(x-cx)-w*.5,0),max(abs(y-cy)-h*.5,0))
def seggap(p,a,b):
 x,y=p;u,v=a;dx=b[0]-u;dy=b[1]-v
 frac=min(1,max(0,((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy or 1)))
 return hypot(x-u-frac*dx,y-v-frac*dy)
def pointgap(p,x,y,w,h,rect):
 if rect:return boxgap(*p,x,y,w,h)
 d=min(w,h)
 return seggap(p,(x-(w-d)/2,y-(h-d)/2),(x+(w-d)/2,y+(h-d)/2))-d/2
def vialimits(l,x,y):
 pt=(x,y);checks={}
 for j,(a,b,c,u,v)in enumerate(l['slots']):
  checks['内槽'+str(j)]=seggap(pt,(a,b),(c,u))-v/2-.3
 checks['板边']=min(seggap(pt,a,b)for a,b in zip(l['edge'],l['edge'][1:]+l['edge'][:1]))-.3
 samples=[]
 for k,p in enumerate(l['pads']):
  a,b=p['x'],p['y'];d=p['drill']
  if d:
   w,h=d if isinstance(d,list)else (d,d)
   samples.append(('孔',pointgap(pt,a,b,w,h,False)-.15,f"{p['ref']}@{a:g},{b:g}"))
  if p['net']!='GND' or not p['plated']:
   gap=pointgap(pt,a,b,p['w'],p['h'],p['form']=='rect')-.3
   samples.append(('焊盘'if p['plated']else'无铜孔至铜环',gap,f"{p['ref']}.{p['pin']}@{a:g},{b:g}"))
  if p['plated']:samples.append(('孔口至开窗',pointgap(pt,a,b,p['w'],p['h'],p['form']=='rect')-.15,p['ref']+'.'+p['pin']))
 for i,(n,z,w,a,b,c,d)in enumerate(l['tracks'],1):
  if n!='GND':samples.append(('走线',seggap(pt,(a,b),(c,d))-w/2-.30,f't{i} {n}'))
 for i,(n,a,b,d,h)in enumerate(l['vias'],1):
  if i==82:continue
  samples.append(('其他过孔',dist(pt,(a,b))-.15-h/2,f'v{i} {n}'))
  if n!='GND':samples.append(('异网过孔铜环',dist(pt,(a,b))-.30-d/2,f'v{i} {n}'))
 for kind in sorted({a for a,g,o in samples}):
  nearest=min((g,o)for a,g,o in samples if a==kind)
  checks[kind+' '+nearest[1]]=nearest[0]
 return {k:round(v,6)for k,v in checks.items()}
def target(v,l,x,y,u,w):
 parts=l['parts']
 def measure(ref,xx,yy):return parts[ref]['x']+xx,parts[ref]['y']+yy
 raw=sorted((p['ref'],p['x'],p['y'],p['drill'])for p in l['pads']if not p['plated']and p['drill'])
 # Each NPTH record associated to design identity at the actual drill position.
 check(Counter(x)==Counter((a,b,d)for ref,a,b,d in raw),'NPTH data mismatch')
 check(Counter(y)==Counter((a,b,d)for net,a,b,dout,d in l['vias']),'via data mismatch')
 for ref,a,b,d in raw:
  if ref.startswith(('K','J')):
   check((a,b,d)in x,'Missing drill')
 check(set(k for k in parts if re.fullmatch(r'K\d+',k))=={'K'+str(i)for i in range(1,13)if v=='C'or i not in (1,5,9)},'Unexpected key locations')
 def assertpad(ref,pin,tx,ty,pw,ph):
  r,=[p for p in l['pads']if p['ref']==ref and p['pin']==pin]
  key=round(tx,5),round(ty,5)
  check(r['form']=='rect'and key==(r['x'],r['y'])and(r['w'],r['h'])==(pw,ph),ref+pin+' design changed')
  for layer,shape in u.items():
   check(shape[key]==('R',pw,ph),str((ref,pin,layer,shape[key],pw,ph)))
  return *key,pw,ph
 for ref in ['J1','J2']:
  def orient(k,t):return measure(ref,k,t) if ref=='J1'else measure(ref,-t,k)
  def size(a,b):return(a,b)if ref=='J1'else(b,a)
  allpins=('A1B12','A4B9','B8','A5','B7','A6','A7','B6','A8','B5','A9B4','A12B1')
  loc=(-3.2,-2.4,-1.75,-1.25,-.75,-.25,.25,.75,1.25,1.75,2.4,3.2)
  land={pin:assertpad(ref,pin,*orient(delta,6.86),*size(.6 if abs(delta)>2 else .30,1.14))for pin,delta in zip(allpins,loc)}
  for dx in [-2.89,2.89]:
   a,b=map(lambda q:round(q,5),orient(dx,5.79))
   check((a,b,.6)in x,'locator')
   for pin,pad in land.items():
    gap=boxgap(a,b,*pad)-.3
    if gap<.3:w.append(dict(版本=v,位置=ref,孔心X=a,孔心Y=b,孔径=.6,对物=pin,边距=round(gap,7),检查值=.30))
 for ref in sorted(k for k in parts if re.fullmatch(r'K\d+',k)):
  for a,b,d in [(0.,0.,4.),(5.08,0.,1.75),(-5.08,0.,1.75),(3.81,2.54,3.),(-2.54,5.08,3.)]:
   px,py=measure(ref,a,b)
   check((round(px,5),round(py,5),d)in x,ref+' holes')
  assertpad(ref,'1',*measure(ref,7.085,2.54),2.55,2.5)
  assertpad(ref,'2',*measure(ref,-5.842,5.08),2.55,2.5)
 for i,(ref,a,b,d)in enumerate(raw):
  for ref2,X,Y,D in raw[i+1:]:
   g=hypot(X-a,Y-b)-(d+D)/2
   if g<.50:w.append(dict(版本=v,位置=ref,孔心X=a,孔心Y=b,孔径=d,对物=f'{ref2} Ø{D:g} @({X:g},{Y:g})',边距=round(g,7),检查值=.50))
  for k,(n,X,Y,o,h)in enumerate(l['vias'],1):
   g=hypot(X-a,Y-b)-(d+h)/2
   if g<.50:w.append(dict(版本=v,位置=ref,孔心X=a,孔心Y=b,孔径=d,对物=f'v{k} {n} Ø{h:g} @({X:g},{Y:g})',边距=round(g,7),检查值=.50))
def alternatives(v,l):
 # No files are regenerated. Compare only mechanical clearance and hole-to-via.
 hk=[];mx=[]
 for diameter in [.60,.55,.50]:
  for dy in [0,.040,.05,.10,.12]:
   edge=.50+dy
   hk.append(dict(定位孔径=diameter,整排后移=dy,地脚最短间隙=round(hypot(edge,.01)-diameter/2,6),电源脚最短间隙=round(hypot(edge,.19)-diameter/2,6),地脚名义间隙是否达标=hypot(edge,.01)-diameter/2>=.30,孔径按正公差后的地脚间隙=round(hypot(edge,.01)-(diameter+.1)/2,6),是否原图标称=(diameter==.6 and not dy)))
 for opt in [1.75,1.70,1.67,1.65,0]:
  for via in ([46.8,46.50]if v=='C'else[None]):
   bores=[]
   for p in l['pads']:
    if p['plated']or not p['drill']:continue
    d=p['drill']
    if p['ref'].startswith('K')and d==1.75:
     if not opt:continue
     d=opt
    bores.append((p['ref'],p['x'],p['y'],d))
   non=min((hypot(X-x,Y-y)-(D+d)/2,n,t)for i,(n,x,y,d)in enumerate(bores) for t,X,Y,D in bores[i+1:])
   ph=min((hypot(X-x,(via if via and i==82 else Y)-y)-(D+d)/2,n,i)for n,x,y,d in bores for i,(_,X,Y,od,D)in enumerate(l['vias'],1))
   mx.append(dict(版本=v,侧孔直径或取消=opt or '取消',地过孔82纵坐标=via or '原样',无铜孔对最短=round(non[0],6),无铜孔至过孔最短=round(ph[0],6),最窄处位置=ph[1]+'/v'+str(ph[2]),两项均达到旧问答半毫米=bool(min(non[0],ph[0])>=.50)))
 return hk,mx
def main():
 results=[];summ=[];metrics={};mx=[]
 for v in 'CS':
  lp=L/'电路'/v/'layout.json'
  layout=read(lp)
  for tag in ('R5','G4'):
   project='SG12L'+('-S'if v=='S'else'')+'-project'+tag
   q=L/'核验'/v/'native'/project/'reopen'
   z=q/'export'/'Gerber.zip'
   check(sha(z)==read(q/'export.json')['files']['Gerber.zip']['sha256']==sha(L/'制板'/v/project/'Gerber.zip'),'release mismatch')
   check(read(q/'manifest.json')['design_sha256']==sha(lp),'layout mismatch')
   with zipfile.ZipFile(z)as f:
    x=list(bore(f.read('Drill_NPTH_Through.DRL').decode()))
    y=list(bore(f.read('Drill_PTH_Through_Via.DRL').decode()))
    check(Counter(y)<=Counter(bore(f.read('Drill_PTH_Through.DRL').decode())),'via not in master')
    u={ext:gel(f.read(next(n for n in f.namelist()if n.endswith('.'+ext))).decode())for ext in ('GBL','GBS','GBP')}
    rows=[]
    target(v,layout,x,y,u,rows)
    check(len(rows)==(21 if v=='C' else 17),'limits changed')
    for r in rows:r['工程']=tag
    results.extend(rows)
    summ.append(dict(工程=project,板型=v,孔数=len(x),过孔数=len(y),临界对数=len(rows),SHA256=sha(z)))
  hk,ms=alternatives(v,layout);mx.extend(ms)
  if v=='C':
   check(layout['vias'][81]==['GND',52.8,46.8,.6,.3],'v82 moved')
   for t in [1042,1043]:
    segment=layout['tracks'][t-1]
    check(segment[0]=='GND' and segment[2]==.195 and segment[3]==segment[5]==52.8,'C route changed')
   for Y in [46.8,46.5]:metrics[str(Y)]=vialimits(layout,52.8,Y)
 write('MX名义间隙备选.csv',mx);write('HRO名义间隙备选.csv',hk)
 write('Gerber核对.csv',summ);write('临界孔盘.csv',results)
 check(sha(L/'设计'/'footprints.py')=='e12e25f2d4db06ffb00c567f68d9bef05ea336ef443f3285437c40eef5df2faf','Footprint source changed')
 metrics['footprints_sha256']=sha(L/'设计'/'footprints.py')
 metrics['datasheet_sha256_at_review']={'C.pdf': '6ae33d50ac47820114661138dc4e4659f40fdc5d4f485b46685dfec338da1a9e', '51853006.pdf': '94376d318d257927c4a6d92523f03d8d39d40bd2b6210dcb7dbaca5f105a459b', '51650379.pdf': 'bad0006527123582fe488f0d8424a29ee5acebbaf12f6d65160149ef425239ac'}
 for q in [D/'C.pdf',W/'51853006.pdf',W/'51650379.pdf']:
  if q.exists():check(sha(q)==metrics['datasheet_sha256_at_review'][q.name],'Recheck changed PDF '+q.name)
 metrics['peak_MiB']=peak_mb()

 (out/'过孔评估.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps(metrics,ensure_ascii=False))
if __name__=='__main__':main()
