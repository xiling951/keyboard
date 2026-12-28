#!/usr/bin/env python3
"""Create/verify only the C5 optional hand-assembly stencils. Defaults to read-only verification.
Run next to README.md with the original C5 reopen archives and layout.json in their project locations.
Python 3.11, gerbonara 1.5.0, shapely 2.1.2. This script never extracts or edits a PCB archive.
"""
import argparse, collections, csv, hashlib, importlib.metadata, io, json, math, re, sys, zipfile
from pathlib import Path
import gerbonara as gb
from gerbonara import graphic_primitives as gp
import shapely as sh

OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
THICK=.125
LAYERS={"GTP":"Gerber_TopPasteMaskLayer.GTP","GBP":"Gerber_BottomPasteMaskLayer.GBP",
        "GKO":"Gerber_BoardOutlineLayer.GKO"}
FOOTPRINT=(119.45,-29.08)
SCALE=100000
if not __debug__:raise SystemExit("Run without -O")

def sha(blob):return hashlib.sha256(blob).hexdigest()
def parse(blob):
    return gb.rs274x.GerberFile.from_string(blob.decode("ascii")).objects
def tuple4(p):
    if isinstance(p,gp.Circle):return (p.x,p.y,p.r*2,p.r*2)
    return (p.x,p.y,p.w,p.h)
def rects(obj):
    objects=list(obj.to_primitives(gb.utils.MM))
    assert len(objects)==1 and objects[0].polarity_dark
    p=objects[0]
    assert isinstance(p,gp.Circle) or (isinstance(p,gp.Rectangle) and p.rotation==0)
    return p
def block(p):
    if isinstance(p,gp.Circle):return sh.Point(p.x,p.y).buffer(p.r,quad_segs=64)
    return sh.box(p.x-p.w/2,p.y-p.h/2,p.x+p.w/2,p.y+p.h/2)
def approx(a,b,c,cw):
    return list(gp.approximate_arc(*c,*a,*b,cw,max_error=.00001))
def region_poly(prim):
    out=[]
    for a,b,(cw,c) in prim.segments:
        if cw is None:out.append(a)
        else:out.extend(approx(a,b,c,cw)[:-1])
    ans=sh.Polygon(out)
    assert ans.is_valid
    return ans
def outline(objects):
    seg=[]
    for obj in objects:
        for p in obj.to_primitives(gb.utils.MM):
            assert isinstance(p,(gp.Line,gp.Arc)) and p.polarity_dark
            a,b=(p.x1,p.y1),(p.x2,p.y2)
            xy=approx(a,b,(p.cx,p.cy),p.clockwise) if isinstance(p,gp.Arc) else [a,b]
            seg.append(sh.LineString(xy).buffer(p.width/2,quad_segs=32))
    return sh.union_all(seg)

def window(x,y):
    # CCW G03 true quarter arcs, not a polygonal approximation. Coordinates in 10 nm units.
    x=round(x*SCALE);y=round(y*SCALE)
    l=x-47500;r=x+47500;b=y-58500;t=y+58500;d=5000
    return [
        "G36*",
        f"G01X{l+d}Y{b}D02*",
        f"G01X{r-d}Y{b}D01*",
        f"G03X{r}Y{b+d}I0J{d}D01*",
        f"G01X{r}Y{t-d}D01*",
        f"G03X{r-d}Y{t}I-{d}J0D01*",
        f"G01X{l+d}Y{t}D01*",
        f"G03X{l}Y{t-d}I0J-{d}D01*",
        f"G01X{l}Y{b+d}D01*",
        f"G03X{l+d}Y{b}I{d}J0D01*",
        "G37*","G01*"]

def byref(layout,layer,x,y):
    # Board coordinates are top view, +Y downward. Gerber coordinates have +Y upward.
    matches=[p for p in layout["pads"] if p["z"]==layer and math.hypot(p["x"]-x,p["y"]+y)<.006]
    assert len(matches)==1,(layer,x,y,matches)
    p=matches[0]
    assert not p["drill"] and not layout["parts"][p["ref"]]["dnp"]
    return p["ref"],p["pin"]

