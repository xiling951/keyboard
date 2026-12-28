"""Browser smoke tests of the project's own offline HTML. Only temporary copies get test code."""
from pathlib import Path
import tempfile,os,sys,json,html,re,subprocess,base64,shutil,hashlib
from printdocs import browser
from native import TMP
from review import ROOT,load,need
HUB=r"""
const exp=EXPECTED;
const get=t=>document.querySelector(t);
function eq(a,b,k){if(a!==b)throw Error(k+' '+a+' vs '+b)}
function press(s){const b=get(s);if(!b||b.hidden)throw Error('Missing control '+s);b.click()}
function widthcheck(){
 let w=document.documentElement.scrollWidth;
 if(w>innerWidth+1)throw Error('Width '+w+' over '+innerWidth+' '+[...document.querySelectorAll('*')].filter(el=>el.getBoundingClientRect().right>innerWidth+1).slice(0,4).map(el=>el.tagName+'#'+el.id+'.'+el.className).join(' '))
}
function run(){
 eq(Object.keys(MODELS).length,4,'variants');
 let links=0,prices=0;
 for(const [model,settings] of Object.entries(exp)){
   press('[data-model="'+model+'"]');
   for(const [color,quotes] of Object.entries(settings)){
     press('[data-color="'+color+'"]');
     eq(byId('lowPrice').innerText,quotes.low,'low');eq(byId('allPrice').innerText,quotes.all,'all');eq(byId('boardPrice').innerText,quotes.pcb,'board');
     eq(byId('hash').textContent,quotes.sha,'digest');prices++;
     for(const el of nodes('a[data-file]')){
        const path=MODELS[model].links[el.dataset.file];
        if(!path){eq(el.hasAttribute('href'),false,'hidden');eq(el.hidden,true,'missing layer');continue}
        eq(el.getAttribute('href'),path,'target');links++;
     }
     for(const el of nodes('a.open-budget'))eq(el.getAttribute('href'),'采购/采购清单.html#'+model[0],'purchase');
     eq(nodes('a.open-budget').length,2,'budget link count');
     eq(byId('wireS').hidden,model[0]==='C','wire help');
     for(let i=0;i<5;i++){
       press('#views [data-i="'+i+'"]');
       eq(byId('photoLink').href,byId('photo').src,'photo');
       if(i===3)eq(decodeURI(byId('photo').src).includes(model[0]+'版·拆解.png'),true,'exploded view');
     }
     last=quotes.sha;verdict();eq(byId('integrity').className,'good','valid');
     last=MODELS[model==='S4'?'C2':'S4'].sha;verdict();eq(byId('integrity').className,'bad','variant');eq(byId('integrity').textContent.includes('选错版本'),true,'wrong variant');
     last='f'.repeat(64);verdict();eq(byId('integrity').textContent.includes('不匹配'),true,'unknown');last='';verdict();
     for(const detail of nodes('details'))detail.open=true;widthcheck();
   }
 }
 select('C2','白');view(0);for(const d of nodes('details'))d.open=false;
 return {links,prices,viewport:innerWidth,crypto:!!(globalThis.crypto&&crypto.subtle)};
}
"""
SHOP=r"""
const field=(id,k)=>document.querySelector('tr[data-id="'+id+'"] input[data-k="'+k+'"]');
function eq(a,b,k){if(a!==b)throw Error(k+' '+a+' vs '+b)}
function run(){
 eq($('money').textContent,'¥525.33','merged');
 $('basis').value='plain';$('basis').dispatchEvent(new Event('input'));
 eq($('money').textContent,'¥352.88','plain C');
 const sub=(k,v)=>{let t=field('B13',k);if(k==='ok')t.click();else {t.value=v;t.dispatchEvent(new Event('input',{bubbles:true}))}};
 for(let v of ['S','C']){
   $('pick'+v).click();
   eq($('body').children.length,v==='S'?64:63,'rows');
   const m=$('money').textContent;
   eq(m,v==='S'?'¥325.56':'¥352.88','plain');
   sub('q','11');sub('a','3.61');sub('ok');eq(field('B13','ok').checked,false,'too few');eq($('money').textContent,m,'unconfirmed');
   sub('q','12');sub('a','0');sub('z',' ');sub('ok');eq(field('B13','ok').checked,false,'blank zero');
   sub('z','库存');sub('ok');eq(field('B13','ok').checked,true,'stock');
   eq($('money').textContent!==m,true,'cost change');
   sub('a','7.20');eq(field('B13','ok').checked,false,'changed');eq($('money').textContent,m,'undo');
   sub('ok');eq(field('B13','ok').checked,true,'ok');
   sub('a','');sub('q','');
   if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Shop page width '+document.documentElement.scrollWidth+' over '+innerWidth);
 }
 return {inputs:2,viewport:innerWidth};
}
"""
REAL=r"""
const payloads=PAYLOADS;
const field=byId('gerber'), output=byId('integrity');
const samples={};
for(const [m,s] of Object.entries(payloads)){
  const bytes=Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  samples[m]=new File([bytes],'Gerber.zip',{type:'application/zip'});
}
function dispatch(file){
 const dt=new DataTransfer();
 if(file)dt.items.add(file);
 field.files=dt.files;
 field.dispatchEvent(new Event('change',{bubbles:true}));
}
function expect(file,kind,substr=''){
 return new Promise((done,fail)=>{
   const watch=new MutationObserver(()=>{
      if(output.textContent.includes('比对中'))return;
      watch.disconnect();
      if(output.className!==kind||!output.textContent.includes(substr))fail(new Error(output.className+' '+output.textContent));
      else done();
   });
   watch.observe(output,{childList:true,subtree:true,attributes:true,characterData:true});
   dispatch(file);
 });
}
async function run(){
 let good=0,mix=0;
 for(const [key,file] of Object.entries(samples)){
    select(key,'白');
    await expect(file,'good');
    good++;
    select(key==='C2'?'S2':'C2','白');
    if(output.className!=='bad'||!output.textContent.includes('选错版本'))throw Error('wrong selection '+key);
    mix++;
 }
 await expect(new File(['fake'],'Gerber.zip'),'bad','不匹配');
 const junk=new File([new ArrayBuffer(33554433)],'other.zip');
 await expect(junk,'','超出');
 dispatch(samples.S4);await expect(samples.C2,'good');
 await expect(null,'','尚未选择');
 return {good,mix,corrupt:true,oversize:true,replaced:true,cleared:true,viewport:innerWidth};
}
"""
def real_input():
    data={}
    for order in load(ROOT/'下单参数.json')['试算']:
        v=order['版型'];n=order['原生工程'];key=v+('4' if n.endswith('G4') else '2')
        data[key]=base64.b64encode((ROOT/'制板'/v/n/'Gerber.zip').read_bytes()).decode('ascii')
    need(len(data)==4,'Gerber input set')
    probe(ROOT/'工程入口.html',REAL.replace('PAYLOADS',json.dumps(data)),780)
