"""Read-only SG12L handover verifier. Python >=3.11, no packages, desktop or network required."""
from __future__ import annotations
from pathlib import Path, PurePosixPath, PureWindowsPath
from html.parser import HTMLParser
from urllib.parse import unquote,urlsplit
from decimal import Decimal
from collections import Counter,defaultdict
import argparse,csv,hashlib,json,re,sys,zipfile
BASE=Path(__file__).resolve().parents[1]
A='07-嘉立创Agent';C='06-拾光L蓝牙版';O='01-原作资料'
INDEX='00-拾光L-工程入口.html'
SUM='00-完整性核对.sha256'
SKIP={'__pycache__','.git','node_modules','.venv','.ocptmp','_work'}
def need(x,msg):
    if not x:raise ValueError(msg)
def read(p):return p.read_text(encoding='utf-8-sig')
def js(p):return json.loads(read(p))
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def clean(name):
    pos=PurePosixPath(name);win=PureWindowsPath(name)
    need(pos.as_posix()==name and not pos.is_absolute()and not win.anchor and '\\'not in name and ':'not in name and not any(k in ('.','..','') or k.endswith((' ','.')) or PureWindowsPath(k).is_reserved() or '\n'in k or '\r'in k for k in pos.parts),'Unexpected path '+name)
    return name
def safe(base,name):
    p=base/clean(name)
    need(p.resolve().is_relative_to(base.resolve()) and not p.is_symlink(),'Path outside tree '+name)
    return p
def files(base):
    yield base/INDEX
    for folder in [O,C,A]:
        for path in sorted((base/folder).rglob('*')):
            if not path.is_file():continue
            rel=path.relative_to(base)
            if SKIP.intersection(rel.parts) or path.name.startswith(('.','~','$')) or path.suffix in ['.pyc','.pyo','.tmp','.bak','.log'] or path.name in ('agent.jsonl','Thumbs.db','desktop.ini'):continue
            yield safe(base,rel.as_posix())
def checksums(file,base):
    keys=set()
    for row in read(file).splitlines():
        h,separator,name=row.partition('  ')
        need(separator and re.fullmatch('[a-fA-F0-9]{64}',h)and name and name.casefold()not in keys,'Invalid line in '+str(file))
        keys.add(name.casefold())
        need(digest(safe(base,name))==h.lower(),'SHA-256 mismatch '+name)
    return keys
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.links=[];self.ids=set();self.dup=[]
    def handle_starttag(self,tag,attrs):
        keys=set()
        for k,v in attrs:
            if not v:continue
            if k in keys and k in {'src','href','id','class'}:self.dup.append((tag,k))
            keys.add(k)
            if k=='id'or(tag=='a'and k=='name'):self.ids.add(v)
            if k in ('src','href','poster') and tag not in ('use','image'):self.links.append(v)
def verify_links(base,paths,archived):
    links=defaultdict(list);bases={};ids={};errors=[];n=0
    for path in paths:
        if path.suffix not in ('.html','.md'):continue
        text=read(path)
        if path.suffix=='.html':
            doc=Parser();doc.feed(text);doc.close();ids[path]=doc.ids
            links[path]=doc.links
            base_url=re.findall(r'<base href="([^"]+)">',text)
            if base_url:
                need(len(base_url)==1 and base_url[0]in ('./','../'),'Base reference '+str(base_url))
                bases[path]=(path.parent/base_url[0]).resolve()
                links[path].remove(base_url[0])
            if doc.dup:errors.append(path.name+' duplicate HTML attributes '+str(doc.dup[:2]))
        else:
            text=re.sub(r'(?ms)^'+'~~~.*?^~~~','',text)
            links[path]=re.findall(r'\[[^]\r\n]*\]\(([^)\r\n]+)\)',text)
    for source,targets in links.items():
        for href in targets:
            link=urlsplit(href)
            if link.scheme in ('http','https','data','mailto','blob'):continue
            if link.scheme or link.netloc:
                errors.append(str(source.relative_to(base))+' nonportable '+href[:115]);continue
            target=(bases.get(source,source.parent)/unquote(link.path)).resolve()if link.path else source
            n+=1
            if not target.is_relative_to(base)or not target.exists():
                errors.append(source.relative_to(base).as_posix()+' -> '+unquote(href)[:140]);continue
            if target in ids and link.fragment and unquote(link.fragment)not in ids[target]:
                if target.name=='采购清单.html'and link.fragment in ('C','S'):continue
                if target.name=='工程入口.html'and re.fullmatch('[CS][24](-green)?',link.fragment):continue
                errors.append(source.name+' fragment '+href)
    if errors:raise ValueError('Link errors '+str(len(errors))+'\n'+'\n'.join(errors[:25]))
    return len(links),n
