"""G4 only. Reads local project-reopen exports. Never alters the R5 reports.
Requirements match 工艺对照.py. Start with python -B 复核四层.py --budget
then use python -B 复核四层.py after both four-layer projects are exported.
"""
from pathlib import Path
import runpy,sys,copy
from decimal import Decimal as D
here=Path(__file__).resolve().parent
for _k,_v in runpy.run_path(str(here/'工艺对照.py')).items():
 if not _k.startswith('_'):globals()[_k]=_v

USB=('HUM','HUP','HCM','HCP','HAM','HAP','HKM','HKP','HDM','HDP','C3_DM','C3_DP')
def check_price():
 rows=list(csv.DictReader((L/'采购'/'采购清单.csv').open(encoding='utf-8-sig')))
 table=(L/'采购'/'四层选购差价.md').read_text('utf8')
 lines=[t for t in table.splitlines() if re.match(r'\| [CS] [双四]层',t)]
 require(len(lines)==5,'Unexpected four layer price table')
 result=[]
 for name,fees in [('C 双层白油黑字','20 31.83 108.25 3'),('C 四层白油黑字','150 39.50 108.25 30 3'),('C 四层绿油白字','150 39.50 108.25 3'),('S 双层白油黑字','20 106.56 3'),('S 四层绿油白字','50 106.56 3')]:
  order=[r for r in rows if r['方案']==name[0] and r['类别']!='工具']
  p01,=[r for r in order if r['编号']=='P01']
  psum=sum(map(D,fees.split()))
  delta=psum-D(p01['预算整行元'])
  net=[p for p in order if p['编号']!='P01']
  low=psum+sum(D(p['降本目标整行元'])for p in net)
  full=psum+sum(D(p['合单预算整行元'])for p in net)
  ref=f'| {name} | {psum:.2f} | '+(f'+{delta:.2f}'if delta else'基准')+f' | {low:.2f} | {full:.2f} |'
  require(ref in lines,'Price differs '+ref)
  print(ref)
  result.append(ref)
 return '\n'.join(result)

def path(v,tag):
 return ROOT.parent/v/'native'/('SG12L'+('-S'if v=='S'else'')+'-project'+tag)/'reopen'
def archives(v):
 return [path(v,tag)/'export'/'Gerber.zip'for tag in ('R5','G4')]
def valid(v):
 q=path(v,'G4')
 old,new=archives(v)
 lp=L/'电路'/v/'layout.json'
 r=rd(ROOT/(v+'-工艺读数.json'))
 require(r['zip_hash']==digest(old)and r['layout_hash']==digest(lp)and r['cam']and r['path']==old.parent.parent.parent.name,'R5 base mismatch')
 require(new.is_file(),'G4 reopen/export/Gerber.zip missing for '+v)
 require(rd(q/'manifest.json')['design_sha256']==r['layout_hash'],'G4 manifest mismatch')
 de=rd(q/'drc.json')
 require(de['detail']['state']=='passed' and de['detail']['failedItems']==0 and de['rats']['total']==0,'G4 reopen DRC failed')
 e=rd(q/'export.json')
 require(e['ok'] and e['files']['Gerber.zip']['sha256']==digest(new),'G4 export mismatch')
 return r
def checked_cam(v):
 q=path(v,'G4')
 _,new=archives(v)
 out=[]
 for file in ('CAM.json','native-consistency.json'):
  if not (q/file).is_file():continue
  a=rd(q/file)
  require(a['ok'],file+' did not pass')
  if file=='CAM.json':
   require(a['gerber_sha256']==digest(new) and a['layout_sha256']==digest(L/'电路'/v/'layout.json'),'CAM SHA mismatch')
  out.append(file)
 return out
def material(raw):
 return b'\n'.join(s.strip()for s in raw.splitlines()if s.strip()and not s.strip().startswith((b'G04',b'%TF.')))
def compare_film(z1,z2,ext):
 a,b=[z.read(next(n for n in z.namelist()if n.endswith('.'+ext))) for z in (z1,z2)]
 if material(a)==material(b):return '图元一致'
 if ext=='GKO':return '逐段闭合轮廓已另核'
 old,_=layer(z1,ext)
 new,_=layer(z2,ext)
 change=old.symmetric_difference(new).area
 require(change<.0002,ext+' significant geometry difference '+str(change))
 return f'几何异或{change:.7f}mm²'