def reason(ref,pin):
    if ref=="U6" and pin=="13":return "分为两窗"
    if ref in {"J4","J5","J6"}:return "手焊引线"
    if ref.startswith("TP"):return "测试与烧录"
    if re.fullmatch(r"K\d+",ref):return "手焊热插拔座"
    return "保留"

def original(layout,ext,src):
    expected=[]
    for obj in parse(src):
        p=rects(obj)
        ref,pin=byref(layout,int(ext=="GBP"),p.x,p.y)
        why=reason(ref,pin)
        expected.append((p,ref,pin,why))
    return expected

def change(src,expected):
    lines=src.decode("ascii").splitlines()
    assert "%FSLAX45Y45*%" in lines and "%MOMM*%" in lines and "G75*" in lines
    out=[];n=0
    for line in lines:
        cmd=re.fullmatch(r"G01X(-?\d+)Y(-?\d+)D03\*",line)
        if not cmd:
            assert 'D03' not in line
            out.append(line)
            if line.startswith("G04 Layer:"):
                out.append("G04 SG12L C5 OPTIONAL STENCIL ONLY 0.125 mm - hand assembly*")
            continue
        x,y=int(cmd[1])/SCALE,int(cmd[2])/SCALE
        p,r,pin,why=expected[n];n+=1
        assert math.dist((x,y),(p.x,p.y))<1e-8
        if why=="保留":out.append(line)
        elif why=="分为两窗":
            assert (x,y)==FOOTPRINT and (p.w,p.h)==(.76,2.41)
            out.append("G04 U6 exposed pad, two 0.95 x 1.17 R0.05 windows, gap 0.20*")
            for dy in (-.685,.685):out.extend(window(x,y+dy))
    assert n==len(expected)
    # Remove redundant aperture selections after excluding hand-soldered items.
    used=set();end=[];next_is_flash=False
    for line in reversed(out):
        m=re.fullmatch(r"G54D(\d+)\*",line)
        if m:
            if next_is_flash:used.add(m[1]);end.append(line)
            next_is_flash=False
        else:
            if line.endswith("D03*") or line=="G36*":next_is_flash=True
            end.append(line)
    keep=[line for line in reversed(end)
          if not (d:=re.match(r"%ADD(\d+)",line)) or d[1] in used]
    return ("\n".join(keep)+"\n").encode("ascii")

def validate_window(prim):
    assert isinstance(prim,gp.ArcPoly) and prim.polarity_dark
    poly=region_poly(prim)
    x=poly.centroid.x;y=poly.centroid.y
    assert math.isclose(x,119.45,abs_tol=1e-7)
    assert min(abs(y+29.765),abs(y+28.395))<1e-7
    cx,cy=119.45,round(y,3)
    # Independent nominal construction. Check exact line extents, radii and quadrant centres.
    arcs=[(a,b,cw,c) for a,b,(cw,c) in prim.segments if cw is not None]
    assert len(arcs)==4
    targets={(sx,sy) for sx in (-.425,.425) for sy in (-.535,.535)}
    for a,b,cw,c in arcs:
        assert cw==False
        assert abs(math.dist(a,c)-.05)<1e-8 and abs(math.dist(b,c)-.05)<1e-8
        assert abs(math.dist(a,b)-.05*math.sqrt(2))<1e-8
        targets.remove((round(c[0]-cx,5),round(c[1]-cy,5)))
    assert not targets
    for actual,want in zip(poly.bounds,(cx-.475,cy-.585,cx+.475,cy+.585)):
        assert abs(actual-want)<1e-8
    nominal=sh.box(cx-.425,cy-.535,cx+.425,cy+.535).buffer(.05,quad_segs=128)
    assert poly.hausdorff_distance(nominal)<.000012
    assert abs(poly.area-(.95*1.17-(4-math.pi)*.05**2))<.000004
    return poly

