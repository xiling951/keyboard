"""Regenerate SG12B offline assembly map. Python 3, standard library only."""
import csv,json,collections,hashlib
from pathlib import Path
here=Path(__file__).resolve().parent
def table(n):
    with (here/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def design(n):return json.loads((here/n).read_text(encoding='utf-8-sig'))
r=design('routing.json'); pcb=design('SG12B.json'); csvpins=table('SG12B-pad.csv')
cnt=collections.Counter
def sig(ref,id,net,x,y,layer,package):
    return ref,id,net,round(float(x),4),round(float(y),4),layer,package
parts={k:dict(r=k,name=v[0],x=round(v[1],4),y=round(v[2],4),side=int(v[3]),pins=[]) for k,v in r['footprints'].items() if not k.startswith('H')}
holes=[];actual=[]
for pin in r['pins']:
    ref=pin['ref'];x,y=round(pin['x'],4),round(pin['y'],4)
    lay={(0,1):'TH',(0,):'F',(1,):'B'}[tuple(pin['layers'])]
    actual.append(sig(ref,pin['id'],pin['net'],x,y,lay,r['footprints'][ref][0]))
    if not pin['id']:
        holes.append([x,y,pin['drill']])
        continue
    p=parts[ref]
    assert lay=='TH' or lay=='FB'[p['side']]
    p['pins'].append(dict(id=pin['id'],net=pin['net'],x=x,y=y,w=pin['w'],h=pin['h'],d=pin['drill'],rect=pin['rect']))
assert cnt(actual)==cnt(sig(*row.values()) for row in csvpins)
schematic=table('SG12B-SCH-nets.csv')
assert cnt((a[0],a[1],a[2],a[6]) for a in actual if a[1])==cnt((q['Ref'],q['Pin'],q['Net'],q['Package']) for q in schematic)
for q in schematic:parts[q['Ref']]['value']=q['Value']
board=[]
for whole in pcb['shape']:
    if not whole.startswith('LIB~'):continue
    items=[z.split('~') for z in whole.split('#@$')]
    ref=next(z[10] for z in items if z[:2]==['TEXT','P'])
    for z in items:
        if z[0]=='PAD':
            board.append(sig(ref,z[8],z[7],(float(z[2])-pcb['head']['x'])*.254,(float(z[3])-pcb['head']['y'])*.254,{'1':'F','2':'B','11':'TH'}[z[6]],items[0][3].split(chr(96))[1]))
assert cnt(board)==cnt(a for a in actual if a[1])
assert (len(parts),len(board),len(holes))==(82,257,66)
def key(p):return ('UERCLDK'.index(p['r'][0]),int(p['r'][1:]))
data=dict(parts=sorted(parts.values(),key=key),holes=holes,legend=r['legend'],vias=[[round(x,3),round(y,3)] for n,(x,y) in r['vias']])
print(len(board),len(holes),cnt(p['side'] for p in parts.values()))
html=r'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline'">
<title>拾光 · SG12B 装配查位</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f3eb;color:#183e36;font:14px/1.55 "Microsoft YaHei UI",sans-serif}
main{max-width:1170px;margin:auto;padding:18px 24px}header,.row,nav{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
header{padding:0 0 14px}h1,h2,p{margin:0}h1{font-size:23px}h1 span{font-size:12px;letter-spacing:2px;color:#658178}
article{display:grid;grid-template-columns:minmax(0,1fr) minmax(320px,370px);gap:17px;align-items:start}
section,aside{background:white;border:1px solid #d8e1d9;border-radius:17px;padding:16px;min-width:0}
button,input{font:inherit;color:inherit;background:#f0f4ef;border:1px solid transparent;border-radius:9px;padding:7px 12px}
button{cursor:pointer;font-weight:600}button:hover{border-color:#568579}button.on{background:#145848;color:white}
input{flex:1;min-width:0;background:white;border:1px solid #bdcfc6}small,.muted,footer{color:#58746b;font-size:12px}
#stage{margin:12px 0 10px;background:#e6eee7;border-radius:11px;overflow:auto;max-height:74vh;scrollbar-width:thin}
#stage svg{display:block;width:100%;height:auto;margin:auto;max-width:66vh}
#stage [data-r]{cursor:pointer}#stage [data-r]:hover text{fill:#ffda7e}svg text{font-family:Consolas,monospace;font-weight:700;paint-order:stroke;stroke-linejoin:round}
.row b{font-size:12px}#result{margin:10px 0 14px;display:grid;grid-template-columns:repeat(6,1fr);gap:4px;max-height:123px;overflow:auto;scrollbar-width:thin}
#result button{font:600 13px/1.25 Consolas,monospace;padding:7px 0}#result button.done:after{content:"✓";color:#2ca889}
#result button.on:after{color:white}#detail{border-top:1px solid #dce6df;padding-top:12px}
h2{font:700 28px/1.2 Consolas,monospace}.hint{font-size:13px;background:#fff4da;color:#76491c;border-radius:9px;padding:9px 12px;margin:10px 0}
#focus{display:block;background:#143f38;width:100%;height:150px;border-radius:11px}
#pins{margin-top:8px;max-height:204px;overflow:auto;scrollbar-width:thin}
table{width:100%;border-collapse:collapse;font:13px/1.45 Consolas,monospace}th,td{text-align:left;padding:5px;border-bottom:1px solid #e0e9e4}
th{position:sticky;top:0;background:#f5f8f5;font:12px sans-serif}td:nth-child(3),td:last-child,th:nth-child(3),th:last-child{text-align:right}
tr.sel{background:#fff0c7}tbody tr{cursor:pointer}tbody tr:hover{background:#e2f1ec}
footer{padding:12px 2px}progress{width:108px;height:9px;accent-color:#11785f}
@media(max-width:830px){article{grid-template-columns:1fr}main{padding:10px}section,aside{padding:11px}header{padding:4px 2px 10px}button{padding:7px 10px}#stage svg{max-width:80vh}#stage{max-height:88vh}}
@media print{body{background:white;print-color-adjust:exact;-webkit-print-color-adjust:exact}main{padding:0}article{display:block}nav,aside,header .row{display:none}#stage{max-height:none;overflow:visible}#stage svg{max-width:100%!important;width:100%!important}}
</style>
<main><header><h1>拾光 · 装配查位　<span>SG12B / REV B</span></h1><div class="row"><small id="count"></small><progress id="prog" max="82"></progress><button onclick="print()">打印当前面</button></div></header>
<article><section>
<nav><div><button id="topBtn" onclick="flip(0)">正面 · 30</button> <button id="backBtn" onclick="flip(1)">背面 · 52</button></div>
<div><button onclick="resize(1)">全板</button> <button onclick="resize(2)">2×</button> <button onclick="resize(4)">4×</button></div></nav>
<div id="stage"></div>
<div class="row"><b id="face"></b><small>橙色为 1 脚或 A 脚　青框为选中</small></div>
</section>
<aside><div class="row"><input id="q" type="search" aria-label="搜索器件" placeholder="位号、封装、数值或网络"><button id="next">下一件</button></div>
<div id="result"></div><div id="detail"></div>
</aside></article>
<footer>90 × 98 mm　·　82 件 / 257 焊盘　·　坐标始终以正面左上角为原点，向右、向下为正。背面沿竖轴翻转，横坐标在图中镜像。<br>点击位号查看放大图，点击引脚行定位焊盘。位号与橙色标记为辅助标注。按对应批次实物核对极性和针序，先试装再焊接。<span id="storage"></span></footer>
</main><script>
const DATA=__BOARD__, {parts,holes,legend,vias}=DATA, $=id=>document.getElementById(id);
const find=r=>parts.find(p=>p.r===r), X=(x,s)=>s?90-x:x;
let side=0,cur=find('U2'),zoom=1,idx=-1,done=new Set(),hits=parts;
const store='sg12b-assembly-__KEY__';
try{done=new Set(JSON.parse(localStorage.getItem(store)||'[]').filter(find));$('storage').textContent=' 进度仅在本浏览器本地保存。'}catch{$('storage').textContent=' 进度仅在本页有效。'}
const circle=(x,y,r,f)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+f+'"/>',
rect=(x,y,w,h,f,r=0,c='none',sw=.15)=>'<rect x="'+(x-w/2)+'" y="'+(y-h/2)+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+f+'" stroke="'+c+'" stroke-width="'+sw+'"/>',
label=(x,y,a,size,color='#f5f8ed',stroke=0)=>'<text text-anchor="middle" x="'+x+'" y="'+(y+size*.32)+'" fill="'+color+'" stroke="#103c32" stroke-width="'+stroke+'" font-size="'+size+'">'+a+'</text>';
function box(p,s){
 const xs=p.pins.flatMap(a=>[X(a.x,s)-a.w/2,X(a.x,s)+a.w/2]),ys=p.pins.flatMap(a=>[a.y-a.h/2,a.y+a.h/2]);
 let l=Math.min(...xs),r=Math.max(...xs),t=Math.min(...ys),b=Math.max(...ys);
 return [(l+r)/2,(t+b)/2,r-l,b-t]
}
function pads(p,s,detail=false){
 let h='';
 p.pins.forEach((a,i)=>{
 let x=X(a.x,s),y=a.y,c=idx===i&&cur===p?'#71faff':(a.id==='1'||a.id==='A')?'#ff8652':'#ffdb84';
 h+=a.rect?rect(x,y,a.w,a.h,c,.04):circle(x,y,a.w/2,c);
 if(a.d)h+=Array.isArray(a.d)?rect(x,y,...a.d,'#092620',a.d[0]/2):circle(x,y,a.d/2,'#092620');
 if(detail){
   if(a.d)h+=circle(x,y,a.w*.39,'#08231c');
   h+=label(x,y,a.id,Math.min(a.h*.73,a.w*(a.d ? .83 : 1.27)/a.id.length),a.d?'white':'#0a3029',0)
 }
 });return h
}
function position(p,s){
 let x=X(p.x,s), y=p.y,n=+p.r.slice(1);
 const t={R1:[63,4],R2:[63,6.4],R4:[29.8,11],R3:[41,16.2],C21:[50.6,2.6],C22:[39,5.8],C23:[9.7,6.8],U3:[41.6,11]};
 if(t[p.r])return t[p.r];
 if(p.r[0]==='K')return [x+.42,y-3.52];
 if(p.r[0]==='D')return [x+(n<=4 ? .96 : 0),y+(n<=4?-2.1:2.05)];
 if(p.r[0]==='C')return n<=16?[x+2.9,y]:[x,y-2.54];
 if(p.r[0]==='L')return [x,y+(n<=16?2.5:2.45)];
 return [x,y]
}
function board(){
 let h='<svg viewBox="-1 -1 92 100" xmlns="http://www.w3.org/2000/svg" font-family="monospace" font-weight="bold">'+rect(45,49,90,98,'#123e35',.35);
 for(let [s,a,b] of legend)if(s===side)h+='<path d="M'+X(a[0],s)+' '+a[1]+' L'+X(b[0],s)+' '+b[1]+'" stroke="#80ad98" stroke-width=".14"/>';
 for(let [x,y] of vias)h+=circle(X(x,side),y,.18,'#27584b');
 for(let [x,y,d] of holes)h+=circle(X(x,side),y,d/2,'#e6eee7');
 h+=label(side?18:72,10,'SG12B',3,'#85bda6')+label(side?18:72,13.3,side?'BACK':'FRONT',1.7,'#85bda6');
 h+=label(side?86:4,12,side?'USB &gt;':'&lt; USB',1.8,'#add2bf');
 for(let p of parts)if(p.side!==side&&p.pins[0].d)h+=pads(p,side);
 const active=parts.filter(p=>p.side===side).sort((a,b)=>(a===cur)-(b===cur));
 for(let p of active){
 let [x,y,w,b]=box(p,side),[tx,ty]=position(p,side),on=cur===p;
 h+='<g data-r="'+p.r+'"><title>'+p.r+' · '+p.name+'</title>';
 if(p.r==='U1'||p.r[0]==='E'||p.r[0]==='K'||p.r==='U2')h+=rect(x,y,w+.7,b+.7,'none',.36,'#5b9283',.1);
 if(on)h+=rect(x,y,w+1,b+1,'none',.4,'#61ffdf',.3);
 h+=rect(x,y,w+.45,b+.45,'none').replace('<rect ', '<rect pointer-events="'+(p.r==='U1'?'none':'all')+'" ')+pads(p,side);
 if(p.r[0]==='D')h+=rect(x+.57,y,.23,1.46,'#fff');
 let size=p.r[0]==='K'?1.74:(p.r[0]==='E'||['U1','U2'].includes(p.r)?2.15:1.61);
 h+=label(tx,ty,p.r,size,on?'#68ffe1':done.has(p.r)?'#8abea1':'#fffced');
 if(done.has(p.r))h+=circle(tx-size*p.r.length*.32-.34,ty,.26,'#64eabc');
 h+='</g>'
 }
 $('stage').innerHTML=h+'</svg>';
 $('topBtn').className=side?'':'on';$('backBtn').className=side?'on':'';
 $('face').textContent=side?'背面 · USB 在右　通孔件从正面插入':'正面 · USB 在左　先焊 C23 再装 U1';
 resize(zoom)
}
function resize(n){
 zoom=n;let el=$('stage'),svg=el.querySelector('svg');
 svg.style.maxWidth=n===1?'':'none';svg.style.width=n*100+'%';
 el.scrollLeft=svg.clientWidth*(X(cur.x,side)+1)/92-el.clientWidth/2;
 el.scrollTop=svg.clientHeight*(cur.y+1)/100-el.clientHeight/2
}
function flip(s){pick(s?'D1':'U2',true)}
function pick(r,clear=false){if(clear)$('q').value='';cur=find(r);side=cur.side;idx=-1;render()}
function explain(p){
 let n=+p.r.slice(1);
 return ({U1:'从正面装，USB 朝左。1 脚在左下，左上 10 脚接 V5。先装下方 C23，留足排针间隙。',U2:'正视左上为 1 脚，左排从上往下为 1 至 8。核对封装宽度与定位点。',U3:'三脚一侧朝左，左上为 1 脚。',E:'三脚排朝上，正面从左至右为 B、C、A。下排接按压开关，MP 为两个固定槽。',K:'轴座从背面焊。背视 1 脚在右下，2 脚在左上。先对准两个轴脚孔再固定。',D:'背视右端为 1 脚阴极，色环朝右，接 '+p.pins[0].net+'。左端 2 脚接开关。',L:'从安装面看，右下 1 脚为输出，左上 3 脚为输入。右上 2 脚接地，左下 4 脚接 V5。'+(n===20?'末灯输出悬空。':''),C:'按无极性陶瓷电容装配。'+(n===23?'位于开发板下方，先焊此件。':''),R:'电阻无极性。按标示阻值装配。'})[p.r[0]==='U'?p.r:p.r[0]]
}
'''
html+=r'''
function drawDetail(){
 let p=cur,[x,y,w,h]=box(p,side),a=Math.max(w,h)*.09;
 $('detail').innerHTML='<div class="row"><h2>'+p.r+'</h2><b>'+(side?'背面':'正面')+' · '+p.value+'</b><button id="tick" class="'+(done.has(p.r)?'on':'')+'">'+(done.has(p.r)?'✓ 已焊':'标记已焊')+'</button></div><p class="muted">'+p.name+'　·　'+(p.pins[0].d?'通孔':'贴片')+'</p><p class="hint">'+explain(p)+'</p><svg id="focus" viewBox="'+[x-w/2-a,y-h/2-a,w+2*a,h+2*a].join(' ')+'">'+pads(p,side,true)+'</svg><div id="pins"><table><thead><tr><th>引脚</th><th>网络</th><th>X / mm</th><th>Y / mm</th></tr></thead><tbody>'+p.pins.map((pin,i)=>'<tr data-i="'+i+'" class="'+(idx===i?'sel':'')+'"><td>'+pin.id+'</td><td>'+(pin.net||(pin.id==='MP'?'固定槽':'未接'))+'</td><td>'+pin.x.toFixed(3)+'</td><td>'+pin.y.toFixed(3)+'</td></tr>').join('')+'</tbody></table></div>';
 $('tick').onclick=()=>{if(done.has(p.r))done.delete(p.r);else done.add(p.r);try{localStorage.setItem(store,JSON.stringify([...done]))}catch{$('storage').textContent=' 进度仅在本页有效。'}render()};
 $('pins').onclick=e=>{let tr=e.target.closest('[data-i]');if(!tr)return;let t=$('pins').scrollTop;idx=idx===+tr.dataset.i?-1:+tr.dataset.i;drawDetail();board();$('pins').scrollTop=t};
}
function search(){
 let q=$('q').value.trim().toUpperCase();
 hits=parts.filter(p=>[p.r,p.value,p.name,...p.pins.map(a=>a.net)].some(k=>k.toUpperCase().includes(q)));
 hits.sort((a,b)=>Number(b.r===q)-Number(a.r===q));
 $('result').innerHTML=hits.map(p=>'<button class="'+(done.has(p.r)?'done ':'')+(p===cur?'on':'')+'" data-r="'+p.r+'" title="'+p.value+'">'+p.r+'</button>').join('')||'<small style="grid-column:1/-1">未找到匹配的位号、网络或数值</small>';
 let b=$('result').querySelector('.on');if(b)$('result').scrollTop=b.offsetTop-$('result').offsetTop-41
}
function render(){
 board();drawDetail();search();$('prog').value=done.size;$('count').textContent='已焊 '+done.size+' / 82'
}
for(let id of ['result','stage'])$(id).onclick=e=>{let el=e.target.closest('[data-r]');if(el)pick(el.dataset.r,id==='stage')};
$('q').oninput=()=>{search();let q=$('q').value.trim().toUpperCase();if(hits.length&&(hits[0].r===q||hits.length===1))pick(hits[0].r)};
$('q').onkeydown=e=>{if(e.key==='Enter'&&hits.length)pick(hits[0].r)};
$('next').onclick=()=>{let list=hits.length>1?hits:parts;pick(list[(list.indexOf(cur)+1)%list.length].r,list===parts)};
render();
</script></html>'''
for s in [0,1]:
    html=html.replace(('背面 · 52' if s else '正面 · 30'),('背面' if s else '正面')+' · '+str(sum(p['side']==s for p in parts.values())))
html=html.replace('__BOARD__',json.dumps(data,ensure_ascii=False,separators=(',',':'))).replace('__KEY__',hashlib.sha256((here/'SG12B.json').read_bytes()).hexdigest()[:12])
(here/'装配查位.html').write_text(html,encoding='utf-8')
