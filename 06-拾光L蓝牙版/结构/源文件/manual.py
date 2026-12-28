"""Local printable wrapper for the Markdown instructions, no external runtime dependencies."""
from pathlib import Path
from html.parser import HTMLParser
from html import escape
import re,sys
HERE=Path(__file__).resolve().parent.parent
sys.path.append(str(HERE.parent.parent/'_work'/'sgl'/'mech'))
import markdown
class Check(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[];self.ids=[]
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k in ('src','href'):self.links.append(v)
            if k=='id':self.ids.append(v)
def htmltext(path):
    origin=path.parent
    def fix(m):
        ref=m.group(1)
        if ref.startswith(('http:','https:','#')):return m.group(0)
        dest=(origin/ref).resolve()
        if dest.suffix=='.md' and dest.with_suffix('.html').exists() and dest!=HERE/'装配说明.md':
            dest=dest.with_suffix('.html')
        import os
        return ']('+Path(os.path.relpath(dest,HERE)).as_posix()+')'
    md=re.sub(r'\]\(([^)]+)\)',fix,path.read_text(encoding='utf-8-sig'))
    content=markdown.markdown(md,extensions=['tables','sane_lists','fenced_code'])
    return re.sub(r'<table>(.*?)</table>',r'<div class="scroll"><table>\1</table></div>',content,flags=re.S)
def run():
    body=htmltext(HERE/'装配说明.md')
    cost=htmltext(HERE/'分色排版/材料与打印费.md')
    body=re.sub(r'<h1>.*?</h1>','',body,count=1)
    body=re.sub(r'<p><img .*?</p>','',body)
    body=body.replace('href="分色排版/材料与打印费.md"','href="#cost"')
    cost=cost.replace('<h1>','<h2 id="cost">').replace('</h1>','</h2>')
    pics=[next((HERE/'预览').glob('%02d-*.png'%j)) for j in [1,4,2,3,9,5,6,7,8,10,11,12,13]]
    gallery='<div class="photos">'+''.join('<a class="pic" href="预览/'+f.name+'"><img '+('loading="lazy" 'if i>0 else '')+'src="预览/'+f.name+'" alt="'+f.stem[3:]+'"><span>'+f.stem[3:]+'</span></a>'for i,f in enumerate(pics))+'</div>'
    intro,rest=body.split('<h2>',1)
    raw,intro2=(intro.split('<p><strong>先看结构',1)+[''])[:2]
    intro=raw
    body='<h2>'+rest
    nav=[]
    def section(m):
        k=f's{len(nav)+1}'
        name=m.group(1)
        nav.append('<a href="#'+k+'">'+str(len(nav)+1).zfill(2)+'　'+name.split(' · ')[0]+'</a>')
        return '<h2 id="'+k+'">'+name+'</h2>'
    body=re.sub(r'<h2>(.*?)</h2>',section,body)
    nav.append('<a href="#cost">'+str(len(nav)+1).zfill(2)+'　材料与打印费</a>')
    nav.append('<a href="#gallery">'+str(len(nav)+1).zfill(2)+'　全套样机图</a>')
    sheets=''.join('<a class="sheet" href="预览/'+f.name+'"><img loading="lazy" src="预览/'+f.name+'" alt="'+f.stem+'"><span>'+f.stem+'</span></a>'for f in sorted((HERE/'预览').glob('A?-*.svg')))
    template='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>拾光 12L · 打样与装配</title>
<style>
:root{--bg:#f6f7f2;--ink:#193837;--deep:#176a60;--weak:#5a706d;--line:#d4ded8;--paper:#fffefa}
*{box-sizing:border-box}html{scroll-padding-top:26px}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.85 'Segoe UI','Microsoft YaHei UI',sans-serif}
a{color:var(--deep);text-decoration:underline;text-underline-offset:4px;text-decoration-color:#a8bfb5}
a:hover{color:#bb4d54;text-decoration-color:currentColor}
main,.shell{width:min(1180px,93%);margin:auto}header{padding:24px 0 20px}.shell,.top{display:flex;align-items:center;justify-content:space-between;gap:14px}
.brand{font-weight:700;letter-spacing:.065em;color:var(--ink);text-decoration:none;display:inline-flex;align-items:center;gap:12px}
.brand:before{content:"";background:var(--deep);width:29px;height:23px;border-radius:4px;clip-path:polygon(0 0,100% 0,100% 100%,68% 100%,68% 66%,0 66%)}
code{font:12px Consolas,monospace;color:var(--weak);letter-spacing:.035em}
.hero{background:var(--paper);border:1px solid var(--line);display:grid;grid-template-columns:.86fr 1.17fr;align-items:stretch;border-radius:24px;overflow:hidden;}
.lead{padding:clamp(24px,3vw,43px)}.lead p{color:var(--weak);line-height:1.78;margin:12px 0 22px}.lead strong{color:var(--ink)}
h1{margin:7px 0 11px;letter-spacing:.01em;font-size:clamp(28px,3vw,41px);font-weight:660;line-height:1.35}
a.poster{display:flex;background:#ebe6e1}a.poster img{display:block;width:100%;object-fit:cover;object-position:center;height:100%;min-height:300px}
.actions{display:flex;gap:10px;flex-wrap:wrap}.button{background:var(--deep);color:#fff;padding:9px 16px;border-radius:9px;text-decoration:none;display:inline-block;font-size:14px}
.button:hover{background:#20433e;color:#fff}.button.light{color:var(--ink);background:#edf1eb}.button.light:hover{background:#e4eae4}
.facts{display:grid;grid-template-columns:repeat(4,1fr);gap:24px;padding:30px 0}
.facts div{display:flex;gap:1px;flex-direction:column;border-left:2px solid #aecfc5;padding-left:16px}.facts small{font-size:13px;color:var(--weak)}.facts b{font-size:20px;letter-spacing:.015em}
.layout{display:grid;grid-template-columns:210px minmax(0,1fr);gap:24px;margin-top:6px}
nav{position:sticky;top:28px;align-self:start}nav a{display:block;text-decoration:none;color:var(--ink);padding:8px 2px;border-bottom:1px solid var(--line);font-size:14px}
nav code{display:block;padding-bottom:10px}article{min-width:0;background:var(--paper);border:1px solid var(--line);border-radius:18px;padding:4px clamp(18px,3vw,35px) 32px}
h2{font-size:24px;letter-spacing:.01em;font-weight:650;margin:38px 0 16px;padding-top:32px;border-top:1px solid var(--line);line-height:1.42}
article h2:first-child{margin-top:0;border:0}h3{font-size:18px;color:var(--deep);margin:32px 0 8px}
p{margin:14px 0}ul,ol{padding-left:23px}li{margin:9px 0;padding-left:5px}li::marker{font-weight:700;color:var(--deep)}strong{font-weight:650}
.scroll{overflow-x:auto;border-radius:10px;border:1px solid var(--line);margin:18px 0}table{width:100%;border-collapse:collapse;font-size:14px;line-height:1.63}
th,td{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top;text-align:left}th{background:#e8f0eb;font-size:13px;color:#255a50}
td:first-child{font-weight:550;min-width:118px}td:nth-child(2){min-width:94px}tr:last-child td{border-bottom:none}tbody tr:nth-child(even){background:#f7f8f4}
.photos,.sheets{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}
.sheets{grid-template-columns:repeat(3,1fr);margin:0 0 25px}.sheet,.pic{display:flex;flex-flow:column;text-decoration:none;color:var(--ink);overflow:hidden;border-radius:10px;background:white;border:1px solid var(--line)}
.pic img,.sheet img{width:100%;display:block;margin:auto}.pic span,.sheet span{padding:10px 14px;font-size:13px;font-weight:610}.sheet span{font-size:12px;line-height:1.55;padding:8px}
.pic:hover,.sheet:hover{border-color:var(--deep)}.pic:last-child{grid-column:1/-1}
footer{padding:42px 0;color:var(--weak);font-size:13px}footer a{float:right}
@media(max-width:920px){.layout{grid-template-columns:1fr}nav{position:static;display:flex;flex-wrap:wrap;gap:2px 14px}nav code{display:none}.hero{grid-template-columns:1fr}.poster{order:-1}a.poster img{min-height:0;height:auto}.facts{gap:14px;grid-template-columns:1fr 1fr}.facts b{font-size:17px}}
@media(max-width:640px){.shell code{display:none}.sheets{grid-template-columns:repeat(2,1fr)}.photos{grid-template-columns:1fr}body{font-size:14px}.hero{border-radius:16px}nav a{font-size:12px}h2{font-size:20px}.layout{gap:20px}.facts b{font-size:16px}td,th{padding:9px;font-size:13px}}
@media print{body{background:white;font-size:10pt}header,nav,.actions,.sheets,.photos,footer,.poster,.facts,#gallery{display:none!important}.layout,.hero,main{display:block;width:auto}.hero,article{border:0;padding:0}.lead{padding:0}h2,h3{break-after:avoid;font-size:14pt}h2{margin:10px 0 4px;padding-top:15px}.scroll{overflow:visible}table,th,td{font-size:9pt}tr{break-inside:avoid}a{color:inherit;text-decoration:none}}
</style></head><body id="top">
<header><div class="shell"><a class="brand" href="#top">拾光 12L</a><code>SG12L &nbsp; / &nbsp; C + S &nbsp; / &nbsp; DIMENSIONS IN MM</code><a href="装配透视.html">打开三维模型 ↗</a></div></header>
<main><div class="hero"><div class="lead"><code>PROTOTYPE &nbsp; / &nbsp; 结构手册</code><h1>L 形键盘<br>打样与装配</h1>__INTRO__
<div class="actions"><a class="button" href="装配透视.html">旋转与拆解</a><a class="button light" href="MCAD/SG12L-projectR5-Assembly.step">C 整机 STEP</a><a class="button light" href="README.html">复建说明</a><a class="button light" href="预览/A5-单键首件试装.svg">先试一个键</a><a class="button light" href="原图对照.html">逐图对照</a><a class="button light" href="铭牌与描字纸.html">姓名与描字</a><a class="button light" href="打印试装核对.html">打印与天线</a><a class="button light" href="照片选件/选件说明.html">照片选件</a><a class="button light" href="#cost">用料与费用</a></div></div>
<a class="poster" href="预览/01-樱花粉·键帽与旋钮.png"><img src="预览/01-樱花粉·键帽与旋钮.png" alt="樱花粉版本装配渲染"></a></div>
<div class="facts"><div><small>桌面外形 / mm</small><b>134.30 × 102.40</b></div><div><small>输入件</small><b>12 键 + 4 按压旋钮</b></div><div><small>一台用量</small><b>29 个打印件</b></div><div><small>两版共用轴距</small><b>19.05 mm</b></div></div>
<div class="layout"><nav><code>INDEX &nbsp; / &nbsp; 目录</code>__NAV__</nav><article>__BODY____COST__
<h2 id="gallery">图纸与数字样机</h2><p>点开图纸查看细节。A1～A7 是编号，均为 A4 纸幅，按实际大小打印后用右下角 50 mm 校准线检查。</p>
<div class="sheets">__SHEETS__</div>__PHOTOS__</article></div>
<footer><a href="#top">回到顶部 ↑</a>拾光 12L &nbsp; / &nbsp; 依据照片重建 · 尺寸和配合需实物试装</footer></main></body></html>'''
    for key,value in dict(INTRO=intro,NAV=''.join(nav),BODY=body,COST=cost,SHEETS=sheets,PHOTOS=gallery).items():
        template=template.replace('__'+key+'__',value)
    for mdpath,capt in [(HERE/'README.md','机械 CAD 与复建'),(HERE/'照片选件/选件说明.md','照片选件'),(HERE/'打印试装核对.md','打印可行性与 H4'),(HERE/'分色排版/材料与打印费.md','材料与打印费')]:
        txt=htmltext(mdpath)
        css=template.split('</style>')[0].split('<style>')[1]
        base_href='../' if mdpath.parent!=HERE else './'
        head=f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><base href="{base_href}"><title>拾光 12L · {capt}</title><style>{css} main{{max-width:1050px}}article{{padding-top:28px;margin-bottom:32px}} h1{{font-size:30px}} pre{{overflow-x:auto;padding:1.05em;background:#f2f5f2;border:1px solid #dae4de;border-radius:12px;line-height:1.55}}</style></head>'
        body='<body><main><header class="row"><a href="装配说明.html" class="brand">拾光 12L · 装配手册</a><a href="原图对照.html">原图对照</a></header><article>'+txt+'</article></main></body></html>'
        subpage=head+body
        sub=Check();sub.feed(subpage)
        missing=[ref for ref in sub.links if not ref.startswith(('http:','https:','#','./','../')) and not (HERE/ref).exists()]
        print(capt,'links',len(sub.links),'missing',missing)
        mdpath.with_suffix('.html').write_text(subpage,encoding='utf8')
    parser=Check();parser.feed(template)
    assert len(set(parser.ids))==len(parser.ids)
    missing=[]
    for ref in parser.links:
        if ref.startswith('#'):assert ref[1:]in parser.ids,ref
        elif not ref.startswith(('http:','https:')) and not (HERE/ref).exists():
            missing.append(ref)
    print('Links',len(parser.links),'Sections',len(nav),'Missing',missing)
    (HERE/'装配说明.html').write_text(template,encoding='utf8')
if __name__=='__main__':run()