def revision(v,t):return 'SG12L-'+('S-'if v=='S'else'')+'project'+t
def board(c,v,t):
    name=revision(v,t);folder=c/'核验'/v/'native'/name/'reopen'
    receipt=js(folder/'publication.json')
    need(receipt['ok'] and receipt['project']==name and receipt['variant']==v and receipt['engineering_only']and not receipt['can_order'],name)
    for key,scope,n in [('files',c,20),('evidence',folder,5)]:
        need(len(receipt[key])==n,'Receipt length '+name)
        for fn,h in receipt[key].items():need(digest(safe(scope,fn))==h,'Release file '+fn)
    rep=js(folder/'replay.json');cam=js(folder/'CAM.json');status=js(folder/'status-reopen.json')
    drc=js(folder/'drc.json');count=2 if t=='R5'else 4
    met=(159,109,540,548,2366,181,73,125.7)if v=='C' else (153,107,530,538,2387,190,56,99.9)
    actual=(rep['components'],rep['networks'],rep['schematic_pins'],cam['pads'],rep['readback']['LINE'],cam['vias'],cam['non_plated'],cam['outline_mm'][0])
    need(met==actual and rep['readback']['VIA']==met[5],name+' count '+str(actual))
    need(rep['ok']and rep['project']==name and rep['cam']and not rep['can_order']and not any(rep[k]for k in ['schema_failures','opens','shorts','unmapped_or_floating']),'CAM or format '+name)
    need(status['drc_pass']and status['ok']and status['strict']and status['ratlines']==status['issues']==0 and not status['has_more']and status['pages']==rep['bundle_counts']['SCH_PAGE']==8,'Native check '+name)
    need(drc['detail']['state']=='passed'and drc['detail']['totalCount']==drc['detail']['failedItems']==drc['rats']['total']==0 and not drc['detail']['violations']and not drc['rats']['items'],'DRC '+name)
    need(cam['metal_slots']==16 and cam['slots']==2 and cam['outline_mm'][1]==93.8 and cam['copper_layers']==count==len(rep['stackup']['layer_ids']),'CAM '+name)
    need(len(rep['layers'])==6+count and all(t['both_within_6um']and t['unmatched_mm2']==0 for t in rep['layers'].values()),'Compare '+name)
    need(rep['layout_sha256']==cam['layout_sha256']==digest(c/'电路'/v/'layout.json'),'Layout '+name)
    need(receipt['gerber']=='制板/'+v+'/'+name+'/Gerber.zip' and receipt['gerber_sha256']==cam['gerber_sha256']==rep['exports']['Gerber.zip']==digest(c/receipt['gerber']),'Gerber '+name)
    need(receipt['project_entry']=='嘉立创/'+name+'/'+name+'.eprj3','EPRJ3 '+name)
    for filename in ('Gerber.zip','Netlist.net','Placement.tsv','BOM.tsv','PcbInfo.txt','IPC-D-356A.ipc'):
        need(digest(folder/'export'/filename)==digest(c/'制板'/v/name/filename),filename+' copy '+name)
    return receipt
def costs(c):
    q=js(c/'下单参数.json');cases=set()
    need(all(q[k]is False for k in ['can_order','已上传','已提交','已付款'])and q['装机数量']==1 and q['打样片数']==5,'Order status')
    need(q['共用']['表面处理']=='沉金 1 µin' and len(q['试算'])==5 and sum(x['已点表单检查']for x in q['试算'])==4,'Options')
    with (c/'采购/采购清单.csv').open(encoding='utf-8-sig',newline='')as f:rows=list(csv.DictReader(f))
    results={}
    for r in q['试算']:
        v=r['版型'];t=r['版本'];key=(v,t,r['阻焊与丝印'][0])
        need(key not in cases and revision(v,t)==r['原生工程'],'Pricing option')
        cases.add(key)
        amt=sum(Decimal(str(z))for z in r['费用'])
        need(amt==Decimal(str(r['板费合计'])),'Board price')
        selected=[p for p in rows if p['方案'].startswith(v)]
        need(len(selected)==len(set(p['编号']for p in selected))==(63 if v=='C'else 64),'Purchase row count')
        for line,total in [('降本目标整行元','小批目标'),('合单预算整行元','合单估算')]:
            need(sum(Decimal(p[line])for p in selected if p['编号']!='P01'and not p['编号'].startswith('T'))+amt==Decimal(str(r[total])),'Pricing '+str(key))
        results[key]=r
    for v,fname in [('C','C小批省钱询价.csv'),('S','S无券小批询价.csv')]:
        with (c/'采购'/fname).open(encoding='utf-8-sig',newline='')as f:lines=list(csv.DictReader(f))
        need(sum(Decimal(p['降本目标整行元'])for p in lines)==Decimal(str(results[(v,'R5','白')]['小批目标'])),'CSV total '+fname)
    hashes=re.findall(r'^([a-f0-9]{64})  (.+)$',read(c/'核验/二次复核/采购/回读结果.txt'),re.M)
    need(len({name for h,name in hashes})==len(hashes)==28,'Procurement check scope')
    for h,name in hashes:need(digest(safe(c,name))==h,'Procurement source '+name)
    need(digest(c/'采购/采购清单.csv') in read(c/'核验/工艺对照/工艺合规说明.md'),'Purchase report version')
    return results
