"""Print locally generated, static drawings with Windows' Chinese fonts and verify the PDF."""
import os,sys,re,json,html,zipfile,shutil,tempfile,subprocess
from pathlib import Path
from review import case,need
from snapshot import digest
from native import TMP
def browser():
    paths=[Path(os.environ.get('PROGRAMFILES',r'C:\Program Files'))/'Google/Chrome/Application/chrome.exe',
           Path(os.environ.get('PROGRAMFILES(X86)',r'C:\Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe']
    return next((str(p)for p in paths if p.is_file()),shutil.which('chromium')or shutil.which('google-chrome'))
def pdf(source,output):
    exe=browser()
    if not exe:raise FileNotFoundError('Local Chromium PDF renderer')
    sandbox=TMP/'print-profiles';sandbox.mkdir(parents=True,exist_ok=True)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=sandbox,ignore_cleanup_errors=True)as space:
        dest=Path(space)/'out.pdf'
        cmd=[exe,'--headless','--no-first-run','--no-default-browser-check','--disable-extensions','--disable-background-networking','--disable-sync','--disable-gpu','--no-pdf-header-footer','--user-data-dir='+space,'--print-to-pdf='+str(dest),source.resolve().as_uri()]
        client=subprocess.run(cmd,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,timeout=150)
        if not dest.is_file() or client.returncode:raise RuntimeError(client.stderr.decode('utf8',errors='replace')[-360:])
        shutil.copyfile(dest,output)
def schematic(n):
    import pymupdf as mp
    v,work,design=case(n);q=work/'reopen'
    bundle=q/'export/Schematic.zip'
    need(digest(bundle)==json.loads((q/'sheets.json').read_text(encoding='utf8'))['files'][bundle.name]['sha256'],'Source changed')
    output=design/(n+'-原理图.pdf')
    proof=q/'pages';proof.mkdir(exist_ok=True)
    style="""@page{size:A3 landscape;margin:0}
    html,body{margin:0;background:white}
    section{width:420mm;height:296.9mm;display:flex;align-items:center;justify-content:center;break-after:page}
    section:last-child{break-after:auto}
    section svg{display:block;width:406mm;height:auto}
    svg g[id$="_gridBg"]{display:none!important}
    svg text,svg tspan{font-family:Arial,"Microsoft YaHei","Noto Sans CJK SC",sans-serif!important}
    @media screen{body{background:#e3e6eb}section{margin:6px auto;background:white}}"""
    doc=['<!doctype html><html lang=zh-CN><meta charset=utf-8><title>'+n+' · 嘉立创原理图</title><style>'+style+'</style><body>']
    with zipfile.ZipFile(bundle)as zp:
        files=sorted(k for k in zp.namelist()if k.endswith('.svg'))
        need(len(files)==8,'Missing sheets')
        for no,name in enumerate(files,1):
            raw=zp.read(name).decode('utf8')
            need(raw.startswith('<svg ') and not re.search(r'<(?:script|foreignObject|iframe)|\bon[a-z]+\s*=|href="(?:http|file)',raw,re.I),'Only static project drawings are accepted')
            # Each native SVG uses identical grid definition names. Scope the patterns per sheet.
            ids=set(re.findall(r' id="([^"]+)"',raw))
            def prefix(match):
                obj=match.group(2);return match.group(1)+('s'+str(no)+'_' if obj in ids else '')+obj
            raw=re.sub(r'( id="|url\(#|href="#)([a-zA-Z0-9_-]+)',prefix,raw)
            doc+=['<section>',raw,'</section>']
    doc+=['</body></html>']
    src=proof/'sheets.html';src.write_text('\n'.join(doc),encoding='utf8')
    pdf(src,output)
    titles=['主控与扫描接口','主机入口','输入保护','下行','蓝牙','矩阵','旋钮','灯']
    result=[]
    with mp.open(output)as paper:
        need(len(paper)==8,'Unexpected PDF page count')
        for i,pg in enumerate(paper):
            t=pg.get_text('text');plain=re.sub(r'\s+','',t)
            record=dict(page=i+1,characters=len(plain),title=plain[:48],cjk_count=len(re.findall(r'[\u4e00-\u9fff]',plain)))
            result.append(record)
            need(record['cjk_count']>=12 and 'SG12L' in plain and '�'not in plain,'Missing CJK in print '+str(record))
            need(abs(pg.rect.width*25.4/72-420)<1 and abs(pg.rect.height*25.4/72-297)<1,'Unexpected paper size')
            pg.get_pixmap(matrix=mp.Matrix(1.2,1.2),alpha=False).save(str(proof/('%02d.png'%(i+1))))
    (q/'print.json').write_text(json.dumps(dict(file=output.name,sha256=digest(output),source=digest(bundle),sheets=result),ensure_ascii=False,indent=2),encoding='utf8')
    return result
if __name__=='__main__':print([r['title'][:18]for r in schematic(sys.argv[1])])
