"""Create an offline, clickable reading copy plus a four-page A4 review. Source files are not overwritten."""
from pathlib import Path
import re,os,sys,json,html,csv,shutil,tempfile,hashlib,urllib.parse
import markdown,pymupdf
from decimal import Decimal
from printdocs import pdf
from review import ROOT,need,load,write,TMP
from native import BASE
from publish import check_local
AGENT=Path(__file__).resolve().parent
DOCS=ROOT/'阅读'
REVIEW=ROOT/'下单审查.md'
PUBLIC={'下单审查.md','复刻对照.md','README.md'}
def text(path):return path.read_text(encoding='utf-8-sig')
def rel(fp,folder):
    return Path(os.path.relpath(fp,folder)).as_posix()
def toc():
    src=[*sorted(ROOT.rglob('*.md')),AGENT/'README.md']
    entries={}
    for f in src:
        if not f.is_file() or set(f.parts).intersection({'阅读','LICENSES','.ocptmp','vendor'}):continue
        if f.parent==ROOT and f.name in PUBLIC:out=f.with_suffix('.html')
        elif f.parent==AGENT:out=f.with_suffix('.html')
        elif f.with_suffix('.html').exists():out=f.with_suffix('.html')
        else:out=(DOCS/f.relative_to(ROOT)).with_suffix('.html')
        entries[f.resolve()]=out
    return entries
def mdhtml(t,src,dst,mapping):
    body=markdown.markdown(t,extensions=['tables','fenced_code','sane_lists'])
    def edit(match):
        prop,attr=match.group(1),html.unescape(match.group(2))
        url=urllib.parse.urlsplit(attr)
        if url.scheme or url.netloc or not url.path:
            need(not url.scheme or url.scheme in ('https','http'),'Unexpected embedded scheme '+url.scheme)
            if prop=='src' and url.scheme:return 'alt="外部图像"'
            return match[0]
        file=(src.parent/urllib.parse.unquote(url.path)).resolve()
        need(file.is_relative_to(BASE),'Link outside project '+attr)
        dest=mapping.get(file,file)
        path=rel(dest,dst.parent)
        if url.fragment:path+='#'+url.fragment
        return prop+'="'+html.escape(path,quote=True)+'"'
    return re.sub(r'\b(href|src)="([^"]*)"',edit,body)
def quote_audit():
    o=load(ROOT/'下单参数.json')
    need([o[x]for x in ['can_order','已上传','已提交','已付款']]==[False]*4,'Review sign-off state')
    need(len(o['试算'])==5 and sum(r['已点表单检查']for r in o['试算'])==4,'Missing quote')
    amt={};seen=set()
    with (ROOT/'采购/采购清单.csv').open(encoding='utf-8-sig')as fp:supplies=list(csv.DictReader(fp))
    for row in o['试算']:
        v=row['版型'];tag=row['版本'];n=row['原生工程']
        need(n=='SG12L-'+('S-'if v=='S'else'')+'project'+tag,n)
        if n not in seen:check_local(n);seen.add(n)
        q=ROOT/'核验'/v/'native'/n/'reopen'
        cam=load(q/'CAM.json');report=load(q/'replay.json')
        inp=o['版型'][v];layer=o['层别'][tag]
        need(inp['外接尺寸_mm']==cam['outline_mm'] and cam['vias']==inp['过孔']and cam['non_plated']==inp['NPTH圆孔'],'Hole counts '+n)
        need(inp['PTH含过孔']==cam['vias']+cam['plated_lands']and cam['metal_slots']==16 and cam['slots']==2,'Drill files')
        need(cam['copper_layers']==layer['层数']==len(report['stackup']['layer_ids']) and report['stackup']['mark'].endswith(layer['丝印板号']),'Stack')
        need(report['networks']==(109 if v=='C'else 107)and not any(report[k]for k in ['opens','shorts','unmapped_or_floating']),'Nets')
        board=sum(Decimal(str(m))for m in row['费用'])
        need(board==Decimal(str(row['板费合计'])),'Fee mismatch')
        if tag=='R5':amt[v]=board
        sel=[k for k in supplies if k['方案'].startswith(v)and k['编号']!='P01']
        need(len(sel)==(62 if v=='C'else 63),'Buying list '+v)
        for hdr,field in [('降本目标整行元','小批目标'),('合单预算整行元','合单估算')]:
            # P01 always comes from the no-coupon quote. Both cases use borrowed tools.
            total=sum(Decimal(k[hdr]) for k in sel if not k['编号'].startswith('T'))
            need(total+board==Decimal(str(row[field])),f'Cost {field} {v} {total+board}')
            need(f"{row[field]:.2f}"in text(REVIEW),'Missing cost in handout')
    need(len(seen)==4 and len(amt)==2,'Variants')
