"""Direct layer comparison for the two SG12B Rev B ZIP files in this project."""
import sys,math
from check_gerber import HERE,ROOT,EPS,SIDES,parts,unary_union,sha,run,LineString,Point,STRtree,Polygon

def outline(a):
    return unary_union([LineString([a.project(p.x1,p.y1),a.project(p.x2,p.y2)]) for p in a.prims['edge']])

def classify_mask(a,k):
    """Split off independent NPTH openings by hole centres. Check these separately."""
    pieces=list(parts(a.layer['mask'+str(k)]))
    tree=STRtree(pieces)
    which={int(i) for h in a.holes if not h.plated for i in tree.query(Point(h.center),predicate='intersects')}
    extra=unary_union([pieces[i] for i in sorted(which)])
    regular=unary_union([p for i,p in enumerate(pieces) if i not in which])
    return regular,extra,len(which)

def chamfer(mask):
    """Predict native octagonal mask apertures from rectangular backup flashes."""
    out=[]
    for p in parts(mask):
        if len(p.exterior.coords)!=5:
            out.append(p)
            continue
        a,b,c,d=p.bounds
        t=.0300
        out.append(Polygon([(a,b+t),(a+t,b),(c-t,b),(c,b+t),
                            (c,d-t),(c-t,d),(a+t,d),(a,d-t)]))
    return unary_union(out)

def compare(first,second):
    lines=['SG12B · 原生与独立光绘逐层比较','']
    errors=[]
    def require(ok,why):
        if not ok:errors.append(why)
    def row(title,g,h,scope=True):
        raw=g.symmetric_difference(h).area
        outside=g.difference(h.buffer(EPS)).area+h.difference(g.buffer(EPS)).area
        lines.append(f'{title}　{g.area:.6f}　{h.area:.6f}　{raw:.6f}　{outside:.6f}')
        if scope:require(outside<.0001,title+' 有超过比较带的差异')
        return outside
    a,b=run(first),run(second)
    for x,path in [(a,first),(b,second)]:
        lines.append(f'{x.origin()}　{path.name}')
        lines.append('SHA256 '+sha(path.read_bytes()))
        require(not x.issues and not x.alerts,path.name+' 回读提示或异常，见对应回读报告')
    if errors:return lines+errors,False
    edge_error=outline(a).hausdorff_distance(outline(b))
    lines+=['',f'按板框左上角平移至相同坐标后，板框中心线最大偏差 {edge_error:.6f} mm。']
    require(edge_error<EPS,'外框异常')
    pool=list(b.holes)
    delta=[]
    for h in a.holes:
        candidates=[q for q in pool if q.plated==h.plated]
        if not candidates:break
        q=min(candidates,key=lambda c:math.dist(h.center,c.center))
        pool.remove(q)
        delta.append((math.dist(h.center,q.center),abs(h.width-q.width),abs(h.length-q.length),h.geom.hausdorff_distance(q.geom)))
    require(len(delta)==len(a.holes)==len(b.holes) and not pool and max(max(d) for d in delta)<EPS,'孔槽数量、孔类或尺寸异常')
    d,w,l,p=map(max,zip(*delta))
    lines+=[f'实体钻点与槽按金属化类别逐孔配对 {len(delta)} 组。中心偏差最大 {d:.6f} mm，刀径差最大 {w:.6f} mm，总长差最大 {l:.6f} mm，轮廓偏差最大 {p:.6f} mm。',
            '原生包另列的嘉立创过孔子表已与金属孔表逐条核实，重复的钻点仅计一次。','',
            '下表单位均为 mm²。原始差集为两个方向的差面积之和，末列仅保留超出对方轮廓 ±0.005 mm 的部分。',
            '图层　原生面积　独立面积　原始差集　超带差集']
    detail=[];extra_area=0.
    for k,s in enumerate(SIDES):
        for typ,label in [('cu','原铜箔'),('silk','丝印'),('paste','锡膏'),('mask','全部开窗')]:
            row(s+label,a.layer[typ+str(k)],b.layer[typ+str(k)],typ!='mask')
        m,extra_a,na=classify_mask(a,k)
        n,extra_b,nb=classify_mask(b,k)
        row(s+'焊盘开窗',m,n,False)
        row(s+'扣孔铜箔',a.metal[k],b.metal[k])
        surface=a.metal[k].intersection(a.layer['mask'+str(k)])
        extra_area+=row(s+'扣孔露铜',surface,b.metal[k].intersection(b.layer['mask'+str(k)]),False)
        predicted=chamfer(n)
        row(s+'模拟切角开窗',m,predicted)
        row(s+'模拟切角露铜',surface,b.metal[k].intersection(predicted))
        require(na==0 and nb==66,s+' 非金属孔周围单独开窗数量变化')
        require(extra_b.intersection(b.layer['cu'+str(k)]).area<.0001,s+' 独立版非金属孔开窗触及铜箔')
        detail.append(f'{s}非金属孔单独开窗，原生 {na} 个（{extra_a.area:.6f} mm²），独立 {nb} 个（{extra_b.area:.6f} mm²）。焊盘开窗轮廓最大差 {m.boundary.hausdorff_distance(n.boundary):.6f} mm。')
    lines+=['','阻焊差异']+detail
    if errors:lines+=['','需要复核']+errors
    else:lines+=['','两份制板包在本次精度内的板框、孔槽、铜箔、丝印、锡膏相符。阻焊图及由此决定的铜箔外露范围存在以下差异。',
                 '独立版本给每个非金属孔周边留出 0.0508 mm 阻焊开窗，原生版本不单独开窗。这些孔旁没有铜箔进入独立版的附加开窗。',
                 f'原生矩形焊盘开窗带切角，独立版为直角。实际扣孔露铜超出比较带的差集共 {extra_area:.6f} mm²。两版均完整覆盖焊盘，所有过孔均未进入开窗。',
                 '为确认差异来源，另在内存中去除独立版非金属孔开窗，参照原生 GTS、GBS 开窗宏的八边形，将独立版矩形开窗四角各切去约 0.03 mm。表中“模拟切角”两项为这次单独试算。经试算焊盘开窗及露铜均在 ±0.005 mm 比较带内。两个原 ZIP 均未改动。',
                 '建议以原生 ZIP 为送厂核对对象，保留厂商原始文件。两包应分开使用。几何比较无法代替工厂 DFM、报价或实物验收。']
    return lines,not errors

if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    lines,ok=compare(ROOT/'SG12B-JLCEDA-Gerber.zip',HERE/'独立光绘'/'SG12B-independent-CAM.zip')
    report='\n'.join(lines)+'\n'
    (HERE/'两版光绘对比.txt').write_text(report,encoding='utf-8-sig')
    print(report)
    raise SystemExit(0 if ok else 1)
