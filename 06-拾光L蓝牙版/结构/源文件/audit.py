"""Read-only SG12L package verification. Python 3.10+ with standard library only."""
import csv,hashlib,html.parser,json,math,struct,sys,zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parent.parent
D=ROOT.parent
def read(p):return p.read_text('utf-8-sig')
def rows(p):
    with (ROOT/p).open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))[1:]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tested(b,message):
    if not b:raise ValueError(message)
def stl(p):
    b=p.read_bytes();num=struct.unpack_from('<I',b,80)[0]
    tested(num and len(b)==84+50*num,p)
    ids={};edges=Counter();vol=0.
    for face in struct.iter_unpack('<12fH',b[84:]):
        a,b,c=face[3:6],face[6:9],face[9:12]
        i,j,k=[ids.setdefault(v,len(ids)) for v in (a,b,c)]
        tested(i!=j and j!=k and k!=i,p)
        edges.update([(i,j),(j,k),(k,i)])
        vol+=a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0])
    tested(math.isfinite(vol) and vol>0,p)
    tested(all(n==1 and edges[y,x]==1 for (x,y),n in edges.items()),p)
    return num
def package(p):
    with zipfile.ZipFile(p)as z:
        tested(z.testzip() is None,p)
        data=ET.fromstring(z.read('3D/3dmodel.model'))
    tested(data.get('unit')=='millimeter',p)
    ids=set()
    for o in data.findall('./{*}resources/{*}object'):
        tested(o.get('id') not in ids,p);ids.add(o.get('id'))
        v=o.find('./{*}mesh/{*}vertices');faces=o.find('./{*}mesh/{*}triangles')
        tested(len(v)>3 and len(faces)>3,p)
        for face in faces:
            tested(all(0<=int(face.get(k))<len(v)for k in ['v1','v2','v3']),p)
    jobs=data.findall('./{*}build/{*}item')
    tested(all(j.get('objectid') in ids for j in jobs),p)
    return len(jobs)
class Links(html.parser.HTMLParser):
    def __init__(self,p):
        super().__init__();self.base=p.parent;self.urls=[];self.ids=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='base':self.base=(self.base/a['href']).resolve();return
        for k in ('href','src'):
            if k in a and not a[k].startswith(('https:','http:','data:','blob:')):
                self.urls.append(unquote(a[k]))
        if 'id'in a:self.ids.append(a['id'])
