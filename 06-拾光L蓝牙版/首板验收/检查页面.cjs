// Offline test. Node 24, jsdom 26.1.0. No OS input, real device or generated measurement files.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {JSDOM,VirtualConsole}=require('jsdom');
const file=n=>path.join(__dirname,n);
const read=n=>fs.readFileSync(file(n),'utf8');
const html=read('首板验收.html'), test=JSON.parse(read('VIA/Bench.layout.json'));
const base=JSON.parse(read('VIA/Factory.layout.json')), definition=JSON.parse(read('VIA/Shiguang-L12-VIA-V3.json'));
assert.equal(Number(definition.vendorId)*65536+Number(definition.productId),test.vendorProductId);
assert.equal(test.vendorProductId,base.vendorProductId);
assert.deepEqual(test.macros,Array(16).fill(''));
assert(!/(fetch\s*\(|XMLHttpRequest|localStorage|sessionStorage|WebSocket|\.key\b|console\.|https?:|navigator\.|document\.cookie|contenteditable)/i.test(html));
const error=[];
const vc=new VirtualConsole();vc.on('jsdomError',err=>error.push(err));
const dom=new JSDOM(html,{runScripts:'dangerously',virtualConsole:vc,pretendToBeVisual:true,beforeParse(w){w.HTMLElement.prototype.scrollIntoView=function(){w.lastScroll=this.id};w.confirm=()=>true}});
const w=dom.window, doc=w.document, $=id=>doc.getElementById(id);
const value=expr=>w.eval(expr), json=expr=>JSON.parse(JSON.stringify(value(expr)));
const key=(l,i)=>i<16?test.layers[l][i]:test.encoders[(i-16)>>1][l][i%2];
const code=(l,i)=>{const v=key(l,i).slice(3);return (/^[1-4]$/.test(v)?'Digit':'Key')+v};
const tap=(c)=>{send(c,'keydown');send(c,'keyup')};
function send(code,type,props={}){
 // Exercise the pure decision path with an in-memory mock event. The actual DOM separately checks synthetic rejection.
 w.sense({isTrusted:true,target:$('pad'),code,type,preventDefault(){},...props});
}
function select(id,i){$(id).selectedIndex=i;$(id).dispatchEvent(new w.Event('change'))}
assert.deepEqual(error,[]);
assert.equal(doc.querySelectorAll('.item').length,43);
assert.equal(new Set([...doc.querySelectorAll('[id]')].map(e=>e.id)).size,doc.querySelectorAll('[id]').length);
const initial=json('data');
assert.deepEqual(initial,json('blank()'));
assert(Object.values(initial.measurements).every(n=>n===null));
assert(Object.values(initial.tasks).every(item=>!item.state&&!item.note));
assert(Object.values(initial.lights).every(s=>!s));
assert.equal(value('active'),false);
assert.equal(Object.keys(initial.measurements).length,21);
assert.equal(initial.format,'SG12L-bench-2');
const ext=['hub','logic','in6','ports','low5','low6','configured','unconfigured'];
const old=structuredClone(initial);
old.format='SG12L-bench-1';delete old.legacy;
for(const k of ext)delete old.measurements[k];
const decoded=obj=>JSON.parse(JSON.stringify(w.decode(obj)));
assert.deepEqual(decoded(old),initial);
const oldTwo=structuredClone(initial);delete oldTwo.legacy;
oldTwo.measurements.time=9.4;oldTwo.tasks.G5.state='ok';
assert.deepEqual(decoded(oldTwo),{...oldTwo,legacy:null});
const revised=['A6','B3','C2','C3','C4','G5','G6'];
const previous=structuredClone(old);
for(const T of Object.values(previous.tasks))T.state='ok';
previous.tasks.G5.note='A'.repeat(300);previous.notes='B'.repeat(4000);
previous.lights.L1='fail';previous.actions.BLE[3][23]={state:'ok',method:'browser',count:30};
previous.measurements.h33=3.02;previous.measurements.time=9;previous.measurements.sleep=5;
const migrated=decoded(previous);
assert.equal(migrated.measurements.time,null);
assert.equal(migrated.legacy.from,old.format);assert.equal(migrated.legacy.time,9);
assert.deepEqual(Object.keys(migrated.legacy.states),revised);
for(const [id,task] of Object.entries(migrated.tasks)){
 assert.equal(task.state,revised.includes(id)?'':'ok');assert.equal(task.note,previous.tasks[id].note);
}
assert.deepEqual(migrated.lights,previous.lights);assert.deepEqual(migrated.actions,previous.actions);
assert.equal(migrated.notes,previous.notes);
for(const [id,n] of Object.entries(previous.measurements))if(id!=='time')assert.equal(migrated.measurements[id],n);
for(const k of ext)assert.equal(migrated.measurements[k],null);
assert.deepEqual(decoded(migrated),migrated);
const unusual=structuredClone(previous);
unusual.tasks.A6.state='skip';unusual.tasks.G5.state='fail';unusual.measurements.time=0;
for(const k of ext)unusual.measurements[k]=99;
const kept=decoded(unusual);
assert.equal(kept.tasks.A6.state,'skip');assert.equal(kept.tasks.G5.state,'fail');
assert.equal(kept.legacy.time,0);assert.equal(kept.measurements.time,null);
for(const k of ext)assert.equal(kept.measurements[k],null);
for(const fragment of [{from:'other'},{time:'9'},{states:{}},{states:{...kept.legacy.states,A6:'not-a-state'}}]){
 const bad=structuredClone(kept);Object.assign(bad.legacy,fragment);assert.throws(()=>w.decode(bad))
}
const onlyTime=structuredClone(old);onlyTime.measurements.time=210;
assert.equal(decoded(onlyTime).legacy.time,210);
assert.equal(decoded(onlyTime).measurements.time,null);
assert.equal($('migration').hidden,true);
assert.equal($('voltageAlert').hidden,true);
assert.match($('measurementCount').textContent,/0 \/ 21，未测 21，待复核 0/);
const instructions=$('stage6').textContent;
assert.match(instructions,/所有端口总线空闲为起点/);
assert.match(instructions,/末条指令后至少 1\.2 s/);
assert.match(instructions,/U3 启动后至少 2\.7 s/);
assert.match($('mtime').closest('tr').textContent,/所有端口总线空闲到进入挂起电流状态.*10 ms/);
assert.match($('moff').closest('tr').textContent,/放电完成/);
assert.match($('mon').closest('tr').textContent,/D4/);
assert.match($('mconfigured').closest('tr').textContent,/两下行空载.*连续 1 s/);
assert.match($('munconfigured').closest('tr').textContent,/主机未配置.*连续 1 s/);
$('step6').click();$('toReadings').click();assert.equal(value('stage'),2);assert.equal(w.lastScroll,'msleep');
$('step0').click();
console.log('PASS v1 migration archives 7 changed conclusions and prior timing, keeps notes/fail/skip and 12 comparable readings, blanks 8 additions and timing; v2 compatibility and malformed archive rejection');
console.log('PASS separate USB idle, U3 command and boot time bases, TYPE5 state and 1 s window instructions');
const incomplete=structuredClone(old);delete incomplete.measurements.v5;assert.throws(()=>w.decode(incomplete));
const missed=structuredClone(initial);delete missed.measurements.logic;assert.throws(()=>w.decode(missed));
assert.equal($('margin').className,'minor');
for(const [k,lo,hi] of [['v5',4.5,5.25],['hub',4.5,5.25],['h33',3.15,3.50],['logic',4.5,5.5],['port',4.5,5.5],['in6',4.5,5.5],['low5',4.5,5.25],['low6',4.5,5.5],['v33',3,3.6],['low',3,3.6],['time',0,10],['ports',0,100],['pre',0,100],['idle',0,500],['peak',0,500],['configured',0,7.5],['unconfigured',0,2.5],['vbus',4.5,5.25],['off',0,0.8],['on',4.5,5.25],['sleep',0,7.5]]){
 const el=$('m'+k);
 for(const [reading,flag]of [[lo-0.01,true],[lo,false],[hi,false],[hi+0.01,true],['',false]]){
  el.value=String(reading);el.dispatchEvent(new w.Event('input'));
  assert.equal($('margin').className,flag?'notice':'minor',k+' '+reading);
  assert.equal(value('data').measurements[k],reading===''?null:reading);
  assert.equal(el.classList.contains('fail'),flag);
  assert.equal(el.getAttribute('aria-invalid'),String(flag));
  assert.equal($('voltageAlert').hidden,!flag);
  assert.equal($('voltageAlert').textContent,flag?$('margin').textContent:'');
  assert($('measurementCount').textContent.includes('待复核 '+Number(flag)));
  assert($('summary').textContent.includes($('measurementCount').textContent));
  if(flag){
   assert($('summary').textContent.includes($('margin').textContent));
   assert.match($('margin').textContent,/瞬态不能判定 USB 合规/);
  }
 }
}
assert.deepEqual(json('data'),initial);
console.log('PASS 21 range prompts (17 existing and 4 conditional) at 105 boundary and blank cases, clearing, counts and rejection of incomplete records');
console.log('PASS 43 manual checks, 21 empty readings, 24 manual light checks, no network or persistent storage API');
$('step4').click();$('begin').click();
assert(!value('active'));
select('tE2',1);
$('begin').click();assert(value('active'));assert.equal(doc.activeElement,$('pad'));
for(const type of ['keydown','keyup'])$('pad').dispatchEvent(new w.KeyboardEvent(type,{code:'Digit1',bubbles:true}));
assert.equal(value('activeBank()[0].state'),'');
send('Digit1','keydown',{repeat:true});
send('Digit1','keyup');
assert.equal(value('activeBank()[0].state'),'');
tap('Digit2');assert(!value('active'));
$('begin').click();tap('Escape');assert(!value('active'));
$('begin').click();$('manual').focus();assert(!value('active'));
tap('Digit1');assert.equal(value('activeBank()[0].state'),'');
$('begin').click();w.dispatchEvent(new w.Event('blur'));assert(!value('active'));
$('begin').click();send('Digit1','keydown',{ctrlKey:true});assert(!value('active'));
$('begin').click();send('Digit1','keydown');assert.equal(value('activeBank()[0].state'),'');
$('stop').click();send('Digit1','keyup');assert.equal(value('activeBank()[0].state'),'');
console.log('PASS loading required, wrong layer, repeat, untrusted event, Escape, focus loss, modifier, missing release');
for(let b=0;b<2;b++){
 select('route',b);
 for(let l=0;l<4;l++){
  select('layer',l);$('begin').click();
  const expected=Array.from({length:24},(_,i)=>code(l,i));
  assert.equal(new Set(expected).size,24);
  assert.deepEqual(json('Array.from({length:24},(_,i)=>codeOf(l,i))'),expected);
  for(let i of json('order')){
    assert(value('active'));assert.equal(value('index'),i);
    if(i===4){tap(code(l,6));assert(!value('activeBank()[4].state'))}
    tap(code(l,i));
  }
  assert(!value('active'));
  assert(json('activeBank()').every(x=>x.state==='ok'&&x.count===1&&x.method==='browser'));
 }
}
console.log('PASS both transports x 4 layers x 24 actions verify against actual Bench JSON, including encoder order and wrong-slot rejection');
$('slot16').click();$('undo').click();select('amount',1);$('begin').click();tap(code(3,0));
for(let i=0;i<29;i++)tap(code(3,16));
assert.equal(value('activeBank()[16].state'),'');assert.equal(value('partial'),29);
tap(code(3,16));assert.equal(value('activeBank()[16].count'),30);assert(!value('active'));
$('bad').click();assert.equal(value('activeBank()[16].state'),'fail');
$('manual').click();assert.equal(value('activeBank()[16].method'),'manual');assert.equal(value('activeBank()[16].count'),null);
let timer=null;const oldSet=w.setTimeout;w.setTimeout=(cb,ms)=>{if(ms===60000)timer=cb;return 1};
$('begin').click();assert(timer&&value('active'));timer();assert(!value('active'));w.setTimeout=oldSet;
$('begin').click();Object.defineProperty(doc,'hidden',{value:true,configurable:true});doc.dispatchEvent(new w.Event('visibilitychange'));
assert(!value('active'));Object.defineProperty(doc,'hidden',{value:false,configurable:true});
console.log('PASS independent 30-detent confirmation, manual override, timeout and hidden-page stop');
$('mv33').value='2.75';$('mv33').dispatchEvent(new w.Event('input'));assert($('margin').textContent.includes('V33'));w.dispatchEvent(new w.Event('beforeprint'));assert($('paper').textContent.includes('V33 超出 U3 工作范围'));
$('notes').value='<b>test</b>';$('notes').dispatchEvent(new w.Event('input'));
assert.deepEqual(json('decode(data)'),json('data'));
assert.throws(()=>w.decode(base));
const bad=json('data');bad.actions.USB[0][0].count=360;assert.throws(()=>w.decode(bad));
assert(!JSON.stringify(json('data')).match(/Digit[0-9]|Key[A-W]|KC_/));
w.dispatchEvent(new w.Event('beforeprint'));assert(!$('paper').querySelector('b'));assert($('paper').textContent.includes('<b>test</b>'));
$('reset').click();assert.deepEqual(json('data'),initial);
assert.deepEqual(error,[]);
console.log('PASS manual voltage warning, readback validation, text-only printing, no raw key data, full reset');
(async()=>{
 let saved='',download='',revoked='';
 const svg=/data:image\/svg\+xml;base64,([a-zA-Z0-9+/=]+)/.exec(html)[1];
 assert.equal(Buffer.from(svg,'base64').toString('utf8'),read('实物测点.svg'));
 w.Blob=class{constructor(parts,o){saved=parts[0];assert.equal(o.type,'application/json')}};
 w.URL.createObjectURL=()=>'blob:local-test';
 w.URL.revokeObjectURL=s=>revoked=s;
 w.HTMLAnchorElement.prototype.click=function(){download=this.download;assert.equal(this.href,'blob:local-test')};
 w.setTimeout=(fn,ms)=>{if(ms===6000)fn();return 1};
 $('notes').value='仅内存验证';$('notes').dispatchEvent(new w.Event('input'));
 $('download').click();assert.deepEqual(JSON.parse(saved),json('data'));
 assert(download.endsWith('.json'));assert.equal(revoked,'blob:local-test');
 $('reset').click();assert.deepEqual(json('data'),initial);
 Object.defineProperty($('file'),'files',{value:[{size:saved.length,text:async()=>saved}]});
 await $('file').onchange();assert.deepEqual(json('data'),JSON.parse(saved));
 assert.equal($('notes').value,'仅内存验证');assert(!value('active'));
 assert.deepEqual(error,[]);
 console.log('PASS embedded probe diagram, local export and restore via in-memory file mocks');
 saved=JSON.stringify(previous);await $('file').onchange();
 assert.deepEqual(json('data'),migrated);assert.equal($('progress').textContent,'36 / 43');
 assert.equal($('mtime').value,'');assert.equal($('mh33').value,'3.02');assert.equal(w.lastScroll,'voltageAlert');
 assert.match($('measurementCount').textContent,/2 \/ 21，未测 19，待复核 1/);
 assert.match($('migration').textContent,/旧版计时 9 ms.*不能用于 10 ms/);
 for(let i=0;i<8;i++){
  $('step'+i).click();assert.equal(value('stage'),i);
  for(const name of ['voltageAlert','migration']){
   assert.equal($(name).closest('[hidden]'),null);
   assert.notEqual(w.getComputedStyle($(name)).display,'none');
   assert.notEqual(w.getComputedStyle($(name)).visibility,'hidden');
  }
  assert.match($('voltageAlert').textContent,/H33/);assert.equal(w.lastScroll,'voltageAlert');
 }
 assert.match($('summary').textContent,/H33/);
 w.dispatchEvent(new w.Event('beforeprint'));
 assert.match($('paper').textContent,/H33 和 Hub/);assert.match($('paper').textContent,/旧版计时 9 ms/);
 assert.match($('paper').textContent,/进入挂起　未测.*所有端口总线空闲/);
 $('step2').click();
 const changeReading=(id,n)=>{$('m'+id).value=String(n);$('m'+id).dispatchEvent(new w.Event('input'))};
 changeReading('time',10.01);assert.match($('measurementCount').textContent,/待复核 2/);
 changeReading('h33',3.3);assert.match($('voltageAlert').textContent,/挂起时间/);
 assert.doesNotMatch($('voltageAlert').textContent,/H33/);
 changeReading('time',10);assert($('voltageAlert').hidden);assert(!$('migration').hidden);
 $('step6').click();select('tG5',1);assert.equal($('progress').textContent,'37 / 43');
 $('download').click();const redone=JSON.parse(saved);
 assert.deepEqual(redone.legacy,migrated.legacy);
 assert.equal(redone.tasks.G5.state,'ok');assert.equal(redone.measurements.time,10);
 $('reset').click();assert.deepEqual(json('data'),initial);assert($('migration').hidden);
 await $('file').onchange();assert.deepEqual(json('data'),redone);
 assert.equal($('mtime').value,'10');assert.equal($('progress').textContent,'37 / 43');
 assert($('voltageAlert').hidden);assert.equal(w.lastScroll,'migration');
 saved=JSON.stringify({...redone,legacy:{}});await $('file').onchange();
 assert.deepEqual(json('data'),redone);assert.match($('store').textContent,/无法读取/);
 $('reset').click();assert($('migration').hidden);assert($('voltageAlert').hidden);
 assert.equal($('voltageAlert').textContent,'');assert.equal($('migration').textContent,'');
 assert.deepEqual(error,[]);
 console.log('PASS populated v1 file import, all 8 pages show alerts, summary and print warnings, 2 simultaneous warnings, retest and v2 round-trip, rejected import leaves state unchanged');
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>w.close());