def config():
    out={}
    for order in load(ROOT/'下单参数.json')['试算']:
        v=order['版型'];n=order['原生工程']
        filename=ROOT/'制板'/v/n/'Gerber.zip'
        sha=hashlib.sha256(filename.read_bytes()).hexdigest()
        color=order['阻焊与丝印'][0];key=v+('4' if n.endswith('G4') else '2')
        obj={k:'¥%.2f'%order[cn]for k,cn in [('pcb','板费合计'),('low','小批目标'),('all','合单估算')]}
        out.setdefault(key,{})[color]=dict(obj,sha=sha)
    return out
def probe(source,js,width,keep=False):
    work=TMP/'print-profiles';work.mkdir(parents=True,exist_ok=True)
    raw=source.read_text(encoding='utf8')
    base='<base href="'+source.resolve().as_uri()+'">'
    raw=raw.replace('<head>','<head>'+base,1) if '<head>' in raw else raw.replace('<title>',base+'<title>',1)
    need(base in raw,'Base path')
    height=1080
    test='<script>(async()=>{try{'+js+'\nparent.document.getElementById("result").textContent=JSON.stringify({ok:true,data:await run()})}catch(e){parent.document.getElementById("result").textContent=JSON.stringify({ok:false,reason:e.message})}})()</script>'
    outer='<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#aaa}iframe{border:0}</style><pre hidden id="result"></pre><iframe width="'+str(width)+'" height="'+str(height)+'" srcdoc="'+html.escape(raw+test,quote=True)+'"></iframe>'
    with tempfile.TemporaryDirectory(dir=work,ignore_cleanup_errors=True) as td:
        page=Path(td)/'preview.html';page.write_text(outer,encoding='utf-8')
        args=[browser(),'--headless','--no-first-run','--no-default-browser-check','--disable-extensions','--disable-background-networking','--disable-sync','--disable-gpu','--hide-scrollbars','--virtual-time-budget=1200','--window-size='+str(max(width,520))+','+str(height),'--user-data-dir='+str(Path(td)/'profile'),'--dump-dom']
        if keep:args+=['--screenshot='+str(TMP/('qa-'+source.stem+'-'+str(width)+'.png'))]
        r=subprocess.run([*args,page.as_uri()],capture_output=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode:raise RuntimeError(r.stderr[-400:])
        m=re.search('<pre [^>]*id="result"[^>]*>([^<]+)</pre>',r.stdout.decode('utf8'))
        need(m is not None,'Test output missing for '+source.name)
        info=json.loads(html.unescape(m[1]))
        need(info['ok'],source.name+' '+str(width)+' '+str(info))
        need(info['data']['viewport']==width,'Iframe viewport')
        print(source.name,info['data'],flush=True)
if __name__=='__main__':
    if "--files" in sys.argv:
        real_input()
        if "--only-files" in sys.argv:sys.exit(0)
    widths=[int(z)for z in sys.argv[1:]if z.isdigit()]or[390,1440]
    for source,js in [(ROOT/'工程入口.html',HUB.replace('EXPECTED',json.dumps(config(),ensure_ascii=False))),(ROOT/'采购/采购清单.html',SHOP)]:
        for w in widths:probe(source,js,w,'--capture'in sys.argv)
