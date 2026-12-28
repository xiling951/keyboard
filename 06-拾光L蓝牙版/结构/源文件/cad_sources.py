"""R5 source bindings, aligned through-holes and stencil windows. Read-only at inputs."""
import re,json,hashlib,csv,zipfile
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent.parent
def digest(data):return hashlib.sha256(data).hexdigest()
def board_source(v):
    name='SG12L-projectR5' if v=='C' else 'SG12L-S-projectR5'
    layout=(ROOT/'电路'/v/'layout.json').read_bytes()
    lay=json.loads(layout.decode('utf-8-sig'));mech=json.loads((ROOT/'电路'/v/'placement.json').read_text('utf-8-sig'))
    for k in ('pads','bodies','holes','edge','rf'):assert lay[k]==mech[k]
    first=ROOT/'制板'/v/name/'Gerber.zip'
    z=first if first.exists() else ROOT/'核验'/v/'native'/name/'reopen/export/Gerber.zip'
    folder=ROOT/'钢网'/v
    paste=next(folder.glob('*.zip'))
    notes=(folder/'源摘要与回读.txt').read_text('utf-8-sig')
    assert digest(layout)in notes
    holes=[]
    def dimensions(x,y,w,h):return tuple(round(q,5)for q in (x,y,w,h))
    def p(u):return dimensions(u['x'],u['y'],*(u['drill'] if isinstance(u['drill'],list)else [u['drill']]*2))
    expected=[p(u)for u in lay['pads']if u['drill']]+[dimensions(x,y,d,d)for n,x,y,w,d in lay['vias']]
    with zipfile.ZipFile(z) as board,zipfile.ZipFile(paste) as st:
        for ext in ['GTP','GBP','GKO']:
            f=next(k for k in board.namelist()if k.endswith(ext))
            assert digest(board.read(f)) in notes,f
            if ext=='GKO':
                outline=board.read(f)
                assert outline==st.read(f)
                xy=[(int(x)/1e5,-int(y)/1e5)for x,y in re.findall(r'G01X(-?\d+)Y(-?\d+)D0[12]',outline.decode().split('G04 PolygonModel End')[0])]
                assert xy[:len(lay['edge'])]==[tuple(t)for t in lay['edge']],(xy[:2],lay['edge'][:2])
        for name in ['Drill_NPTH_Through.DRL','Drill_PTH_Through.DRL']:
            doc=board.read(name).decode('utf-8-sig')
            assert 'METRIC' in doc
            tools={n:float(d)for n,d in re.findall(r'T(\d+)C([\d.]+)',doc)}
            for line in doc.splitlines():
                if re.fullmatch(r'T\d+',line):d=tools[line[1:]]
                if not line.startswith('X'):continue
                pts=[(float(a),-float(b))for a,b in re.findall(r'X([-\d.]+)Y([-\d.]+)',line)]
                assert len(pts) in (1,2)
                x,y=pts[0];u,w=pts[-1];holes.append(dimensions((x+u)/2,(y+w)/2,d+abs(x-u),d+abs(y-w)))
        assert Counter(holes)==Counter(expected),(len(holes),len(expected),list((Counter(holes)-Counter(expected)).items())[:3])
        apertures={}
        for kind in ['GTP','GBP']:
            f=next(k for k in st.namelist()if k.endswith(kind));doc=st.read(f)
            assert doc==(folder/'layers'/f).read_bytes()
            txt=doc.decode('utf-8-sig');out=[]
            tools={k:(float(w),float(h))for k,w,h in re.findall(r'%ADD(\d+)R,([\d.]+)X([\d.]+)',txt)}
            for l in txt.splitlines():
                if l.startswith('G54D'):width,height=tools[l[4:-1]]
                if l.endswith('D03*'):
                    x,y=map(int,re.search(r'X(-?\d+)Y(-?\d+)',l).groups())
                    out.append((x/1e5,-y/1e5,width,height,0.))
            for region in re.findall(r'G36\*(.+?)G37\*',txt,re.S):
                pts=[(int(a)/1e5,-int(b)/1e5)for a,b in re.findall(r'X(-?\d+)Y(-?\d+)',region)]
                assert region.count('G03')==4 and '5000' in region
                x,y=zip(*pts);l=min(x);r=max(x);t=min(y);b=max(y)
                out.append(((l+r)/2,(t+b)/2,r-l,b-t,.05))
            with (folder/'逐孔对照.csv').open(encoding='utf-8-sig')as stream:
                assert len(out)==sum(int(r[-1])for r in csv.reader(stream)if r[0]==kind)
            apertures[kind]=out
    record={'layout':digest(layout),'Gerber':digest(z.read_bytes()),'GKO':digest(outline),'stencil':digest(paste.read_bytes()),'drill_count':len(holes),'via_count':len(lay['vias']),'cast_slots':sum(w!=h for x,y,w,h in holes),'profile_vertices':len(lay['edge']),'GTP':len(apertures['GTP']),'GBP':len(apertures['GBP'])}
    return record,holes,apertures
if __name__=='__main__':
    for v in 'CS':print(v,board_source(v)[0])