def check_layer(ext,expected,raw,v,log):
    keep=[(p,r,k) for p,r,k,a in expected if a=="保留"]
    drops=collections.Counter(r for p,r,k,a in expected if a!="保留")
    excluded=[block(p) for p,r,k,a in expected if a not in {"保留","分为两窗"}]
    expected_drop=collections.Counter(J4=3,U6=1) if ext=="GTP" else collections.Counter(TP1=5,TP2=2,TP4=6,TP5=1)
    if ext=="GBP":
        expected_drop.update({"K"+str(i):2 for i in range(1,13) if v=="C" or i not in (1,5,9)})
        if v=="S":expected_drop.update(J5=4,J6=4)
        assert len([1 for p,r,k in keep if r=="U3" and k=="19"])==9
        assert len([1 for p,r,k in keep if r in ("J1","J2")])==24
    assert drops==expected_drop,(drops,expected_drop)
    objects=parse(raw)
    normal=[];regions=[]
    for obj in objects:
        ps=list(obj.to_primitives(gb.utils.MM));assert len(ps)==1
        if isinstance(ps[0],gp.ArcPoly):regions.append(validate_window(ps[0]))
        else:normal.append(rects(obj))
    assert len(regions)==(2 if ext=="GTP" else 0)
    assert [tuple4(p) for p in normal]==[tuple4(p) for p,r,k in keep]
    a=sh.union_all([block(p) for p,r,k in keep]);b=sh.union_all([block(p) for p in normal])
    diff=a.symmetric_difference(b)
    assert diff.is_empty and diff.area==0.0
    if regions:
        gap=regions[0].distance(regions[1])
        assert abs(gap-.20)<1e-8
        assert sh.union_all(regions).within(sh.box(118.95,-30.405,119.95,-27.755))
    shapes=[block(p) for p in normal]+regions
    combined=sh.union_all(shapes)
    assert combined.disjoint(sh.union_all(excluded))
    assert len(combined.geoms)==len(shapes)
    assert len(objects)=={"C":{"GTP":153,"GBP":313},"S":{"GTP":141,"GBP":313}}[v][ext]
    mindist=min(g.distance(h) for i,g in enumerate(shapes) for h in shapes[:i])
    minimum=min((g.area/(g.length*THICK),name) for g,name in
                zip(shapes,[r+"."+k for p,r,k in keep]+["U6.13"]*len(regions)))
    log.append(f"{ext} 源 {len(expected)} 个开口，完全保留 {len(keep)}，去除 {len(excluded)}，替换 {int(bool(regions))} → {len(regions)}。回读 {len(objects)}，原样保留区域对称差 {diff.area:.12f} mm²。")
    log.append(f"{ext} 回读最小净距 {mindist:.4f} mm，按 0.125 mm 厚度估算最低面积比 {minimum[0]:.4f}（{minimum[1]}）。剔除区无开口重叠。")
    if regions:
        area=2*(.95*1.17-(4-math.pi)*.05**2)
        log.append(f"U6.13 双窗 0.950 × 1.170 mm，间隙 {gap:.3f} mm，8 个真圆弧均 R0.050 mm，理论开口总面积 {area:.6f} mm²，覆盖率 {area/2.65:.2%}。")
    return (expected,regions)