def main():
    for v in 'CS':
        directory=D/'电路'/v
        p=directory/'placement.json';l=directory/'layout.json'
        for sig,r in [(digest(p),'装配间隙'),(digest(p),'轴脚与模组开口'),(digest(l),'天线距离')]:
            tested(sig in read(ROOT/'核验'/(r+'.txt')),v+' 输入文件变化，请重新检查 '+r)
        part=json.loads(read(p));layout=json.loads(read(l))
        for key in ['pads','edge','holes','bodies','rf']:
            tested(part[key]==layout[key],v+' '+key)
        tested(part['parts']['C6']['side']==1 and part['parts']['C2']['side']==0,'C6 C2')
        print(v,'placement',digest(p)[:16],'layout',digest(l)[:16])
    for key,base in [('核验/加工文件索引','加工'),('核验/浅沉头回读','加工'),('照片选件/加工量与回读','照片选件'),('分色排版/回读','分色排版')]:
        for q in rows(key+'.csv'):
            path=ROOT/base/q[0]
            tested(digest(path)==q[-1],path)
    report=read(ROOT/'核验/接口路径.txt')
    paths=rows('核验/接口路径.csv')
    tested(len(paths)==68 and min(float(x[2])for x in paths)>.16,'接口进出记录')
    for v in 'CS':
        for f in ('01-top-shell.stl','02-tray.stl'):
            tested(digest(ROOT/'加工'/v/f) in report,'接口记录输入 '+v+' '+f)
        vals={n:float(q)for k,n,q in paths if k==v}
        tested(vals['常用窄头 J2/J3 互距']>=4.75,'J2 J3 同插')
        tested(vals['J3 低偏 0.225 后下缘至底盒']>=.524,'J3 前缘净距')
    print('USB sweep records',len(paths),'R5 tray and shell digests agree')
    files=sorted((ROOT/'加工').rglob('*.stl'))+sorted((ROOT/'照片选件').rglob('*.stl'))
    pats={p.relative_to(ROOT).as_posix() for p in files}
    records=rows('核验/逐层截面.csv')
    tested({r[0]for r in records}==pats and len(pats)==65,'STL 数量')
    tested(not sum(int(r[5])for r in records),'层岛记录')
    nf=sum(stl(p)for p in files)
    print('STL',len(files),'triangles',nf,'reported sections',sum(int(r[1])for r in records))
    packets=[p for parent in ['加工','照片选件','分色排版','首件试装']for p in (ROOT/parent).rglob('*.3mf')]
    items={p:package(p)for p in packets}
    tested(len(items)==14 and sum(items.values())==98,'3MF 件数')
    print('3MF',len(items),'items',sum(items.values()),'(different alternatives and trials)')
    pairs=rows('核验/碰撞明细.csv')
    tested(Counter(r[0]for r in pairs)=={'C':849,'S':840} and max(float(q[-1])for q in pairs)<.0001,'实体干涉记录')
    pins=rows('核验/编码器逐脚.csv')
    tested(len(pins)==56 and max(float(q[8])for q in pins)<.0001,'EC11 孔位')
    heads=rows('核验/浅沉头验证.csv')
    tested(len(heads)==4 and min(float(q[2])for q in heads)>=.43,'H1/H2 余料')
    branch=rows('核验/S版分支裁线.csv')
    topology=rows('核验/S版手焊路径.csv')
    nets={}
    for variant,refs in [('C',{'K1','K5','K9','L1','L5','L9'}),('S',{'J5','J6'})]:
        meta=json.loads(read(D/'电路'/variant/'placement.json'))
        for pad in meta['pads']:
            if pad['ref'] in refs and pad['net']:nets[pad['ref']+'.'+str(pad['pin'])]=pad['net']
    tested(len(topology)==16 and len(nets)==26 and all(nets[a]==n==nets[b]for n,a,b,*_ in topology),'A3 与左列及主板焊盘')
    tested(len(branch)==22 and sum(int(r[5])for r in branch)==754,'S 版 A6 裁线')
    tees={a for n,a,b,t,*_ in branch if t=='单根短尾'}
    tested(tees=={'K5.1','K9.1','L9.4','L5.4','L9.2','L5.2'},'A6 分支端号')
    deg=Counter()
    reduced=[]
    for n,a,b,t,route,cut,curve in branch:
        for pin in (a,b):
            deg[pin]+=1
            tested(nets[pin.removeprefix('T-')]==n,'A6 网名 '+pin)
        if t=='单根短尾':tested(b=='T-'+a and int(cut)==20,'A6 短尾 '+a)
        else:reduced.append((n,a.removeprefix('T-'),b.removeprefix('T-')))
    tested(deg==Counter(nets.keys())+Counter({'T-'+x:3 for x in tees}),'A6 各端子单线、分支三线')
    tested(Counter(reduced)==Counter(tuple(r[:3])for r in topology),'A3 与 A6 接线关系')
    print('S wiring 16 links / 26 terminals / 6 branches / 22 pieces / 754 mm')
    print('Collision records',len(pairs),'EC11 entries',len(pins),'S leads',len(branch))
    figs=sorted((ROOT/'预览').glob('A?-*.svg'))
    tested(len(figs)==7,'图纸数量')
    for z in figs:
        root=ET.parse(z).getroot()
        tested(root.get('width')=='210mm' and root.get('height')=='297mm',z)
    for z in (ROOT/'预览').glob('*.png'):
        with z.open('rb') as f:
            pre=f.read(24);f.seek(-12,2);end=f.read()
        tested(pre[:8]==b'\x89PNG\r\n\x1a\n' and end[4:8]==b'IEND',z)
    count=0
    for p in ROOT.rglob('*.html'):
        a=Links(p);a.feed(read(p))
        for url in a.urls:
            if url.startswith('#'):tested(url[1:]in a.ids,url)
            else:tested((a.base/url.split('#')[0]).exists(),p.name+' '+url)
        count+=len(a.urls)
    data=read(ROOT/'原图对照.html').split('const pages=',1)[1].split(',layouts=',1)[0]
    pages=json.loads(data)
    for pg in pages:
        for key in ['source','dest','link']:tested((ROOT/pg[key]).is_file(),pg[key])
    tested(len(pages)==11,'照片组数')
    print('A4 drawings',len(figs),'local references',count,'photo pairs',len(pages))
    from cad_summary import verify
    verify()
    print('PASS   文件回读和已有核验记录一致。本次未重新做三维相交、切片或实物试验。')
if __name__=='__main__':main()