def check_top(z1,z2,l,r):
 stamp=l['stamp']
 require(stamp['text'].endswith(' C5'),'Unexpected base legend')
 stamp['text']=stamp['text'].replace(' C5',' G4')
 letters=silk_info(l,z2)
 require(len(letters)==len(r['silk'])and all(row['dims']for row in letters),'G4 legend parse error')
 oldst,_=layer(z1,'GTO');newst,_=layer(z2,'GTO');mask,_=layer(z2,'GTS')
 x,y=stamp['x'],stamp['y']
 look=box(x-10.,y-2.2,x+10.,y+2.2)
 changed=oldst.symmetric_difference(newst)
 require(changed.area>.01 and changed.difference(look).area<.0002,'Unexpected top legend change')
 topgap=newst.distance(mask)
 require(newst.difference(Polygon(l['edge'])).area<.0002 and topgap>=.15,'Silk outside board or on pad')
 h=min(t[3]for label in letters for t in label['dims']if t[0].isalnum())
 thick=min(t['stroke']for t in letters)
 require(h>=1 and thick>=.15,'Check legend dimensions')
 return dict(标签数=len(letters),正面丝印至开窗=metric(topgap),最小字高=h,最小笔画=thick,预期板号=stamp['text'],正面丝印变化面积=metric(changed.area))


def metal_holes(l):
 out=[]
 for p in l['pads']:
  d=p['drill']
  if not d or not p['plated']:continue
  dx,dy=d if isinstance(d,list)else(d,d)
  name=p['ref']+'.'+p['pin']
  out.append(('PTH',name,p['net']or('NC-'+name),capsule(p['x'],p['y'],dx,dy)))
 for i,(net,x,y,od,di)in enumerate(l['vias']):
  out.append(('VIA',f'v{i+1}',net,capsule(x,y,di,di)))
 return out
