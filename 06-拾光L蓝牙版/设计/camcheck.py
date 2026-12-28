"""Independent Pro CAM readback. All geometry uses front-view mm with +Y down.
No archive is extracted or modified. Run camcheck.py SG12L-project<TAG> for a specific validated revision.
"""
import csv,hashlib,sys,io,zipfile,collections,re,itertools
from footprints import *
from shapely.ops import polygonize
from shapely.geometry import GeometryCollection
import gerbonara as gb
from gerbonara import graphic_primitives as gp
from collections import Counter,defaultdict
import warnings
Q=24
TOL=.006
def digest(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def read(file):return json.loads(file.read_text(encoding='utf-8-sig'))
def point(x,y):return x,-y
def arc(a,b,c,cw):
    return list(gp.approximate_arc(*c,*a,*b,cw,max_error=.0004))
def ring(p):
    if isinstance(p,gp.Arc):pts=arc((p.x1,p.y1),(p.x2,p.y2),(p.cx,p.cy),p.clockwise)
    elif isinstance(p,gp.Line):pts=[(p.x1,p.y1),(p.x2,p.y2)]
    else:raise ValueError('Unrecognized edge')
    return LineString([point(*v)for v in pts])
def geometry(p):
    if isinstance(p,gp.Circle):return Point(p.x,-p.y).buffer(p.r,quad_segs=Q)
    if isinstance(p,(gp.Line,gp.Arc)):return ring(p).buffer(p.width/2,quad_segs=Q)
    if isinstance(p,gp.Rectangle):
        rect=box(p.x-p.w/2,p.y-p.h/2,p.x+p.w/2,p.y+p.h/2)
        if p.rotation:rect=sh.affinity.rotate(rect,p.rotation,use_radians=True)
        return Polygon([point(*v) for v in rect.exterior.coords])
    if isinstance(p,gp.ArcPoly):
        pts=[]
        for a,b,(cw,c)in p.segments:
            if cw is None:pts.append(a)
            else:pts.extend(arc(a,b,c,cw)[:-1])
        shape=Polygon([point(*v)for v in pts])
        return shape if shape.is_valid else sh.make_valid(shape)
    raise TypeError('Unsupported primitive '+type(p).__name__)
def pieces(g):
    if g.geom_type=='Polygon'and g.area>1e-8:yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from pieces(p)
def union(gs):
    gs=list(gs)
    return sh.union_all(gs) if gs else Polygon()
def desc(g):
    if g.is_empty:return ''
    pt=g.representative_point()
    return f'({pt.x:.3f}, {pt.y:.3f})'
def parse_drill(raw,plated):
    # Pro exports absolute decimal mm G85 drills. Unknown syntax shall block review.
    txt=raw.decode('utf-8-sig').replace('\r','')
    assert (';TYPE=PLATED'if plated else';TYPE=NON_PLATED') in txt and 'G90' in txt and 'METRIC' in txt
    tools={int(i):float(v)for i,v in re.findall(r'^T(\d+)C([0-9.]+)',txt,re.M)}
    comments={int(i):float(v)for i,v in re.findall(r'^;Hole size (\d+) = ([0-9.]+) METRIC',txt,re.M)}
    assert tools==comments and len(tools)>0
    drill=None
    pt=r'X([-+]?\d+\.\d+)Y([-+]?\d+\.\d+)'
    after=False
    for line in txt.splitlines():
        line=line.strip()
        if line=='%':after=True;continue
        if not after or not line or line.startswith(';') or line in ('G05','G90','M30'):continue
        if m:=re.fullmatch(r'T(\d+)',line):drill=tools[int(m[1])];continue
        m=re.fullmatch(pt+'(?:G85'+pt+')?',line)
        if not m or drill is None:raise ValueError('Unexpected Excellon line '+line[:72])
        x,y=point(float(m[1]),float(m[2]));u,v=point(float(m[3]),float(m[4]))if m[3]else(x,y)
        yield (int(plated),(x+u)/2,(y+v)/2,drill+abs(x-u),drill+abs(y-v))
def count_drills(d):return Counter(tuple(round(r,4)for r in x)for x in d)
def nearest(xs,ys,eps=TOL):
    # Treat copies of the same pad as separate physical instances.
    ys=defaultdict(list,{k:list(v)for k,v in ys.items()});missing=[];maxerr=0.
    for k,contacts in xs.items():
        for p in contacts:
            pool=ys[k]
            if not pool:missing.append([k,p]);continue
            best=min(pool,key=lambda t:math.dist(t,p));err=math.dist(best,p)
            if err>eps:missing.append([k,p]);continue
            pool.remove(best);maxerr=max(maxerr,err)
    return missing,[(k,l[0])for k,l in ys.items()if l],maxerr
class CAM:
    def __init__(self,revision,reopened=False):
        assert re.fullmatch(re.escape(NAME)+r'-(?:routed|project)[a-zA-Z0-9]{1,10}',revision)
        self.q=QA/'native'/revision
        if reopened:self.q=self.q/'reopen'
        manifest=read(self.q/'manifest.json')
        assert manifest['name']==revision and manifest['design_sha256']==digest(OUT/'layout.json')
        self.s=read(OUT/'layout.json')
        self.n_layers=manifest.get('copper_layers',2)
        self.inner=[]
        assert self.n_layers in (2,4)
        self.d=self.q/'export'
        a=read(self.q/'export.json')
        assert a['ok'] and all(digest(self.d/n)==f['sha256']for n,f in a['files'].items())
        self.logs=[];self.errors=[];self.notes=[]
        self.z=zipfile.ZipFile(self.d/'Gerber.zip')
        assert self.z.testzip()is None
        self.stats={'revision':revision,'gerber_sha256':digest(self.d/'Gerber.zip'),'layout_sha256':manifest['design_sha256']}
        self.prim={};self.layer={}
        self.log('项目 '+revision+'　嘉立创专业版原生光绘独立回读')
        self.log('Gerber SHA-256  '+self.stats['gerber_sha256'])
    def log(self,t):self.logs.append(t)
    def check(self,cond,s):
        if not cond:self.errors.append(s)
    def layers(self):
        suffixes='GKO GTL GBL GTS GBS GTP GBP GTO GBO'.split()
        additional=sorted(name for name in self.z.namelist()if 'inner' in name.lower() or re.search(r'[.]G(?:P|I|L)?[1-9][0-9]?$',name))
        self.inner=[k.rsplit('.',1)[1]for k in additional]
        assert len(self.inner)==self.n_layers-2 and len(set(self.inner))==len(self.inner),('Unexpected inner layers',additional)
        suffixes+=self.inner
        self.stats.update(copper_layers=self.n_layers,inner_files=additional)
        for suf in suffixes:
            names=[n for n in self.z.namelist()if n.endswith('.'+suf)]
            assert len(names)==1,suf
            data=self.z.read(names[0]).decode('utf-8-sig')
            assert 'G04 EasyEDA Pro' in data and 'G04 Dimensions in millimeters' in data
            layer=gb.GerberFile.from_string(data,filename=names[0])
            self.prim[suf]=ps=[p for ob in layer.objects for p in ob.to_primitives(unit=gb.MM)]
            if suf=='GKO':
                edges=[ring(p)for p in ps]
                outlines=union([sh.set_precision(e,.00001) for e in edges if e.length>.00001])
                areas=sorted(polygonize(outlines),key=lambda g:-g.area)
                self.board=areas[0];expected=profile()
                m=expected.boundary.hausdorff_distance(self.board.boundary)
                self.check(len(areas)==1+len(self.s['slots'])and m<TOL and abs(self.board.area-expected.area)<.09,'外轮廓或内槽不一致')
                a,b,c,d=self.board.bounds
                self.stats.update(outline_mm=[round(c-a,5),round(d-b,5)],area_mm2=round(self.board.area,3),outline_error_mm=round(m,6),slots=len(areas)-1)
                self.log(f'\n板框与钻孔\n外形 {c-a:g} × {d-b:g} mm，扣除 {len(areas)-1} 条内槽的面积 {self.board.area:.3f} mm²，轮廓最大偏差 {m:.5f} mm。')
            else:
                shape=Polygon()
                for dark,grp in itertools.groupby(ps,key=lambda p:p.polarity_dark):
                    batch=union(geometry(p)for p in grp)
                    shape=shape.union(batch) if dark else shape.difference(batch)
                self.layer[suf]=shape
        pth=list(parse_drill(self.z.read('Drill_PTH_Through.DRL'),True))
        via=list(parse_drill(self.z.read('Drill_PTH_Through_Via.DRL'),True))
        npth=list(parse_drill(self.z.read('Drill_NPTH_Through.DRL'),False))
        exp=[(1,x,y,h,h)for n,x,y,o,h in self.s['vias']]
        self.check(count_drills(exp)==count_drills(via)==count_drills(p for p in pth if p[3]==.3),'过孔子表与主钻表或设计不一致')
        for p in self.s['pads']:
            h=p['drill']
            if h:exp.append((int(p['plated']),p['x'],p['y'],*(h if isinstance(h,list)else(h,h))))
        a,b=count_drills(exp),count_drills(pth+npth)
        self.check(a==b,'孔或槽方向不符，缺 '+str((a-b).most_common(3))+' 多 '+str((b-a).most_common(3)))
        self.holes=pth+npth
        self.through=[stadium(x,y,w,h)for z,x,y,w,h in pth]
        self.npth=union(stadium(x,y,w,h)for z,x,y,w,h in npth)
        self.cut=union([*self.through,self.npth])
        self.shield=[box(*r) for r in self.s['rf']]
        for region in self.shield:
            self.check(not region.intersects(self.board),'实际铣边中有基材位于天线下')
            self.stats['antenna_edge_clearance_mm']=round(region.distance(self.board),4)
        self.stats.update(vias=len(via),plated_lands=len(pth)-len(via),non_plated=len(npth),metal_slots=sum(abs(i-j)>.001 for _,_,_,i,j in pth))
        self.log(f'电镀孔 {len(pth)}，含 {len(via)} 个过孔、{self.stats["metal_slots"]} 个电镀槽。非电镀孔 {len(npth)}。过孔附表与主表 Ø0.30 组逐一核对，仅计一次。')
    def sources(self):
        pads=[p for p in self.s['pads']if p['plated']]
        expected={(p['ref'],p['pin']):p['net'] for p in pads}
        net=read(self.d/'Netlist.net')['components']
        parsed={(e['props']['Designator'],k):p.get('net')or''for e in net.values()for k,p in e.get('pinInfoMap',{}).items()}
        self.check(parsed==expected,'PCB 网表差异 '+str(list(parsed.items()^expected.items())[:8]))
        lines=(self.d/'IPC-D-356A.ipc').read_text(encoding='utf-8-sig').splitlines()
        aliases=dict(re.findall(r'^C\s+(T\d+) replaces ([0-9A-Za-z]+)$','\n'.join(lines),re.M))
        ipc=defaultdict(list);target=defaultdict(list)
        for l in lines:
            if l[:3] not in ('327','317'):continue
            net=l[3:20].strip();r=l[20:26].strip();pin=l[27:31].strip()
            ipc[(r,aliases.get(pin,pin)if r in ('J1','J2') else pin,net)].append((int(l[42:49])/1000,-int(l[50:57])/1000))
        for p in pads:target[(p['ref'],p['pin'],p['net']or'N/C')].append((p['x'],p['y']))
        for n,x,y,o,d in self.s['vias']:target[('VIA','',n)].append((x,y))
        missing,extra,e=nearest(target,ipc)
        self.check(not missing and not extra,'IPC-D-356A 差异 '+str(missing[:3]+extra[:3]))
        self.stats['ipc_records']=sum(map(len,ipc.values()))
        f=json.loads(self.z.read('FlyingProbeTesting.json'))
        assert f['lengthUnit']=='mil'
        target=defaultdict(list);probe=defaultdict(list)
        for p in pads:target[(p['ref']+'_'+p['pin'],p['net'])].extend([(p['x'],p['y'])]*(2 if p['z']==2 else 1))
        for _,ref,x,y,z,t,n,*rest in f['pins']['rows']:
            probe[(ref,'' if re.fullmatch(r'NET_\d+',n)else n)].append((x*.0254,-y*.0254))
        missing,extra,e2=nearest(target,probe)
        self.check(not missing and not extra,'飞针表差异 '+str(missing[:3]+extra[:3]))
        self.stats.update(flying_probe_entries=len(f['pins']['rows']),pcb_pins=len(parsed),pads=len(pads))
        self.log(f'\n导出数据\n网表 {len(parsed)} 个逻辑引脚，{len(pads)} 个物理焊盘。IPC-D-356A {self.stats["ipc_records"]} 条，飞针文件 {self.stats["flying_probe_entries"]} 行。最大坐标偏差 {max(e,e2):.5f} mm。')
        pos=list(csv.DictReader(io.StringIO((self.d/'Placement.tsv').read_text(encoding='utf16')),delimiter='\t'))
        self.check(Counter(i['Designator']for i in pos)==Counter(self.s['parts'].keys()),'坐标表器件列表不符')
        for i in pos:
            t=self.s['parts'][i['Designator']]
            xy=(float(i['Ref X'].removesuffix('mm')),-float(i['Ref Y'].removesuffix('mm')))
            self.check(math.dist(xy,(t['x'],t['y']))<=TOL and i['Layer']=='TB'[t['side']] and abs(math.remainder(float(i['Rotation'])+t['rot']-180*t['side'],360))<.002,'坐标表姿态 '+t['ref'])
        self.log(f'贴装表 {len(pos)} 条，按封装原点、层和嘉立创角度约定核对。测试焊盘与安装孔不购料。')
    def connection(self):
        self.log('\n铜层与导通')
        stats=self.stats
        self.metal=[];self.zones=[];trees=[];starts=[];assignment=defaultdict(set)
        indexes=[('T','GTL'),('B','GBL')]+[(s,s) for s in self.inner]
        for side,suffix in indexes:
            copper=self.layer[suffix]
            metal=copper.difference(self.cut)
            self.metal.append(metal)
            self.check(self.board.contains(copper),side+' 铜箔越界')
            edge=copper.distance(self.board.boundary)
            stats[side+'_copper_to_edge_mm']=round(edge,5)
            self.check(edge>=.294,side+' 板边或槽距只有 '+str(round(edge,4)))
            for antenna in self.shield:
                self.check(not antenna.intersects(copper),side+' 天线禁布区内含铜')
                stats[side+'_rf_clearance_mm']=round(antenna.distance(copper),4)
            polys=list(pieces(metal));starts.append(len(self.zones));self.zones.extend(polys);trees.append(sh.STRtree(polys))
            self.log(f'{side} 面有铜 {metal.area:.2f} mm²，至板边或铣槽最小间距 {edge:.4f} mm。')
        parent=list(range(len(self.zones)))
        def root(j):
            while parent[j]!=j:parent[j]=parent[parent[j]];j=parent[j]
            return int(j)
        def join(a,b):parent[root(b)]=root(a)
        def lands(k,g):
            ans=[]
            for j in trees[k].query(g,predicate='intersects'):
                i=int(j)+starts[k]
                if self.zones[i].intersection(g).area>1e-5:ans.append(i)
            return ans
        minring=1.
        for h in self.through:
            ann=h.buffer(.10).difference(h)
            top,bot=[lands(k,ann) for k in (0,1)]
            self.check(len(top)==1 and len(bot)==1,'镀孔未接两面 '+desc(h))
            if top and bot:join(top[0],bot[0])
            for k,idx in enumerate(self.inner,2):
                via_hits=lands(k,h.buffer(.045).difference(h))
                self.check(len(via_hits)<=1,idx+' 孔环分裂 '+desc(h))
                if top and via_hits:
                    join(top[0],via_hits[0])
                    self.check(self.layer[idx].covers(ann),idx+' 孔环不足0.1 mm '+desc(h))
            for side in 'TB':
                cu=self.layer['G'+side+'L']
                self.check(cu.covers(ann),'孔环宽度不足0.10 mm '+side+desc(h))
        pin_sets=defaultdict(set);unpop=[];by_net=defaultdict(set)
        coverage=[]
        for k in [0,1]:
            side='TB'[k];copper=self.layer['G'+side+'L']
            sh.prepare(copper)
            features=[]
            for p in self.s['pads']:
                if not p['plated']or p['z']not in (k,2):continue
                nm=p['ref']+'.'+p['pin'];n=p['net']or('NC_'+nm)
                features.append((nm,n,padshape(p),True))
            for n,x,y,o,h in self.s['vias']:features.append((f'via_{x}_{y}',n,Point(x,y).buffer(o/2,quad_segs=Q),False))
            for i,(n,z,w,x,y,u,v)in enumerate(self.s['tracks']):
                if z==k:features.append((f'line_{i}',n,LineString([(x,y),(u,v)]).buffer(w/2,quad_segs=Q),False))
            matched=0;issues=[]
            for nm,n,g,is_pad in features:
                # Centreline widths and lands have to be present, except for 6um export/arc discretization tolerance.
                target=g.buffer(-TOL)
                if copper.covers(target):matched+=1
                else:issues.append(nm+' '+desc(target.difference(copper)))
                hits=set(root(i)for i in lands(k,g))
                if not hits and nm.startswith('line_')and self.cut.covers(g):
                    # A segment fully inside a plated drill is removed during drilling.
                    continue
                if len(hits)!=1:
                    unpop.append((nm,len(hits)))
                for j in hits:
                    assignment[j].add(n);by_net[n].add(j)
                    if is_pad:pin_sets[n].add(j)
            self.check(not issues,side+' 光绘缺铜 '+str(issues[:10]))
            self.log(f'{side} 面逐一复核焊盘、走线及过孔的实际铜覆盖 {matched}/{len(features)}，允许边缘取整误差 {TOL:g} mm。')
            coverage.append([matched,len(features)])
        bridged={k:sorted(v)for k,v in assignment.items()if len(v)>1}
        open_nets={n:len(v)for n,v in by_net.items()if len(v)>1}
        isolated=[(i,round(p.area,5),desc(p))for i,p in enumerate(self.zones)if root(i)not in assignment and p.area>.0001]
        self.check(not unpop,'未能一一映射物理铜面 '+str(unpop[:6]))
        self.check(not open_nets,'实际断线或孤线 '+str(open_nets)[:280])
        self.check(not bridged,'实际短路 '+str(bridged)[:280])
        if isolated:self.notes.append('独立浮铜共 '+str(len(isolated))+' 处，按面积降序 '+str(sorted(isolated,key=lambda x:-x[1])[:4]))
        real={k:v for k,v in by_net.items()if not k.startswith('NC_')}
        self.check(set(real)=={p['net']for p in self.s['pads']if p['net']},'网络覆盖不足')
        self.log(f'扣除孔后按连通面分区，逐孔建立各层连接。{len(real)} 个信号和电源网络，{len(by_net)-len(real)} 个独立空脚，断线 {len(open_nets)}，短路 {len(bridged)}，无法对应 {len(unpop)}，浮铜 {len(isolated)}。')
        stats.update(coverage=coverage,real_nets=len(real),nc=len(by_net)-len(real),opens=open_nets,shorts=bridged,floating=isolated)
        self.named=defaultdict(list)
        for idx,g in enumerate(self.zones):
            name=next(iter(assignment[root(idx)]),'?')
            self.named[(sum(idx>=a for a in starts[1:]),name)].append(g)
        self.reference={}
        if self.inner:
            # Distinguish unconnected signal annuli from ground after physical barrel assignment.
            drills=[]
            for p in self.s['pads']:
                hole=p['drill']
                if not(hole and p['plated']):continue
                w,h=hole if isinstance(hole,list)else(hole,hole)
                drills.append((p['ref']+'.'+p['pin'],p['net'],False,stadium(p['x'],p['y'],w,h)))
            for i,(n,x,y,o,h)in enumerate(self.s['vias']):
                drills.append(('v'+str(i+1),n,True,stadium(x,y,h,h)))
            for k,idx in enumerate(self.inner,2):
                gnd=union(self.named[k,'GND']);self.reference[k-2]=gnd
                self.check(not gnd.is_empty and gnd.area/self.board.area>.70,idx+' 内地面积过少')
                live=[p.area for p in pieces(gnd) if p.area>.01]
                self.check(len(live)==1,idx+' 内地平面分割 '+str(sorted(live,reverse=True)[:6]))
                mins={'via':(1000.,''),'pth':(1000.,'')}
                grounded=0
                loose=[]
                sh.prepare(gnd)
                for label,n,via,hole in drills:
                    if n=='GND':
                        if not gnd.covers(hole.buffer(.09).difference(hole.buffer(.006))):
                            loose.append(label)
                        else:grounded+=1
                    else:
                        key='via' if via else 'pth'
                        dist=hole.distance(gnd)
                        mins[key]=min(mins[key],(round(dist,5),label))
                        self.check(dist>=(.20 if via else .30)-.001,idx+' 孔至内层地间距不足 '+label+' '+str(round(dist,5)))
                self.check(not loose,idx+' 内地未接地孔 '+str(loose[:8]))
                np=self.npth.distance(gnd)
                self.check(np>=.299,idx+' 非镀孔至内地间距 '+str(np))
                stats[idx+'_ground']=dict(joined=grounded,area_mm2=round(gnd.area,3),islands=len(live),npth=round(np,5),loose=loose,**mins)
                self.log(f'{idx}　内地净面积 {gnd.area:.2f} mm²，接地孔 {grounded} 个。异网过孔、插件孔至地 {mins["via"][0]:g} / {mins["pth"][0]:g} mm，非镀孔至地 {np:.4f} mm。')
            self.log('USB 以各外层相邻的内地平面作投影参考。')
        else:
            self.reference={k:union(self.named[1-k,'GND']) for k in (0,1)}
        self.log('\n差分线对与参考面')
        for pre in ['HU','HC','HA','HD','HK']:
            rl=[]
            for pol in 'MP':
                n=pre+pol
                lines=[(z,LineString([(x,y),(u,v)]))for name,z,w,x,y,u,v in self.s['tracks']if name==n]
                ref=self.reference
                gap=[(k,l.difference(ref[k]))for k,l in lines]
                length=sum(l.length for _,l in lines)
                extra=sum(l.length for _,l in gap)
                vias=sum(v[0]==n for v in self.s['vias'])
                stats[n]=dict(track_mm=round(length,4),vias=vias,reference_gap_mm=round(extra,4),gaps=[(k,list(round(v,2)for v in q.bounds),round(q.length,3))for k,q in gap if q.length>.01])
                rl.append(length)
                self.log(f'{n}　线段中心总长 {length:.3f} mm，过孔 {vias}，参考层非地投影 {extra:.3f} mm。')
            self.log(f'{pre}　两网总长差 {abs(rl[0]-rl[1]):.3f} mm。')
        self.log('总长含 Type-C 交叉短接支路，不含换层垂直长度。投影仅作参考面筛查，不代表实测阻抗、等时或 USB 认证。')
    def solder(self):
        self.log('\n阻焊、锡膏、丝印与沉金面积')
        area=0.
        for k,side in enumerate('TB'):
            mask=self.layer['G'+side+'S'];paste=self.layer['G'+side+'P'];silk=self.layer['G'+side+'O']
            area+=mask.intersection(self.layer['G'+side+'L']).area
            pads=union(padshape(p)for p in self.s['pads']if p['plated'] and p['z']in (k,2))
            smd=union((padshape(p).buffer(-.12,join_style='mitre') if p['ref']=='U6'and p['pin']=='13'else padshape(p))for p in self.s['pads']if p['plated']and p['z']==k)
            small=pads.buffer(-TOL).difference(mask)
            self.check(small.area<.0001,side+' 面阻焊遮挡焊盘 '+desc(small))
            flash=mask.difference(pads.buffer(.105))
            self.check(flash.area<.0001,side+' 面焊盘以外开窗或过孔露铜 '+desc(flash))
            miss=smd.buffer(-TOL).difference(paste);extra=paste.difference(smd.buffer(TOL))
            self.check(miss.area+extra.area<.0001,side+' 面钢网与 SMD 不符 '+desc(union([miss,extra])))
            silkpads=mask.intersection(silk);silkout=silk.difference(self.board.difference(self.npth))
            self.check(silkpads.area<.0001,side+' 面丝印压开窗 '+desc(silkpads))
            self.check(silkout.area<.0001,side+' 面丝印出界或压孔 '+desc(silkout))
            # A rounded-rectangle aperture is a single flash composed of up to nine primitives.
            gaps=list(pieces(mask))
            self.check(len(gaps)==sum(p['plated'] and p['z']in (k,2) for p in self.s['pads']),side+' 阻焊窗合并或遗漏')
            tree=sh.STRtree(gaps)
            aaa=[(g.distance(gaps[j]),i,j)for i,g in enumerate(gaps)for j in tree.query(g,predicate='dwithin',distance=.6)if j>i]
            rim=min(aaa,default=(1.,-1,-1))
            self.check(rim[0]>=.10-1e-5,side+' 面细阻焊桥 '+str(round(rim[0],4))+' '+desc(gaps[rim[1]]))
            vv=union(Point(x,y).buffer(h/2,quad_segs=Q)for _,x,y,_,h in self.s['vias'])
            self.check(not mask.intersects(vv),side+' 面过孔孔口开窗')
            self.stats[side+'_mask']=dict(area_mm2=round(mask.area,4),min_web_mm=round(rim[0],5),silk_mask_distance_mm=round(mask.distance(silk),5),silk_overlap_mm2=round(silkpads.area,6),silk_out_mm2=round(silkout.area,6),via_to_aperture_mm=round(vv.distance(mask),4))
            self.log(f'{side} 面阻焊开窗 {mask.area:.2f} mm²，阻焊桥最窄 {rim[0]:.4f} mm，丝印至开窗 {mask.distance(silk):.4f} mm，过孔孔口至开窗 {vv.distance(mask):.4f} mm。')
        ratio=area/(2*self.board.area)*100
        # An intentionally conservative second screen adds the full perimeter of each plated hole.
        wall=sum(g.length for g in self.through)*1.6
        upper=100*(area+wall)/(2*(self.board.area-self.cut.area))
        self.stats.update(copper_open_mm2=round(area,4),coverage_pct=round(ratio,4),incl_full_hole_walls_pct=round(upper,4))
        self.log(f'双面开窗与铜交集面积 {area:.2f} mm²，按双面面积估算 {ratio:.2f}%。额外保守计入全部镀孔孔壁并从底面积扣除孔洞后为 {upper:.2f}%。实际计价、活动资格均以平台文件审核为准。')
    def run(self):
        self.layers();self.sources();self.connection();self.solder()
        self.stats.update(ok=not self.errors,errors=self.errors,notes=self.notes)
        self.log('\n'+('本次独立回读通过' if not self.errors else '本次独立回读未通过'))
        for issue in self.errors:self.log('问题　'+issue)
        for note in self.notes:self.log('提示　'+note)
        self.log('本报告未运行工厂工程审核，不代表已经制板、上电、通过 EMC 或完成实物装配。')
        (self.q/'CAM回读.txt').write_text('\n'.join(self.logs)+'\n',encoding='utf-8-sig')
        (self.q/'CAM.json').write_text(json.dumps(self.stats,ensure_ascii=False,indent=2),encoding='utf-8')
        print(self.stats['revision'],self.stats['ok'],self.stats['coverage_pct'],self.stats['incl_full_hole_walls_pct'])
        for i in self.errors[:16]+self.notes[:5]:print(i)
        return not self.errors
if __name__=='__main__':raise SystemExit(int(not CAM(sys.argv[1],'--reopened'in sys.argv).run()))


