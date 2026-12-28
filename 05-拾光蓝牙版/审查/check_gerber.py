"""Rev B: validate an EasyEDA Std manufacturing ZIP against the two design sources.
Read-only with respect to the archive and design. Python 3.11, gerbonara 1.5 and shapely 2.
Use: python -B check_gerber.py <exported.zip> [--out <report.txt>]
"""
from pathlib import Path
import argparse,collections as co,hashlib,io,itertools,json,math,re,sys,warnings,zipfile
from typing import NamedTuple
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
DEPS=HERE.parents[1]/'_work'/'deps'
if DEPS.is_dir():sys.path.insert(0,str(DEPS))
import shapely as sh
from shapely.geometry import Point,LineString,Polygon,box
from shapely.ops import unary_union,linemerge,polygonize,nearest_points
from shapely.strtree import STRtree
import gerbonara as gb
from gerbonara import graphic_primitives as gp

EPS=.005
Q=32
SIDES=('顶面','底面')
ROOT=HERE.parent/'电路'
sha=lambda b:hashlib.sha256(b).hexdigest()
def rounded(p):return tuple(round(v,4) for v in p)
def describe(g):
    if g.is_empty:return '无'
    p=g.representative_point()
    return f'({p.x:.3f}, {p.y:.3f})'
def disc(p,r):return Point(p).buffer(r,quad_segs=Q)
def pill(p,q,w):return LineString([p,q]).buffer(w/2,quad_segs=Q)
def parts(g):
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for e in g.geoms:yield from parts(e)
def edgekey(p,q):return tuple(sorted([rounded(p),rounded(q)]))
class Feature(NamedTuple):
    kind:str;name:str;net:str;geom:object
class Drill(NamedTuple):
    center:tuple;width:float;length:float;plated:bool;geom:object;name:str