CSS="""
*{box-sizing:border-box}html{font-size:16px;color:#1c3540;background:#f3f6f5;scroll-behavior:smooth}
body{font:1rem/1.85 "Microsoft YaHei","PingFang SC",Arial,sans-serif;margin:0;-webkit-print-color-adjust:exact;overflow-wrap:anywhere}
nav{display:flex;align-items:center;justify-content:space-between;color:#133c42;padding:18px 0;flex-wrap:wrap;gap:8px}
nav b{font:700 15px Consolas,monospace;letter-spacing:.09em}nav a{margin-left:18px}
a{color:#00675f;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}
a:hover{color:#a24734}main,nav{width:min(1110px,94%);margin:auto}article{background:white;padding:48px min(6vw,70px);margin:0 auto 28px;border:1px solid #dbe5e4;border-radius:12px;box-shadow:0 3px 20px #10383807}
header,footer{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
header{color:#00665e;font-size:.84em;font-weight:700;border-bottom:2px solid #123e43;padding-bottom:10px}
header span{font-family:Consolas,monospace;letter-spacing:.05em}header b{color:#9a4a2e}
h1,h2,h3{color:#153842;line-height:1.4;font-weight:700}
h1{font-size:2rem;margin:.8em 0 .6em}h2{font-size:1.36rem;margin:1.6em 0 .7em;color:#03615c}
h3{font-size:1.06rem;margin:1.3em 0 .45em}p{margin:.75em 0}strong{color:#213e49}
h1+p{background:#f0f7f6;border-left:4px solid #147067;padding:14px 19px}
table{width:100%;border-spacing:0;border-collapse:collapse;font-size:.90rem;line-height:1.64}
th,td{border-bottom:1px solid #d5e1df;vertical-align:top;text-align:left;padding:9px 10px}th{color:white;background:#20494c;font-weight:600}
tr:nth-child(even) td{background:#f2f7f6}th:first-child,td:first-child{font-weight:600}
.tab{overflow:auto;margin:1em 0}pre,code{font:90%/1.65 Consolas,"Microsoft YaHei",monospace;color:#154852;background:#f0f5f6;border-radius:4px}
code{padding:2px 4px}pre{overflow:auto;padding:14px;white-space:pre-wrap}
li{margin:.55em 0;padding-left:4px}ol,ul{padding-left:1.55em}
blockquote{margin:1em 0;padding:8px 20px;color:#5a453d;background:#faf4ef;border-left:4px solid #cc8163}
img{max-width:100%;height:auto;display:block;margin:14px auto;border-radius:7px}
footer{font-size:.82em;border-top:1px solid #9cb8b5;color:#4a6668;margin-top:30px;padding-top:12px}
.review{max-width:930px}.review h1{font-size:1.75rem}.review h2{font-size:1.19rem}.review li{margin:.48em 0}
.review ul{list-style:none;padding:0}.review td:first-child{min-width:7.5em}
@media(max-width:700px){body{font-size:15px}article{padding:18px}nav a{margin:0 10px 0 0}h1,.review h1{font-size:1.5rem}td,th{min-width:6em;font-size:13px;padding:7px}table{width:max-content;max-width:1150px}.tab{overflow-x:auto}td{max-width:42vw}}
@page{size:A4;margin:0}
@media print{
html{background:white}nav{display:none}main{width:100%;max-width:none!important}
article{border:0;border-radius:0;box-shadow:none;margin:0;padding:14mm}
article.review{width:210mm;height:296.65mm;break-after:page;margin:0;padding:13.3mm 14.6mm 12.5mm;position:relative;font:10.5pt/1.64 "Microsoft YaHei",sans-serif}
article.review:last-child{break-after:auto}header{font-size:9.5pt;padding-bottom:3.1mm}
.review h1{font-size:19pt;margin:4mm 0 3.9mm}.review h2{font-size:12.8pt;margin:5.1mm 0 2.2mm}
.review h1+p{padding:2.7mm 3.4mm;border-left:1mm solid #147067}
.review .tab{margin:2.6mm 0;overflow:visible}.review table{font-size:9.7pt;line-height:1.44}
.review td,.review th{padding:1.85mm 1.9mm;min-width:0;vertical-align:middle}
.review td:first-child{min-width:0}.review tr{break-inside:avoid}.review p{margin:2.5mm 0}
.review footer{position:absolute;bottom:10.6mm;left:14.6mm;right:14.6mm;margin:0;padding-top:2.1mm;font-size:8.9pt}
.review .links{font-size:9.1pt;line-height:1.5;margin-top:3mm}
.review:nth-child(1) td:first-child,.review:nth-child(2) td:first-child{white-space:nowrap}
.review:nth-child(2) table td{padding-top:2.25mm;padding-bottom:2.25mm}
.review:nth-child(3) li,.review:nth-child(4) li{margin:2.6mm 0}
.review:nth-child(4) ul{margin:1.2mm 0}
a{text-decoration:none;color:#00655f} 
}
"""