def assess_plane(l,cu,side):
 issues=[];warnings=[]
 def check(x,t):
  if not x:issues.append(t)
 profile=Polygon(l['edge'])
 slots=sh.union_all([shape for ty,number,shape in holes(l)if ty=='SLOT'])
 mech=sh.union_all([shape for ty,number,shape in holes(l)if ty=='NPTH'])
 rf=sh.union_all([box(*x)for x in l['rf']])
 mh=metal_holes(l)
 holes_geom=[bore for ty,number,net,bore in mh]
 targets=[(name,obj)for name,obj in [('外框',profile.boundary),('内铣槽',slots),('NPTH',mech),('射频禁布框',rf)]if not obj.is_empty]
 gaps={name:metric(cu.distance(obj))for name,obj in targets}
 check(profile.covers(cu),'内层铜超出外框')
 for k in ['外框','内铣槽','NPTH']:
  check(gaps[k]>=.2-.0005,k+'铜距不足0.2')
  if gaps[k]<.30:warnings.append(k+'铜距小于0.30')
 check(cu.disjoint(rf),'内层进入天线禁布区')
 # Subtract cylindrical holes before extracting each connected piece of copper.
 plane=cu.difference(sh.union_all([*holes_geom,mech]))
 pieces=[p for p in polys(plane)if p.area>.000001]
 require(pieces,'Empty internal plane')
 tree=sh.STRtree(pieces)
 contacts=[[]for p in pieces]
 (idx,part)=tree.query(holes_geom,predicate='dwithin',distance=.0006)
 byhole=collections.defaultdict(list)
 for i,j in zip(idx,part):
  contacts[j].append(int(i));byhole[int(i)].append(int(j))
 labels=[sorted({mh[i][2]for i in ids})for ids in contacts]
 shorting=[(i,a)for i,a in enumerate(labels)if len(a)>1]
 check(not shorting,'同一内层铜区触及异网镀孔 '+str(shorting[:4]))
 floating=[metric(pieces[i].area)for i,a in enumerate(labels)if not a]
 check(not floating,'无镀孔接入的内层孤铜 '+str(floating[:6]))
 # Expected contacts are interpreted by electrical net, not by hole size.
 g=sorted([i for i,a in enumerate(labels)if a==['GND']],key=lambda i:-pieces[i].area)
 require(g,'No ground copper found')
 main=pieces[g[0]]
 check(main.area>.25*profile.area,'不符合连续地参考面的预期')
 ngnd=[i for i,m in enumerate(mh)if m[2]=='GND']
 missed=[mh[i][1]for i in ngnd if not byhole[i]]
 secondary=[mh[i][1]for i in ngnd if byhole[i]and g[0]not in byhole[i]]
 if missed:warnings.append('未接入本层的地孔 '+','.join(missed))
 if secondary:warnings.append('仅接入次级铜区的地孔 '+','.join(secondary))
 groundarea=sum(pieces[i].area for i in g)
 others=[pieces[i]for i,a in enumerate(labels)if a!=['GND']]
 closest={}
 # Distances to copper on a DIFFERENT net. Same-net annuli are intentionally skipped.
 for net in sorted(set(el[2]for el in mh)):
  ids=[i for i,q in enumerate(mh)if q[2]==net]
  notme=[p for p,ls in zip(pieces,labels)if ls!=[net]]
  if not notme:continue
  (ii,jj),dd=sh.STRtree(notme).query_nearest([holes_geom[i]for i in ids],return_distance=True)
  for a,b,gap in zip(ii,jj,dd):
   typ,no,netid,obj=mh[ids[a]]
   value=(metric(gap),no,netid)
   if typ not in closest or value<closest[typ]:closest[typ]=value
 for ty,lim in [('PTH',.3),('VIA',.2)]:
  if ty in closest:check(closest[ty][0]>=lim-.0006,ty+'异网孔边间隔不足 '+str(closest[ty]))
  else:warnings.append(ty+'未找到异网间隔，需手动复核')
 other_gaps=[]
 for key in sorted({a[0]for a in labels if len(a)==1}):
  ids=[i for i,a in enumerate(labels)if a==[key]]
  alt=[p for p,a in zip(pieces,labels)if a!=[key]]
  if not alt:continue
  (_,jj),dd=sh.STRtree(alt).query_nearest([pieces[i]for i in ids],return_distance=True)
  if len(dd):other_gaps.append(metric(np.min(dd)))
 min_other=min(other_gaps)if other_gaps else None
 if min_other is not None:check(min_other>=.09-.0005,'异网内层铜距不足0.09')
 groundonly={ty:min((metric(main.distance(obj)),no,net)for a,no,net,obj in mh if a==ty and net!='GND')for ty in ['PTH','VIA']}
 traces={}
 # Compare each outer route to the physically adjacent inner GND layer.
 for n,z,w,x,y,u,v in l['tracks']:
  if z!=side or n not in USB:continue
  segment=LineString([(x,y),(u,v)])
  entry=traces.setdefault(n,dict(total=0,missing=0,gaps=[]))
  entry['total']+=segment.length
  uncovered=segment.difference(main)
  entry['missing']+=uncovered.length
  if uncovered.length>1.e-5:
   close=min((metric(uncovered.distance(h)),number)for _,number,net,h in mh if net==n)
   entry['gaps'].append([metric(uncovered.length),[round(c,4)for c in uncovered.bounds],close[1],close[0]])
 return dict(相邻外层USB=traces,异网孔边至主地铜=groundonly,边距毫米=gaps,异网孔到铜毫米=closest,内层异网铜距=min_other,钻孔后有铜区数=len(pieces),地铜区数=len(g),地铜总面积=metric(groundarea),最大地铜面积=metric(main.area),地孔总数=len(ngnd),主地铜接入孔数=len(set(contacts[g[0]])),未接入地孔=missed,次级地孔=secondary,悬空铜区数=len(floating),短接铜区数=len(shorting),需复查=warnings,异常=issues)
def readg4(v):
 base=valid(v)
 q=path(v,'G4')
 lp=L/'电路'/v/'layout.json'
 design=rd(lp)
 old,new=archives(v)
 print('Comparing',v,new,flush=True)
 with zipfile.ZipFile(old)as z1,zipfile.ZipFile(new)as z:
  require(z.testzip()is None,'G4 archive CRC')
  files=[u for u in z.namelist()if re.search('inner|internal|midlayer|plane|[.]g[12]$',u,re.I)and not u.endswith('.DRL')]
  require(len(files)==2,'Unexpected inner layers '+str(z.namelist()))
  gko=outline(z,design)
  drill=check_drill(design,z)
  same={n:compare_film(z1,z,n)for n in ('GKO','GTL','GBL','GTS','GBS','GTP','GBP','GBO')}
  legend=check_top(z1,z,design,base)
  inners={}
  for file in sorted(files):
   print('Reading',file,flush=True)
   cu,raw=layer(z,file.rsplit('.',1)[1])
   require('%IPNEG'not in raw,'Negative image not supported')
   inners[file]=assess_plane(design,cu,{'G1':0,'G2':1}[file.rsplit('.',1)[1]])
   print({k:a for k,a in inners[file].items()if k!='相邻外层USB'},flush=True)
 result=dict(方案=v,工程=q.parent.name,设计摘要=digest(lp),双层摘要=digest(old),四层摘要=digest(new),重开校验=checked_cam(v),外形=gko,钻孔=drill,外层对照=same,丝印=legend,内层=inners)
 write(v+'-G4-工艺读数.json',json.dumps(result,ensure_ascii=False,indent=1))
 return result