class Audit:
    def __init__(self):
        self.notes=[];self.issues=[];self.alerts=[]
        self.copper=[[],[]];self.lines=[[],[]];self.expected_holes=[];self.holes=[];self.edge=[]
        self.filemap={};self.layer={};self.prims={};self.offset=(0,0)
    def say(self,s):self.notes.append(s)
    def check(self,cond,why):
        if not cond:self.issues.append(why)
    def expected(self,pcb,routing):
        data=pcb.read_bytes();raw=routing.read_bytes()
        j=json.loads(data.decode('utf-8-sig'));r=json.loads(raw.decode('utf-8-sig'))
        self.say(f'设计 {pcb.name}  SHA256 {sha(data)}')
        self.say(f'布线 {routing.name}  SHA256 {sha(raw)}')
        ox,oy=j['head']['x'],j['head']['y']
        mm=lambda v:round(.254*float(v),6)
        xy=lambda x,y:(round(.254*(float(x)-ox),5),round(.254*(float(y)-oy),5))
        def pairs(seq):
            a=seq.split();return [xy(x,y) for x,y in zip(a[::2],a[1::2])]
        pads=[];vias=[];traces=[];nc=0
        for i,whole in enumerate(j['shape']):
            w=[s.split('~') for s in whole.split('#@$')]
            ref=next((s[10] for s in w if s[0]=='TEXT' and s[1]=='P'),'PCB')
            for s in w:
                kind=s[0]
                if kind=='PAD':
                    p=xy(s[2],s[3]);x,y=p;W,H=mm(s[4]),mm(s[5]);net=s[7];name=ref+'.'+s[8]
                    if s[1]=='RECT':g=box(x-W/2,y-H/2,x+W/2,y+H/2)
                    elif s[1]=='ELLIPSE' and abs(W-H)<1e-5:g=disc(p,W/2)
                    else:raise ValueError('不支持的焊盘 '+name)
                    if not net:net='NC:'+name+str(p);nc+=1
                    for k in ([0,1] if s[6]=='11' else [int(s[6])-1]):
                        self.copper[k].append(Feature('pad',name,net,g))
                    pads.append((ref,s[8],s[7],rounded(p)))
                    if float(s[9])>0:
                        width=2*mm(s[9]);length=width;hole=disc(p,width/2)
                        if s[14]:
                            a,b=pairs(s[14]);length=math.dist(a,b)+width;hole=pill(a,b,width)
                        self.expected_holes.append(Drill(p,width,length,True,hole,name))
                elif kind=='VIA':
                    p=xy(s[1],s[2]);via=Feature('via',f'V{i}',s[4],disc(p,mm(s[3])/2))
                    for k in (0,1):self.copper[k].append(via)
                    vias.append((s[4],rounded(p)))
                    d=mm(s[5])*2;self.expected_holes.append(Drill(p,d,d,True,disc(p,d/2),via.name))
                elif kind=='HOLE':
                    p=xy(s[1],s[2]);d=2*mm(s[3])
                    self.expected_holes.append(Drill(p,d,d,False,disc(p,d/2),ref))
                elif kind=='TRACK':
                    path=pairs(s[4]);width=mm(s[1])
                    if s[2]=='10':self.edge.append(LineString(path))
                    if s[2] in ['1','2']:
                        k=int(s[2])-1
                        for a,b in itertools.pairwise(path):
                            self.copper[k].append(Feature('line',f'T{i}',s[3],pill(a,b,width)))
                            self.lines[k].append((a,b,width))
                            traces.append((s[3],k,edgekey(a,b)))
        self.check(sorted((a['ref'],a['id'],a['net'],rounded((a['x'],a['y']))) for a in r['pins'] if a['id'])==sorted(pads),'设计稿与布线数据焊盘网络或坐标不符')
        self.check(sorted((n,rounded(p)) for n,p in r['vias'])==sorted(vias),'设计稿与布线数据过孔网络或坐标不符')
        self.check(sorted((n,k,edgekey(a,b)) for n,k,a,b in r['traces'])==sorted(traces),'设计稿与布线数据线段或网络不符')
        schematic=pcb.parent/'SG12B-SCH-nets.csv'
        if schematic.is_file():
            import csv
            content=schematic.read_bytes()
            records=list(csv.DictReader(io.StringIO(content.decode('utf-8-sig'))))
            source=co.Counter((row['Ref'],row['Pin'],row['Net']) for row in records)
            match=source==co.Counter((ref,pin,net) for ref,pin,net,pos in pads)
            self.say(f'原理图独立提取表 {schematic.name}  SHA256 {sha(content)}')
            self.say(f'原理图交叉核对 {len(records)} 个引脚，按位号、引脚、网络及重复数对照。'+('吻合。' if match else '不符。'))
            self.check(match,'原理图提取表与 PCB 网络不符')
        self.refedge=unary_union(self.edge);x0,y0,x1,y1=self.refedge.bounds
        self.width=x1-x0;self.height=y1-y0
        self.say(f'源数据　焊盘 {len(pads)}（其中有网名 {len(pads)-nc}），走线 {len(traces)}，过孔 {len(vias)}，钻孔含槽 {len(self.expected_holes)}')
    def locate(self,archive):
        self.say(f'\n压缩包 {archive.name}  SHA256 {sha(archive.read_bytes())}')
        with zipfile.ZipFile(archive) as z:
            if z.testzip():raise ValueError('ZIP 的 CRC 校验失败')
            mapping={'gtl':'cu0','gbl':'cu1','gto':'silk0','gbo':'silk1','gts':'mask0','gbs':'mask1','gtp':'paste0','gbp':'paste1','gko':'edge','gm1':'edge'}
            other=[]
            for f in z.infolist():
                if f.is_dir():continue
                n=Path(f.filename).name;ext=n.rsplit('.',1)[-1].lower();key=mapping.get(ext)
                if ext in ('drl','xln','exc','ncd') or ext=='txt' and ('pth' in n.lower() or 'drill' in n.lower()):
                    key='drill_'+n
                if key:
                    if key in self.filemap:raise ValueError('重复层 '+key)
                    self.filemap[key]=(n,z.read(f).decode('utf-8-sig',errors='replace'))
                else:other.append(n)
            self.say('已识别　'+'、'.join(n for n,s in self.filemap.values()))
            if other:self.say('未作为生产层解析　'+'、'.join(other))
            for k in ('cu0','cu1','edge','mask0','mask1','silk0','silk1'):
                if k not in self.filemap:raise ValueError(f'缺少 {k} 层')
            if not any(k.startswith('drill') for k in self.filemap):raise ValueError('无可识别的钻孔文件')
    def project(self,x,y):return (x-self.offset[0],self.offset[1]-y)
    def origin(self):
        if any('G04 EasyEDA v6.5.51' in txt for n,txt in self.filemap.values()):return '嘉立创 EDA 标准版 6.5.51 原生光绘'
        return '独立光绘 · 非客户端原生导出' if any('SG12B independent CAM' in txt for n,txt in self.filemap.values()) else '外部制板包'
    def read_layers(self):
        for k,(n,txt) in self.filemap.items():
            if k.startswith('drill'):continue
            layer=gb.GerberFile.from_string(txt,filename=n)
            self.prims[k]=[p for obj in layer.objects for p in obj.to_primitives(unit=gb.MM)]
        edge=[]
        for p in self.prims['edge']:
            if not isinstance(p,gp.Line) or not p.polarity_dark:raise ValueError('板框含非直线段')
            edge.append(LineString([(p.x1,p.y1),(p.x2,p.y2)]))
        raw=unary_union(edge);x0,y0,x1,y1=raw.bounds;self.offset=(x0,y1)
        outline=unary_union([LineString([self.project(*pt) for pt in seg.coords]) for seg in edge])
        rings=list(polygonize(outline));err=self.refedge.hausdorff_distance(outline)
        self.say(f'\n一　板框与光绘层（mm）\n板框中心线 {x1-x0:.5f} × {y1-y0:.5f}，闭合区域 {len(rings)}，相对源文件轮廓偏差 {err:.6f}')
        self.say(f'光绘左上角 ({x0:.5f}, {y1:.5f})。下方坐标以主板左上角为原点，X 向右、Y 向下。')
        self.check(len(rings)==1 and err<EPS and abs(outline.length-self.refedge.length)<.03,'板框不符或未闭合')
        for k,ps in self.prims.items():
            if k=='edge':continue
            g=Polygon()
            for dark,group in itertools.groupby(ps,key=lambda p:p.polarity_dark):
                v=unary_union([self.geometry(p) for p in group])
                g=g.union(v) if dark else g.difference(v)
            self.layer[k]=g
        for k in (0,1):
            self.say(f'{SIDES[k]}　铜 {self.layer["cu"+str(k)].area:.3f} mm²，阻焊开窗 {self.layer["mask"+str(k)].area:.3f} mm²，丝印 {self.layer["silk"+str(k)].area:.3f} mm²')
    def geometry(self,p):
        def arc(a,b,c,clockwise):return list(gp.approximate_arc(*c,*a,*b,clockwise,max_error=.0004))
        if isinstance(p,gp.Circle):return disc(self.project(p.x,p.y),p.r)
        if isinstance(p,gp.Line):return pill(self.project(p.x1,p.y1),self.project(p.x2,p.y2),p.width)
        if isinstance(p,gp.Arc):
            path=arc((p.x1,p.y1),(p.x2,p.y2),(p.cx,p.cy),p.clockwise)
            return LineString([self.project(*pt) for pt in path]).buffer(p.width/2,quad_segs=Q)
        if isinstance(p,gp.Rectangle):
            rect=box(p.x-p.w/2,p.y-p.h/2,p.x+p.w/2,p.y+p.h/2)
            if p.rotation:rect=sh.affinity.rotate(rect,p.rotation,use_radians=True)
            return Polygon([self.project(*v) for v in rect.exterior.coords])
        if isinstance(p,gp.ArcPoly):
            points=[]
            for a,b,(cw,c) in p.segments:
                if cw is None:points.append(a)
                else:points.extend(arc(a,b,c,cw)[:-1])
            shape=Polygon([self.project(*v) for v in points])
            return shape if shape.is_valid else sh.make_valid(shape)
        raise TypeError('未支持 '+type(p).__name__)
    def drills(self):
        self.say('\n二　钻孔与槽（数量按实际钻点与开槽路径统计）')
        for k,(n,txt) in self.filemap.items():
            if not k.startswith('drill'):continue
            plated=False if 'npth' in n.lower() else (True if 'pth' in n.lower() else None)
            # Verify declarations independently. The library reparses EasyEDA
            # ;Holesize comments as extra tool definitions and then warns about
            # identical declarations. Remove ONLY matching comments in memory.
            holesizes={int(i):float(v) for i,v in re.findall(r'^;Holesize (\d+) = ([0-9.]+) mm',txt,re.M)}
            tools={int(i):float(v) for i,v in re.findall(r'^T(\d+)C([0-9.]+)',txt,re.M)}
            if holesizes:
                self.check(holesizes==tools,n+' 钻径注释与刀具表不一致')
                if holesizes==tools:txt=re.sub(r'^;Holesize \d+ = [0-9.]+ mm\s*$','',txt,flags=re.M)
            if 'G91' not in txt and '\n%\nG05\nG90\n' in txt:
                # Absolute mode precedes all coordinate records. Keep it in the header.
                txt=txt.replace('\n%\nG05\nG90\n','\nG90\n%\nG05\n')
                self.say(f'{n}　已核对 {len(tools)} 个刀径。按绝对坐标读取，解析时将首个坐标前的 G90 归入文件头。')
            # Gerbonara 1.5 lacks the Excellon canned slot command. Preserve the
            # active cutter and both absolute endpoints, using an equivalent
            # down-tool linear pass only during parsing. Never rewrite the ZIP.
            if 'G85' in txt:
                if 'G91' in txt or 'ICI,ON' in txt:raise ValueError('增量坐标下 G85 需人工核对')
                point=r'X[+-]?[.0-9]+Y[+-]?[.0-9]+'
                txt,norm=re.subn('^('+point+')G85('+point+r')\s*$',lambda a:'G00'+a[1]+'\nM15\nG01'+a[2]+'\nM16\nG05',txt,flags=re.M)
                if norm:self.say(f'{n}　读取时将 {norm} 条绝对坐标 G85 按同刀径、同起止点直线槽展开，未修改原件。')
            drill=gb.ExcellonFile.from_string(txt,filename=n,plated=plated)
            for o in drill.objects:
                for p in o.to_primitives(unit=gb.MM):
                    if isinstance(p,gp.Circle):center=self.project(p.x,p.y);width=length=2*p.r
                    elif isinstance(p,gp.Line):
                        a,b=self.project(p.x1,p.y1),self.project(p.x2,p.y2)
                        center=((a[0]+b[0])/2,(a[1]+b[1])/2)
                        width=p.width;length=width+math.dist(a,b)
                    else:raise ValueError('不支持该槽形 '+n)
                    self.holes.append(Drill(center,width,length,plated,self.geometry(p),n))
        # Standard 6.5.51 exports a JLC-specific subset of the through drill file.
        # Count it once only if ALL drill coordinates and tool sizes are identical.
        # https://docs.lceda.cn/cn/PCB/Gerber-Generate/
        via_file='Drill_PTH_Through_Via.DRL'
        main_file='Drill_PTH_Through.DRL'
        aux=[h for h in self.holes if h.name==via_file]
        if aux:
            def sig(h):return (*h.center,h.width,h.length,h.plated)
            mainset=co.Counter(sig(h) for h in self.holes if h.name==main_file and math.isclose(h.width,.300,abs_tol=.00001))
            viaset=co.Counter(sig(h) for h in aux)
            if mainset==viaset and all(n==1 for n in viaset.values()) and len(aux)==sum(v.kind=='via' for v in self.copper[0]):
                self.say(f'{via_file} 是嘉立创专用过孔子表。{len(aux)} 条坐标和刀径逐项与主 PTH 表 Ø0.3 组相同，按 {len(aux)} 个实际过孔统计，未改动 ZIP。')
                self.say('官方文件说明  https://docs.lceda.cn/cn/PCB/Gerber-Generate/')
                self.holes=[h for h in self.holes if h.name!=via_file]
            elif not (mainset.keys() & viaset.keys()):
                self.say('主 PTH 与 Via 表无重复坐标，按独立孔处理。')
            else:self.check(False,'过孔附表与主钻孔表部分重合，需人工核对')
        def summary(lst):
            c=co.Counter(('PTH' if d.plated else ('NPTH' if d.plated==False else '未知孔类'),round(d.width,3),round(d.length,3)) for d in lst)
            return '、'.join(f'{p} '+(f'Ø{a:g}' if a==b else f'{a:g}×{b:g} 槽')+f' × {q}' for (p,a,b),q in sorted(c.items()))
        self.say('源文件　'+summary(self.expected_holes))
        self.say('制板包　'+summary(self.holes))
        remaining=set(range(len(self.holes)));err=0.;matched=0
        for e in self.expected_holes:
            if not remaining:break
            idx=min(remaining,key=lambda j:math.dist(e.center,self.holes[j].center))
            d=self.holes[idx]
            if math.dist(d.center,e.center)>.03:continue
            remaining.remove(idx)
            delta=e.geom.hausdorff_distance(d.geom);err=max(delta,err)
            if delta<=EPS and d.plated==e.plated:matched+=1
            else:self.check(False,f'钻孔 {e.name} {rounded(e.center)} 几何偏差 {delta:.5f} 或孔类别不符')
        self.say(f'位置、尺寸、孔类与槽向均吻合 {matched}/{len(self.expected_holes)}；匹配项最大轮廓偏差 {err:.6f} mm。')
        self.check(not remaining and matched==len(self.expected_holes),f'钻表核对未通过，实际 {len(self.holes)} 项、额外 {len(remaining)} 项')
        self.hole_union=unary_union([h.geom for h in self.holes])
        gap=min(a.geom.distance(b.geom) for a,b in itertools.combinations(self.holes,2))
        self.say(f'相邻孔槽边缘最小间距 {gap:.4f} mm。')
        self.check(gap>=.249,'孔槽间距不足 0.249 mm')
    def copper_checks(self):
        self.say('\n三　铜箔、线端与实际导通')
        self.metal=[]
        for k in (0,1):
            layer=self.layer['cu'+str(k)]
            features=self.copper[k]
            model=unary_union([o.geom for o in features])
            # Compare copper with the drills removed. Some tools already clear drills on artwork.
            etched=layer.difference(self.hole_union)
            self.metal.append(etched)
            model=model.difference(self.hole_union)
            missing=model.difference(etched.buffer(EPS))
            extra=etched.difference(model.buffer(EPS))
            self.say(f'{SIDES[k]}　扣除钻孔后，超出 ±{EPS} mm 比较带的缺铜 {missing.area:.6f} mm²，多铜 {extra.area:.6f} mm²。')
            for g,n in [(missing,'缺铜'),(extra,'多铜')]:
                self.check(g.area<.0001,f'{SIDES[k]}{n} {g.area:.6f} mm²，示例 {describe(g)}')
            # Compare stroke endpoints and widths. Regions or merged traces can have
            # different records while still passing the actual geometric comparison.
            segments=[]
            for p in self.prims['cu'+str(k)]:
                if isinstance(p,gp.Line) and p.polarity_dark:segments.append((self.project(p.x1,p.y1),self.project(p.x2,p.y2),p.width))
            ends=STRtree([Point(v) for a,b,w in segments for v in (a,b)])
            remain=set(range(len(segments)));matched=0
            for a,b,w in self.lines[k]:
                for idx in ends.query(Point(a),predicate='dwithin',distance=EPS):
                    j=idx//2
                    if j not in remain:continue
                    if math.dist(b,segments[j][1-idx%2])<EPS and abs(w-segments[j][2])<EPS:
                        matched+=1;remain.remove(j);break
            self.say(f'{SIDES[k]}　线段两个端点及宽度逐条匹配 {matched}/{len(self.lines[k])}。')
            if matched<len(self.lines[k]):self.alerts.append(SIDES[k]+'存在线段表达差异，须结合整层铜箔差集和电气连接判断。')
            self.check(not etched.intersects(box(19,4.3,30.5,15.8)),SIDES[k]+'铜箔进入天线保留区')
            self.check(box(0,0,self.width,self.height).covers(etched),SIDES[k]+'铜箔超出板框')
        # Independent connected components after subtracting the actual holes.
        zones=[];trees=[];start=[]
        for metal in self.metal:
            pieces=[g for g in parts(metal) if g.area>1e-7]
            start.append(len(zones));zones.extend(pieces);trees.append(STRtree(pieces))
        parent=list(range(len(zones)))
        def find(i):
            while parent[i]!=i:
                parent[i]=parent[parent[i]];i=parent[i]
            return i
        def combine(ids):
            if ids:
                for i in ids[1:]:parent[find(i)]=find(ids[0])
        rings=[];bridged=0
        for h in self.holes:
            if h.plated:
                ids=[];seen=0
                for k in (0,1):
                    touch=[]
                    for j in trees[k].query(h.geom,predicate='dwithin',distance=.0001):
                        i=start[k]+j
                        if zones[i].intersection(h.geom.buffer(.00015)).area>1e-7:touch.append(i)
                    if touch:seen+=1
                    ids.extend(touch)
                    if len(touch)==1:
                        # Edges of all other contours, excluding the drilled contour itself.
                        g=zones[touch[0]].union(h.geom)
                        rings.append((g.boundary.distance(h.geom),h.center,k))
                combine(ids)
                if seen==2:bridged+=1
                else:self.check(False,f'金属化孔未在双面接铜 {rounded(h.center)}')
            if h.plated==False:
                for k in (0,1):
                    self.check(not self.layer['cu'+str(k)].intersects(h.geom.buffer(.001)),f'非金属孔与导体重叠 {rounded(h.center)}')
        refcount=sum(h.plated is True for h in self.expected_holes)
        self.say(f'按实钻位置连接双层铜箔的 PTH/槽/过孔 {bridged}/{refcount}。')
        if rings:
            r,p,k=min(rings)
            self.say(f'扣钻后最小环宽约 {r:.4f} mm，{SIDES[k]} {rounded(p)}。')
            self.check(r>=.149,'最小环宽低于 0.149 mm')
        owned=co.defaultdict(set);names=co.defaultdict(set);netlist=set()
        for k in (0,1):
            for f in self.copper[k]:
                if not f.net.startswith('NC:'):netlist.add(f.net)
                if f.kind=='line':continue
                ids=[]
                for j in trees[k].query(f.geom,predicate='intersects'):
                    i=start[k]+j
                    if zones[i].intersection(f.geom).area>.0001:ids.append(find(i))
                if not ids:self.check(False,f'制板包中缺少焊盘/过孔 {SIDES[k]} {f.name}')
                for id_ in ids:
                    owned[id_].add(f.net);names[f.net].add(id_)
        shorts=[sorted(v) for v in owned.values() if len(v)>1]
        opens=sorted(n for n in netlist if len(names[n])!=1)
        orphan=[i for i,g in enumerate(zones) if find(i) not in owned and g.area>.0001]
        self.check(not shorts,f'不同网络铜箔短接 {shorts[:8]}')
        self.check(not opens,f'网络有多个独立铜区或缺失 {opens[:15]}')
        self.check(not orphan,f'孤立铜区 {len(orphan)}，坐标 {[describe(zones[i]) for i in orphan[:5]]}')
        self.say(f'按光绘铜区构图，依焊盘/过孔坐标标注网络。联网 {len(netlist)} 个，开路 {len(opens)}，短路 {len(shorts)}，无所属焊盘/过孔的铜区 {len(orphan)}。')
        gaps=[]
        for k in (0,1):
            for i,g in enumerate(zones[start[k]:start[1] if k==0 else None]):
                for j in trees[k].query(g,predicate='dwithin',distance=.6):
                    if i>=j or find(start[k]+i)==find(start[k]+j):continue
                    a=zones[start[k]+j]
                    gaps.append((a.distance(g),k,i,j))
        if gaps:
            value,k,i,j=min(gaps)
            pt=nearest_points(zones[start[k]+i],zones[start[k]+j])[0]
            self.say(f'独立铜区最近距离 {value:.4f} mm，{SIDES[k]} {describe(pt)}。')
            self.check(value>=.169,'铜箔间距小于本设计复核门限 0.169 mm')
        clearance=min(g.distance(self.refedge) for g in self.metal)
        self.say(f'铜至板框最小余量 {clearance:.4f} mm。天线禁布区 X=19…30.5、Y=4.3…15.8 按两面铜箔检查。')
        self.check(clearance>=.299,'铜箔距板边小于 0.299 mm')
    def mask_checks(self):
        self.say('\n四　阻焊、丝印、钢网与外露铜面')
        exposed=0.;gross=0.
        for k in (0,1):
            mask=self.layer['mask'+str(k)];silk=self.layer['silk'+str(k)]
            paste=self.layer.get('paste'+str(k))
            pads=[f for f in self.copper[k] if f.kind=='pad']
            vias=[f for f in self.copper[k] if f.kind=='via']
            holes=[h.geom for h in self.holes if h.plated]
            expectedSMD=[f for f in pads if not any(f.geom.contains(g.centroid) for g in holes)]
            m=mask.buffer(EPS);sh.prepare(m)
            absent=[f.name for f in pads if not m.covers(f.geom)]
            openings=list(parts(mask));tree=STRtree(openings)
            webs=[g.distance(openings[j]) for i,g in enumerate(openings) for j in tree.query(g,predicate='dwithin',distance=1) if i<j]
            rib=f'{min(webs):.4f}' if webs else '未测得'
            margin=min(f.geom.distance(mask.boundary) for f in pads)
            npth=min((h.geom.distance(self.layer['cu'+str(k)]) for h in self.holes if h.plated==False),default=math.nan)
            wires=[p.width for p in self.prims['cu'+str(k)] if isinstance(p,gp.Line) and p.polarity_dark]
            lettering=[p.width for p in self.prims['silk'+str(k)] if isinstance(p,gp.Line) and p.polarity_dark]
            self.say(f'{SIDES[k]}　开窗连通区域 {len(openings)} 个，独立开窗间最小阻焊桥 {rib} mm，焊盘边至开窗边最小 {margin:.4f} mm。')
            self.say(f'{SIDES[k]}　非金属孔壁至铜最小 {npth:.4f} mm，最细直线铜笔画 {min(wires,default=math.nan):.4f} mm，最细直线丝印 {min(lettering,default=math.nan):.4f} mm。')
            self.check(not webs or min(webs)>=.099,SIDES[k]+'独立开窗间距低于本工具复核值 0.099 mm')
            self.check(not math.isfinite(npth) or npth>=.169,SIDES[k]+'非金属孔壁距铜低于本工具复核值 0.169 mm')
            vias_open=[f.name for f in vias if f.geom.intersection(mask).area>1e-5]
            self.say(f'{SIDES[k]}　完整覆盖焊盘的阻焊开窗 {len(pads)-len(absent)}/{len(pads)}，与开窗相交的过孔 {len(vias_open)}/{len(vias)}。')
            self.check(not absent,SIDES[k]+f'开窗未完全覆盖 {len(absent)} 个焊盘，示例 {absent[:15]}')
            if vias_open:self.alerts.append(SIDES[k]+f'有 {len(vias_open)} 个过孔与阻焊开窗相交，须核对实际盖油要求。')
            surface=self.metal[k].intersection(mask)
            exposed+=surface.area;gross+=self.layer['cu'+str(k)].intersection(mask).area
            blocked=silk.intersection(mask);pad_silk=blocked.intersection(surface)
            off=silk.difference(box(0,0,self.width,self.height))
            dist=silk.distance(mask)
            self.say(f'{SIDES[k]}　丝印压阻焊开窗 {blocked.area:.6f} mm²，压外露铜 {pad_silk.area:.6f} mm²，至开窗最近 {dist:.4f} mm，出板框 {off.area:.6f} mm²。')
            self.check(blocked.area<.0001,SIDES[k]+'丝印压开窗 '+describe(blocked))
            self.check(off.area<.0001,SIDES[k]+'丝印超出板框 '+describe(off))
            if paste is not None:
                p=paste.buffer(EPS);sh.prepare(p)
                absent=[f.name for f in expectedSMD if not p.covers(f.geom)]
                ideal=unary_union([f.geom for f in expectedSMD])
                excess=paste.difference(ideal.buffer(EPS))
                self.say(f'{SIDES[k]}　锡膏层完整对应 SMD {len(expectedSMD)-len(absent)}/{len(expectedSMD)}，超出预期图形 {excess.area:.6f} mm²。')
                if absent or excess.area>.0001:self.alerts.append(SIDES[k]+f'锡膏层与焊盘不完全相同，复核钢网。示例 {absent[:10]}')
            else:self.say(SIDES[k]+'　未包含锡膏层，本次不评价钢网。')
        area=2*self.width*self.height
        self.say(f'按铜与阻焊开窗交集，双面外露铜合计约 {exposed:.3f} mm²（扣孔）或 {gross:.3f} mm²（原图），占双面板框 {100*exposed/area:.3f}% 或 {100*gross/area:.3f}%。仅供估面积，孔壁、阻焊补偿及工厂计费口径未计。')
    def make_svg(self,dest):
        """Standalone artwork review. The bottom panel is mirrored as if the board were turned over."""
        from html import escape
        rows=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 219 139" width="1095" height="695" font-family="Microsoft YaHei UI, sans-serif">','<rect width="219" height="139" fill="#f8f6ed"/>']
        def text(x,y,s,size=2.5,color='#20493f',weight=500):
            rows.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(s)}</text>')
        def draw(g,color):
            for obj in parts(g.simplify(.006,preserve_topology=True)):
                path=[]
                for ring in [obj.exterior,*obj.interiors]:
                    path.append('M'+' '.join(f'{x:.3f},{y:.3f}' for x,y in ring.coords)+'Z')
                rows.append(f'<path d="{" ".join(path)}" fill="{color}" fill-rule="evenodd"/>')
        title='HOLD' if self.issues else ('REVIEW' if self.alerts else 'PASS')
        text(10,8,'拾光 Rev B    /    '+self.origin()+'',4.4,weight=700)
        text(149,8,'90 × 98 mm     /     双层     /     '+title,2.9,'#ad4431' if self.issues else '#225447')
        for k,left in enumerate([10,119]):
            text(left,15,('顶面    正视  ·  接口在左','底面    沿竖轴翻面  ·  接口在右')[k],3.15,weight=650)
            rows.append(f'<g transform="translate({left+90*k} 18) scale({1-2*k} 1)">')
            rows.append('<rect width="90" height="98" fill="#10382f"/>')
            ink=self.layer['silk'+str(k)]; openings=self.layer['mask'+str(k)];metal=self.metal[k]
            draw(metal,'#32775b');draw(metal.intersection(openings),'#edc16f')
            draw(ink,'#f8f9dd');draw(ink.intersection(openings),'#ff504d')
            draw(self.hole_union,'#f8f6ed')
            rows.append('</g>')
        for x,color,label in [(10,'#32775b','阻焊下的铜'),(49,'#edc16f','外露铜面'),(85,'#f8f9dd','丝印'),(113,'#ff504d','丝印与开窗重叠'),(165,'#f8f6ed','钻孔与槽')]:
            rows.append(f'<rect x="{x}" y="121" width="4" height="3" fill="{color}" stroke="#647965" stroke-width="0.15"/>');text(x+6,123.6,label)
        text(10,131,'图形仅显示光绘相对位置。颜色为示意，无法据此判断沉金工艺或阻焊颜色。准确尺寸和异常坐标见同名检查记录。',2.4,'#49695a')
        rows.append('</svg>')
        dest.write_text('\n'.join(rows),encoding='utf-8')
    def report(self):
        status='HOLD' if self.issues else ('REVIEW' if self.alerts else 'PASS')
        heading=[f'SG12B · {self.origin()} · ZIP 回读　{status}', '检查对象为实际 ZIP 中的 Gerber / Excellon，度量单位为 mm。','']
        ending=[f'\n必须复核 {len(self.issues)} 项，提示 {len(self.alerts)} 项。']+['• '+v for v in (self.issues+self.alerts)[:35]]
        scope=['','范围与限制','以板框左上角作统一平移并翻转 Y，按光绘极性合并实际铜箔。曲线多边形化、坐标舍入允许 ±0.005 mm。按同层实铜相连和 PTH 孔壁连接两面推算网络，依设计引脚与过孔位置标记，不凭 Gerber 文件名推断网络。','本工具针对 Rev B 的矩形双层板。独立几何检查不替代板厂 DFM、样板通断、叠层/基材/铜厚/表面处理确认、射频、阻抗、供电与机械试装。未提交生产或上传文件。']
        return '\n'.join(heading+self.notes+ending+scope)+'\n'
