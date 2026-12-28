const fs=require('fs'),vm=require('vm'),assert=require('assert');
const page=fs.readFileSync('06-拾光L蓝牙版/采购/采购清单.html','utf8'),matrix=page.split('<script id="matrix" type="application/json">')[1].split('</script>')[0];
const ids=[...page.matchAll(/ id="(\w+)"/g)].map(m=>m[1]),els=Object.fromEntries(ids.map(name=>[name,{textContent:'',value:'',checked:false,style:{},innerHTML:'',addEventListener:(ev,cb)=>{els[name][ev]=cb},setAttribute:(k,v)=>{els[name][k]=v},classList:{toggle:()=>{}},click:()=>{}}]));
els.matrix.textContent=matrix;els.basis.value='target';
const document={getElementById:id=>els[id],querySelectorAll:s=>els.body.innerHTML.match(/<tr /g)||[],createElement:(tag)=>({click(){}})};
let ctx=vm.createContext({document,assert,console});const script=page.split('<script>')[1].split('</script>')[0];
vm.runInContext(script,ctx);
vm.runInContext(String.raw`
for(const version of ['C','S']){
 ver=version; refresh();const all=active();
 console.log('rows',ver,all.length,$('shown').textContent);
 assert($('body').innerHTML.includes('STM32F072CBT6'));
 for(const key0 of ['new','shared','target','plain','merge','borrow','full']){
  $('basis').value=key0;refresh();
  const est=all.reduce((a,r)=>a+basis(r,key0).amount,0);
  assert.strictEqual($('money').textContent,cash(est));
  assert.strictEqual($('badge').textContent,'估计合计 · 待逐项确认');
  console.log(ver,key0,cash(est))
 }
 const r=all.find(r=>r.编号==='B12');
 for(const [entry,ok] of [
  [{a:'0',q:'4',ok:true,z:''},false],[{a:'0',q:'4',ok:true,z:'赠送'},true],
  [{a:'1.345',q:'4',ok:true,z:''},false],[{a:'27.20',q:'3',ok:true,z:''},false],
  [{a:'27.20',q:'4',ok:true,z:''},true],[{a:'-5',q:'4',ok:true,z:''},false]])assert.strictEqual(audit(r,entry,'target').ready,ok);
 for(const item of all){state[ver][item.编号]={a:'0',q:item.单台用量,ok:true,z:'模拟'}};
 state[ver]['P01'].a='200.00';refresh();assert.strictEqual($('badge').textContent,'录入齐全 · 在参考额内');
 state[ver]['P01'].a='200.01';refresh();assert.strictEqual($('badge').textContent,'录入齐全 · 高于参考额');
 $('find').value='C81720';refresh();assert.strictEqual(document.querySelectorAll('').length,1);$('find').value='';
}
console.log('JS pass')
`,ctx);