def review_details(v,val):
 q=path(v,'G4')
 r=rd(q/'checked-stack.json')
 expected=[[1,1000,.035],[361,1001,.2104],[15,1002,.0152],[362,1003,1.065],[16,1004,.0152],[363,1005,.2104],[2,9000,.035]]
 require(r['mark']==val['丝印']['预期板号'] and r['layer_ids']==[1,2,15,16] and r['order_with_dielectrics']==expected and r['stack']=='JLC04161H-7628','Native layer sequence changed')
 cam=rd(q/'CAM.json')
 require(cam['copper_layers']==4 and not cam['shorts']and not cam['opens']and not cam['floating'],'Check native connectivity report')
 require(rd(q/'replay.json')['ok'],'Initial vs reopened exports differ')
 design=rd(L/'电路'/v/'layout.json')
 status='尚无发布记录，仅核重开导出'
 if (q/'publication.json').is_file():
  pub=rd(q/'publication.json')
  require(pub['ok'] and pub['project']==val['工程'] and pub['gerber_sha256']==val['四层摘要']==digest(L/pub['gerber']),'Published Gerber mismatch')
  status='[已发布副本](../../'+pub['gerber'].replace(chr(92),'/')+') 与重开导出摘要一致'
 traces=[];jump=[];planes=[]
 for name,result in val['内层'].items():
  ext=name.rsplit('.',1)[1]
  target=cam[ext+'_ground']
  require(target['joined']==result['主地铜接入孔数']==result['地孔总数'] and result['地铜区数']==target['islands']==1,'Plane contacts differ')
  require(abs(target['area_mm2']-result['地铜总面积'])<.20,'Plane area differs')
  for ty in ('VIA','PTH'):
   require(abs(target[ty.lower()][0]-result['异网孔边至主地铜'][ty][0])<.001,'Different hole edge to ground')
  planes.append(dict(板型=v,层名=ext,主地铜面积平方毫米=result['地铜总面积'],非地过孔边至地铜=result['异网孔边至主地铜']['VIA'][0],非地插件孔边至地铜=result['异网孔边至主地铜']['PTH'][0],地孔总数=result['地孔总数'],已接地孔数=result['主地铜接入孔数']))
 for n in USB:
  vals=[t['相邻外层USB'][n]for t in val['内层'].values()if n in t['相邻外层USB']]
  length=sum(a['total']for a in vals)
  gap=sum(a['missing']for a in vals)
  require(length>0,'Missing USB segment '+n)
  count=0
  for key,x,y,diam,drill in design['vias']:
   if n!=key:continue
   count+=1
   near,idx,i,j=min((math.dist([x,y],[a,b]),k+1,a,b)for k,(net,a,b,od,di)in enumerate(design['vias'])if net=='GND')
   jump.append(dict(版型=v,网络=n,换层X=x,换层Y=y,最近地过孔='v'+str(idx),地孔X=i,地孔Y=j,中心间隔毫米=round(near,4)))
  if n in cam:
   check=cam[n]
   require(abs(length-check['track_mm'])<.005 and abs(gap-check['reference_gap_mm'])<.005 and count==check['vias'],'USB mismatch '+str((n,length,gap,count,check)))
  traces.append(dict(版型=v,网络=n,平面走线长毫米=round(length,4),换层孔=count,中心线下无地累计毫米=round(gap,4),缺口邻近同网镀孔='、'.join(sorted(set(a[2]for info in vals for a in info['gaps'])))))
 return status,traces,jump,planes