def run(archive,pcb=ROOT/'SG12B.json',routing=ROOT/'routing.json'):
    x=Audit()
    with warnings.catch_warnings(record=True) as messages:
        warnings.simplefilter('always')
        try:
            x.expected(pcb,routing)
            x.locate(archive)
            x.read_layers()
            x.drills()
            x.copper_checks()
            x.mask_checks()
        except Exception as e:
            x.issues.append('中止，未执行的项目未通过核验。'+type(e).__name__+': '+str(e))
            import traceback
            traceback.print_exc()
        distinct=sorted(set(str(v.message) for v in messages))
        if distinct:
            x.say('\n解析器提示（最多示出 5 类）')
            x.notes.extend(distinct[:5])
    return x
if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('--out',type=Path,default=HERE/'Gerber回读检查.txt')
    p.add_argument('--svg',action='store_true',help='export copper/mask/silk overlay next to report')
    cfg=p.parse_args()
    x=run(cfg.archive);msg=x.report()
    if cfg.out.suffix.lower()!='.txt':raise ValueError('输出文件扩展名应为 .txt')
    cfg.out.write_text(msg,encoding='utf-8-sig');print(msg)
    if cfg.svg and len(getattr(x,'metal',[]))==2:x.make_svg(cfg.out.with_suffix('.svg'))
    raise SystemExit(1 if x.issues else 0)