def preview(v,slug,check,refs):
    """Generate a reference-only vector drawing from the actual checked ZIP in board top view."""
    beige="#f4f3ed";ink="#113f39";jade="#087863";amber="#c44d20";blue="#2e5bb6"
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1240" viewBox="0 0 1600 1240">',
         '<style>text{font-family:"Microsoft YaHei",sans-serif}</style>']
    def label(x,y,s,size=23,fill=ink,weight=400):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}">{s}</text>')
    def rect(x,y,w,h,c,r=0):
        out.append(f'<rect x="{x:.4f}" y="{y:.4f}" width="{w:.4f}" height="{h:.4f}" fill="{c}" rx="{r}"/>')
    def draw(p,c):
        if isinstance(p,gp.Rectangle):rect(p.x-p.w/2,-p.y-p.h/2,p.w,p.h,c)
        elif isinstance(p,gp.Circle):out.append(f'<circle cx="{p.x}" cy="{-p.y}" r="{p.r}" fill="{c}"/>')
        elif isinstance(p,gp.ArcPoly):
            poly=region_poly(p)
            points=' '.join(f"{x:.5f},{-y:.5f}" for x,y in poly.exterior.coords)
            out.append(f'<polygon points="{points}" fill="{c}"/>')
        else:raise TypeError(type(p))
    def edges():
        for obj in parse(check["GKO"]):
            for p in obj.to_primitives(gb.utils.MM):
                a,b=(p.x1,p.y1),(p.x2,p.y2)
                xy=approx(a,b,(p.cx,p.cy),p.clockwise) if isinstance(p,gp.Arc) else [a,b]
                points=' '.join(f"{x:.5f},{-y:.5f}" for x,y in xy)
                out.append(f'<polyline fill="none" stroke="#6c827f" stroke-width=".27" points="{points}"/>')
    rect(0,0,1600,1240,beige)
    rect(0,0,1600,124,ink)
    label(50,58,f"{slug}   /   C5   可选手焊钢网",37,"#ffffff",700)
    label(50,98,"两面均按 PCB 顶视坐标显示。此图仅供核对，开窗以三层 ZIP 为准。",22,"#d1ebe0")
    for j,(c,name) in enumerate([(jade,"保留开口"),(blue,"新增双窗"),(amber,"已去除，实物不应开孔")]):
        x=905+j*190
        rect(x,55,22,22,c,3)
        label(x+33,74,name,20,"#ffffff")
    top_items=[]
    for i,ext in enumerate(["GTP","GBP"]):
        x=i*774+38
        rect(x,148,750,644,"#ffffff",20)
        prims=[p for obj in parse(check[ext]) for p in obj.to_primitives(gb.utils.MM)]
        label(x+29,197,ext+("  元件正面" if not i else "  元件背面"),27,ink,700)
        label(x+553,197,f"{len(prims)} 个开口",24,jade,700)
        out.append(f'<g transform="translate({x+(42 if v=="C" else -6)},228) scale(5.23)">')
        edges()
        for p in prims:
            draw(p,blue if isinstance(p,gp.ArcPoly) else jade)
            if not i and (isinstance(p,gp.ArcPoly) or abs(p.x-119.45)<1.1 and abs(p.y+29.08)<1.37):top_items.append(p)
        for p,r,k,why in refs[ext]:
            if why not in ("保留","分为两窗"):draw(p,amber)
        out.append('</g>')
        note="J4 引线位留空，U6 底部双窗见放大图。" if not i else ("热插拔座、测试点"+("、J5、J6" if v=="S" else "")+"留空，保留 U3 底部九格。")
        label(x+30,760,note,20)
    assert len(top_items)==14
    rect(38,816,1524,375,"#ffffff",20)
    label(75,875,"U6.13",29,ink,700)
    label(75,910,"正面放大",19,ink)
    label(75,946,"单位 mm",19,ink)
    out.append('<g transform="translate(359,1001) scale(110) translate(-119.45,-29.08)">')
    rect(118.95,27.755,1,2.65,"#d9e2f1")
    for p in top_items:draw(p,blue if isinstance(p,gp.ArcPoly) else jade)
    out.append('</g>')
    label(591,886,"0.125 mm 钢网   /   U6 散热焊盘必须焊妥",28,ink,700)
    label(591,948,"中间两窗各 0.95 × 1.17，四角 R0.05，间隙 0.20。",24)
    label(591,995,"两窗中心相对焊盘中心沿纵向偏移 ±0.685，合计覆盖约 83.72%。",23)
    label(591,1042,"两侧各 6 个 0.50 × 0.25 引脚开口保持原样。",23)
    label(591,1126,"请与制网厂确认正反面方向、板面避让及细间距开口的脱模能力。",22,amber,700)
    out.append('</svg>')
    return ("\n".join(out)+"\n").encode("utf8")

def zipped(layers):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as output:
        for ext,data in layers.items():
            info=zipfile.ZipInfo(LAYERS[ext],date_time=(2026,1,1,0,0,0))
            info.create_system=0;info.external_attr=0x20
            output.writestr(info,data,compress_type=zipfile.ZIP_STORED)
    return stream.getvalue()