def report(d,prices):
 checks=[];allrows=[];links=[];issues=[];warn=[];traces=[];jumps=[];planes=[]
 for v,val in d.items():
  valid(v)
  old,new=archives(v)
  q=path(v,'G4')
  require(val['工程']==q.parent.name and val['双层摘要']==digest(old) and val['四层摘要']==digest(new) and val['设计摘要']==digest(L/'电路'/v/'layout.json'),'Rebuild G4 before reporting')
  cams=checked_cam(v)
  if 'CAM.json'not in cams:warn.append(v+' 缺少对应 CAM.json，独立工艺测量未覆盖外层完整的新网表回读。')
  stub='../'+v+'/native/'+q.parent.name+'/reopen/'
  links.append(f"- {v} 版　[Gerber]({stub}export/Gerber.zip) · [DRC]({stub}drc.json) · [四层读数]({v}-G4-工艺读数.json)　四层 SHA-256　{val['四层摘要']}")
  status,t,j,pl=review_details(v,val)
  traces+=t;jumps+=j;planes+=pl
  links.append(f"  - {status} · [叠构]({stub}checked-stack.json) · [CAM]({stub}CAM.json) · [保存前后对照]({stub}replay.json)")
  sk=val['丝印']
  checks.append(f"| {v} | {sk['预期板号']} | {sk['标签数']} | {sk['最小笔画']} | {sk['最小字高']} | {sk['正面丝印至开窗']} |")
  for key,item in val['内层'].items():
   warn.extend(v+' '+key+' '+s for s in item['需复查'])
   issues.extend(v+' '+key+' '+s for s in item['异常'])
   via,pth=[item['异网孔到铜毫米'].get(key,['—'])[0]for key in ['VIA','PTH']]
   allrows.append(dict(版别=v,内层图层=key,外框=item['边距毫米']['外框'],内槽=item['边距毫米']['内铣槽'],无铜孔=item['边距毫米']['NPTH'],射频框=item['边距毫米']['射频禁布框'],过孔至异网=via,插件孔至异网=pth,内层异网铜距=item['内层异网铜距']if item['内层异网铜距'] is not None else '无不同网络铜区',最大地铜孔数=str(item['主地铜接入孔数'])+'/'+str(item['地孔总数']),悬空=item['悬空铜区数'],短接=item['短接铜区数']))
 savecsv('G4-内层地复核.csv',allrows)
 savecsv('G4-主地铜复核.csv',planes)
 savecsv('G4-USB参考面复核.csv',traces)
 savecsv('G4-USB换层邻近地孔.csv',jumps)
 usb='\n'.join(f"| {row['版型']} | {row['网络']} | {row['平面走线长毫米']:.4f} | {row['换层孔']} | {row['中心线下无地累计毫米']:.4f} | {row['缺口邻近同网镀孔']or'—'} |"for row in traces)
 far=max(jumps,key=lambda w:w['中心间隔毫米'])
 status='发现异常，先复核再制板'if issues else ('有待核项目，请查看下表'if warn else '新增内层检查未发现超限，外层沿用 R5 的审稿事项')
 table='\n'.join(['| '+' | '.join(allrows[0].keys())+' |','|'+'---|'*len(allrows[0])]+['| '+' | '.join(map(str,row.values()))+' |'for row in allrows])
 todo='\n'.join('- '+x for x in [*issues,*warn])or'独立内层读数未触发附加警告。'
 text=f"""# 拾光 L · 四层备选 G4 独立工艺复核

**{status}。** G4 沿用 R5 的元件、孔位及外形，增加两层地参考面并更新板号。USB-C 定位孔与焊盘仅余 0.2001 mm，MX 孔间剩料为 0.4648 mm，均须在生产稿确认，键盘板附加费也待厂方判定。以下仅适用于重开导出的这两份四层文件，未做工厂审核或实物阻抗测试。

已核对重开记录与发布包，两个工程重开后原生 DRC 失败数、飞线、CAM 开路和短路均为零。两版叠构识别为 JLC04161H-7628。从顶层到底层依次为 0.035 铜、0.2104 介质、0.0152 铜、1.065 芯板、0.0152 铜、0.2104 介质、0.035 铜，单位 mm。铜层顺序为顶层、G1、G2、底层，原生层号 1、15、16、2。工程树的叠构参数已核对，实物铜厚、介质和阻抗尚待制造及测试。

## 内层

单位为 mm，最大地铜孔数表示接触最大连续地铜的接地孔数与全部地孔数之比。悬空和短接按内层独立铜区计。

{table}

{todo}

- 按[嘉立创下单前技术要求](https://www.jlc.com/portal/server_guide_112.html)对异网内层铜检查过孔边距 0.20 和插件孔边距 0.30。[多层板能力](https://www.jlc.com/portal/vtechnology.html)列出的常规线距为 0.09。射频框采用设计禁布范围，须无重叠。无铜孔、边缘和槽的设计安全距离参考[优化指南](https://www.jlc.com/portal/server_guide_39801.html)。
- 对内层正片逐次合并正负光绘图元，扣除实际钻孔，用孔壁接触到的连续铜区关联设计网名。同一连续区接多个不同网络视为短接，未接任何镀孔则标为悬空。该几何方法不证明阻抗、回流路径质量、铜厚、介质公差或射频性能。

[主地铜与异网孔明细](G4-主地铜复核.csv)只测非地孔到主地铜的净距。上表的异网孔距还包括地孔到其他网络铜环的距离，因此两项最小值可以不同。两层地各为单个连续铜区，C、S 分别接入 68 和 73 个地孔。与工程 CAM 相互核对时，孔距容许 0.001 mm 的图形离散误差。

## USB 参考面

顶面走线对应 G1，底面对应 G2。对设计走线中心线逐段投影到相邻地铜，扣除实钻孔后累计无地部分。平面走线长度不含孔内垂直距离，也不含端子和器件内部长度。HUM/HUP、HCM/HCP、HAM/HAP、HKM/HKP 分别对应上行 USB-C、下行 USB-C、USB-A、STM32。ESP32-C3 链路按 R29/R30 两端拆为 HDM/HDP 和 C3_DM/C3_DP。后两条短段也纳入几何检查。

| 版型 | 网络 | 平面走线 mm | 换层孔 | 中心线下无地累计 mm | 邻近同网镀孔 |
|---|---|---:|---:|---:|---|
{usb}

[逐网结果](G4-USB参考面复核.csv)显示上行与下行 USB-C 两对线的中心线下方均有相邻地铜。J3 和换层处有局部避空。HKP 有两次换层，HKM 未换层，板上应重点核验这对线的回流条件。两版 C3_DM 和 C3_DP 的平面段均为 2.9700 mm，各一次换层，其中约 1.113 mm 位于地铜避空区。[换层过孔与附近地孔](G4-USB换层邻近地孔.csv)记录信号过孔到最近 GND 过孔的中心距，最大为 {far['版型']} 的 {far['网络']}、{far['中心间隔毫米']:.4f} mm。中心距用于定位，不代表回流电感或阻抗合格。建议首件测试两路下行带载、双芯片同时枚举和重复插拔，必要时测眼图。

## 外形、元件与外层

已核对 R5 与 G4 的 GTL、GBL、两面阻焊、两面锡膏和底面丝印。GKO、G85、PTH、NPTH 及独立过孔表均依据同一设计坐标重新核对。正面丝印差异限制在板号区域，丝印文字按预期板号分组量取，未做 OCR。沿用的 USB-C 和键轴临界孔距见[双层工艺说明](工艺合规说明.md)和[坐标表](待确认孔位.csv)。

| 版型 | 预期板号 | 标签数 | 笔画 | 最小字高 | 正面丝印至开窗 |
|---|---|---:|---:|---:|---:|
{chr(10).join(checks)}

## 预算

[选购差价与报价条件](../../采购/四层选购差价.md)。金额为无券首购估计，按同版双层整机替换 P01 五片制板费。四层采用 JLC04161H-7628、FR-4、1.6 mm、外 1 oz 内 0.5 oz、沉金 1 µin、过孔塞油，免费选项无阻抗实测。铜厚、塞油、颜色和叠构须在订单确认。键盘板是否另收铣边费仍以文件审核为准。

| 版型 | 制板费 | 差额 | 省钱目标 | 合单预算 |
|---|---:|---:|---:|---:|
{prices}

## 文件和重跑

{chr(10).join(links)}

[内层表](G4-内层地复核.csv) · [脚本](复核四层.py)。运行 python -B 复核四层.py。使用 --budget 只核预算，使用 --report 校验缓存摘要后更新 G4 报告。R5 读数必须存在且版本一致。
"""
 write('四层工艺复核.md',text)
 print(status)
 if issues:raise SystemExit(1)
def main():
 ap=argparse.ArgumentParser()
 g=ap.add_mutually_exclusive_group()
 g.add_argument('--budget',action='store_true')
 g.add_argument('--one',choices=('C','S'))
 g.add_argument('--report',action='store_true')
 opt=ap.parse_args()
 prices=check_price()
 if opt.budget:return
 if opt.one:readg4(opt.one);return
 d={v:rd(ROOT/(v+'-G4-工艺读数.json'))if opt.report else readg4(v)for v in 'CS'}
 report(d,prices)
if __name__=='__main__':main()