def s_pricing():
    """Export a single unambiguous S no-discount comparison, retaining the old optional discount case."""
    src=ROOT/'采购/小批询价.csv'
    with src.open(encoding='utf-8-sig',newline='')as fp:
        rd=csv.DictReader(fp);selected=list(rd)
    q=next(t for t in load(ROOT/'下单参数.json')['试算']if t['版型']=='S'and t['版本']=='R5')
    p=selected[0]
    need(p['编号']=='P01' and len(selected)==64,'S supply list')
    p.update(降本目标单价元=str(q['板费合计']),降本目标整行元=str(q['板费合计']),降本依据='无券参数试算',降本链接=load(ROOT/'下单参数.json')['网址'],降本条件='五片整批，不含快递。仅用于 S 版 R5，左列另需壳内手焊。')
    need(sum(Decimal(r['降本目标整行元'])for r in selected)==Decimal(str(q['小批目标'])),'S purchase sum')
    with (src.parent/'S无券小批询价.csv').open('w',encoding='utf-8-sig',newline='')as out:
        wr=csv.DictWriter(out,fieldnames=rd.fieldnames);wr.writeheader();wr.writerows(selected)
def emit(src,target,mapping):
    if src.with_suffix('.html').resolve()==target.resolve() and src!=AGENT/'README.md' and src.parent!=ROOT:return
    isReview=src==REVIEW
    landing=rel(ROOT/'工程入口.html',target.parent)
    review=rel(ROOT/'下单审查.html',target.parent)
    pdf_link=rel(ROOT/'下单审查.pdf',target.parent)
    source=rel(src,target.parent)
    split=text(src).split('\n---\n')if isReview else[text(src)]
    title=html.escape(split[0].strip().splitlines()[0].lstrip('# '))
    nav=f'<nav><b>SHIGUANG　/　L12</b><div><a href="{landing}">工程入口</a><a href="{review}">下单审查</a><a href="{pdf_link}">四页审查单 PDF</a><a href="{source}">原文</a></div></nav>'
    body=['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><style>'+CSS+'</style></head><body>'+nav+'<main>']
    for i,t in enumerate(split):
        key='review' if isReview else 'reading'
        short='ORDER REVIEW　 /　 2026.12.28' if isReview else 'TECHNICAL NOTES'
        section=mdhtml(t.strip(),src,target,mapping)
        section=section.replace('<table>','<div class="tab"><table>').replace('</table>','</table></div>')
        if isReview:
            section=section.replace('<p><a href=','<p class="links"><a href=')
        foot=(f'SG12L　 /　 0{i+1}　—　04'if isReview else '拾光 L12　·　工程资料')
        body.append(f'<article class="{key}"><header><span>SHIGUANG L12　 /　 {short}</span><b>本地工程　·　未下单</b></header>'+section+f'<footer><span>未做实物验收。配套链接见同目录的下单审查.html。</span><span>{foot}</span></footer></article>')
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(''.join(body)+'</main></body></html>',encoding='utf8')
def review_pdf():
    folder=TMP/'print-profiles'
    folder.mkdir(parents=True,exist_ok=True)
    target=REVIEW.with_suffix('.pdf')
    with tempfile.TemporaryDirectory(dir=folder)as tmp:
        raw=Path(tmp)/'doc.pdf'
        pdf(REVIEW.with_suffix('.html'),raw)
        with pymupdf.open(raw)as doc:
            need(len(doc)==4,'Pagination '+str(len(doc)))
            for i,page in enumerate(doc):
                z=page.get_text('text')
                need('未下单'in z and '未做实物验收'in z and len(z)>473, 'Content loss '+str(i))
                foot=page.search_for('未做实物验收')[0]
                boxes=sorted([(round(b[3],1),b[4][:26])for b in page.get_text('blocks')if b[1]<foot.y0-1 and b[6]==0])
                print('A4',i+1,len(z),'end',boxes[-1],'footer',round(foot.y0,2))
                need(boxes[-1][0]<foot.y0-8,'Page overflow')
                for link in page.get_links():
                    # Keep supplier web citations. The archive's navigable copy is the HTML.
                    if link['kind']!=pymupdf.LINK_URI or not link.get('uri','').startswith(('https:','http:')):page.delete_link(link)
            doc.set_metadata(dict(title='拾光 L12 · 下单审查',subject='SG12L　四份设计与五种报价，未提交',author='SG12L'))
            doc.save(target,garbage=4,deflate=True)
        with pymupdf.open(target)as final:
            need(len(final)==4,'Final page count')
            need(all(not l.get('file')and l.get('uri','').startswith('http')for p in final for l in p.get_links()),'External paths left in PDF')
if __name__=='__main__':
    quote_audit();s_pricing()
    m=toc()
    for s,t in m.items():emit(s,t,m)
    print('HTML',len(m),'document paths')
    if '--no-pdf'not in sys.argv:review_pdf()