def save(path,data,build):
    if build:
        assert path.resolve().is_relative_to(OUT)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    assert path.read_bytes()==data,path

def run(v,build):
    slug="SG12L" if v=="C" else "SG12L-S"
    folder=OUT/v
    src=ROOT/"核验"/v/"native"/f"{slug}-projectR5"/"reopen"
    orig=src/"export"/"Gerber.zip"
    board=ROOT/"电路"/v/"layout.json"
    layout=json.loads(board.read_text("utf-8"))
    manifest=json.loads((src/"manifest.json").read_text("utf-8-sig"))
    assert layout["stamp"]["text"]==slug+" C5"
    assert sha(board.read_bytes())==manifest["design_sha256"]
    log=[slug+" C5 · 可选钢网，离线回读通过",f"来源 {orig.relative_to(ROOT).as_posix()}",
         f"板图 SHA-256 {sha(board.read_bytes())}",f"原 ZIP SHA-256 {sha(orig.read_bytes())}"]
    with zipfile.ZipFile(orig) as srczip:
        assert srczip.testzip() is None
        assert all(srczip.namelist().count(n)==1 for n in LAYERS.values())
        layers={ext:srczip.read(name) for ext,name in LAYERS.items()}
    for ext,data in layers.items():log.append(f"原 {ext} SHA-256 {sha(data)}")
    log.append("")
    refs={ext:original(layout,ext,layers[ext]) for ext in ("GTP","GBP")}
    target={ext:change(layers[ext],refs[ext]) for ext in refs}
    target["GKO"]=layers["GKO"]
    archive=folder/f"{slug}-C5-STENCIL-ONLY-HAND-0125mm.zip"
    save(archive,zipped(target),build)
    with zipfile.ZipFile(archive) as dst:
        assert dst.testzip() is None and dst.namelist()==list(LAYERS.values())
        check={ext:dst.read(name) for ext,name in LAYERS.items()}
    assert target==check
    csvdata=io.StringIO(newline="")
    table=csv.writer(csvdata)
    table.writerow(["层","位号","脚","Gerber X/mm","Gerber Y/mm","原宽/mm","原高/mm","处置","输出开口数"])
    for ext in refs:
        expected,regions=check_layer(ext,refs[ext],check[ext],v,log)
        for p,r,k,why in expected:table.writerow([ext,r,k,*tuple4(p),why,1 if why=="保留" else 2 if why=="分为两窗" else 0])
    assert check["GKO"]==layers["GKO"]
    a,b=map(parse,(check["GKO"],layers["GKO"]))
    assert outline(a).symmetric_difference(outline(b)).is_empty
    save(folder/"两面核对图.svg",preview(v,slug,check,refs),build)
    log.append(f"GKO {len(a)} 个图元，边界与内部槽均逐字节相同，几何对称差 0 mm²。")
    log.append("")
    for ext,data in check.items():
        save(folder/"layers"/LAYERS[ext],data,build)
        log.append(f"钢网 {ext} SHA-256 {sha(data)}")
    log.append(f"钢网 ZIP SHA-256 {sha(archive.read_bytes())}")
    save(folder/"逐孔对照.csv",csvdata.getvalue().encode("utf-8-sig"),build)
    save(folder/"源摘要与回读.txt",("\n".join(log)+"\n").encode("utf-8"),build)
    print("\n".join(log[8:14]))
    print(f"PASS {v} archive, log, CSV, geometry and all source/output SHA-256 values")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build",action="store_true",help="Regenerate the derived files under this script's folder")
    args=parser.parse_args()
    for pkg in ("gerbonara","shapely"):print(pkg,importlib.metadata.version(pkg))
    for v in "CS":run(v,args.build)
    checksum=OUT/'SHA256SUMS.txt'
    files=sorted(p for p in OUT.rglob("*") if p.is_file() and p!=checksum and "__pycache__" not in p.parts)
    blob="".join(f"{sha(p.read_bytes())}  {p.relative_to(OUT).as_posix()}\n" for p in files)
    save(checksum,blob.encode("utf8"),args.build)
    print(f"PASS {len(files)} delivery checksums")
if __name__=="__main__":main()