def run(base=BASE,must=False):
    base=base.resolve();cs=base/SUM;c=base/C
    paths=list(files(base));seen={q.relative_to(base).as_posix().casefold()for q in paths}
    need(len(seen)==len(paths),'Duplicate paths')
    need(not must or cs.is_file(),'Missing archive file list')
    if cs.is_file():
        got=checksums(cs,base)
        need(not(seen-got),'Files outside the manifest '+str(sorted(seen-got)[:3]))
        need(not(got-seen),'Unknown items in manifest')
        print('Archive files verified',len(got),flush=True)
    groups={q.parent.relative_to(c).as_posix():len(checksums(q,q.parent))for q in sorted(c.rglob('SHA256SUMS.txt'))}
    need(len(groups)>=6,'Subsystem records')
    print('Subsystem checks',groups,flush=True)
    reports=js(c/'核验/重建记录.json')
    need(len(reports)==4,'Rebuilds')
    records={}
    for v in 'CS':
        for t in ['R5','G4']:
            r=board(c,v,t);n=r['project'];rec=next(x for x in reports if x['original']==n)
            need(rec['verified']and not rec['can_order']and rec['original_gerber_sha256']==r['gerber_sha256']and rec['identical_outline']and rec['identical_drill_programs']and rec['identical_flying_probe']and len(rec['matching_data'])==5,n+' reproduction')
            need(len(rec['layers'])==(8 if t=='R5'else 10)and all(k['exact_surface']and k['area_xor_mm2']==0 for k in rec['layers'].values()),n+' layers')
            for k,h in rec['layout'].items():need(digest(safe(c/'电路',k))==h,'Rebuild layout '+k)
            records[n]=r
            print(n,r['gerber_sha256'][:16],'DRC 0, rats 0, CAM OK, rebuild OK',flush=True)
    plans=costs(c)
    count=len(plans)
    model=json.loads(re.search(r'const MODELS=(.*);',read(c/'工程入口.html'))[1])
    need(set(model)=={'C2','S2','C4','S4'},'Portal variants')
    for key,m in model.items():
        rec=records[m['n']]
        need(m['v']==key[0]and str(m['l'])==key[1] and m['sha']==rec['gerber_sha256'] and m['links']['native']==rec['project_entry'] and m['links']['gerber']==rec['gerber'],'Portal version '+key)
        need(m['n']==revision(key[0],m['t']) and m['t']==('R5' if key[1]=='2' else 'G4'),'Selected revision '+key)
        offers={color:dict(pcb=info['板费合计'],low=info['小批目标'],all=info['合单估算'],done=info['已点表单检查']) for (variant,version,color),info in plans.items() if variant==key[0] and version==m['t']}
        need(m['prices']==offers and offers,'Portal price '+key)
        doc=safe(c,m['links']['drawing'])
        need(doc==(c/'制板'/'审稿图'/(m['n']+'.pdf')) and doc.read_bytes().startswith(b'%PDF-'),'Proof sheet '+key)
        source=read(doc.with_suffix('.svg'))
        need(m['n'] in source and m['sha'] in source and 'G85' in source and '0.2001' in source,'Hole drawing '+key)
        need(m['links']['low']==('采购/C小批省钱询价.csv' if key[0]=='C' else '采购/S无券小批询价.csv'),'Purchase link '+key)
        for s in m['links'].values():need(safe(c,s).is_file(),'Portal link '+s)
    for name in re.findall(r"['\x22]([0-9][0-9]-[^'\x22/]+\.png)['\x22]",read(c/'工程入口.html')):need((c/'结构/预览'/name).is_file(),'Image '+name)
    need((c/'随盒使用卡.pdf').read_bytes().startswith(b'%PDF-') and '随盒使用卡.pdf' in read(c/'工程入口.html'),'Card link')
    print('Quote combinations',count,'Portal models',len(model),flush=True)
    pages,nlinks=verify_links(base,paths,cs.is_file())
    print('Documents',pages,'local links',nlinks,flush=True)
    checked=Counter()
    for file in paths:
        typ=file.suffix.lower()
        if typ not in ('.xlsx','.3mf','.epro2','.zip'):continue
        with zipfile.ZipFile(file)as z:need(z.testzip()is None,'Archive CRC '+file.name)
        checked[typ]+=1
    print('ZIP contents verified',dict(checked),flush=True)
    print('PASS local engineering evidence only. No order, factory review or physical test.')
    return True
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-manifest',action='store_true')
    z=parser.parse_args()
    try:run(must=z.require_manifest)
    except (OSError,KeyError,ValueError,zipfile.BadZipFile,StopIteration)as err:
        print('FAILED',err,file=sys.stderr);raise SystemExit(1)
