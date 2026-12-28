'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert'),path=require('node:path');
let html=fs.readFileSync(process.argv[2],'utf8');
function elem(){return {children:[],attr:{},append(...x){this.children.push(...x)},setAttribute(k,v){this.attr[k]=v},style:{},classList:{toggle(k,v){this[k]=v}},offsetLeft:48,value:'50'}}
const els=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(z=>[z[1],elem()]));
const document={getElementById:x=>els[x],createElement:elem,addEventListener:(k,f)=>document[k]=f},window={innerWidth:410};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document,window});
assert.equal(els.choice.children.length,11);
for(const [i,b] of els.choice.children.entries()){
 b.onclick(); assert(els.title.textContent.startsWith(('0'+i).slice(-2))); assert.equal(els.overlay.hidden,i!==3&&i!==4);
 for(const href of [els.orig.src,els.render.src,els.part.href])assert(fs.existsSync(path.resolve(path.dirname(process.argv[2]),href)),href);
 if(i===3||i===4){els.overlay.onclick();assert(els.stage.classList.over);els.fade.value=13;els.fade.oninput();assert.equal(els.right.style.opacity,.13);els.overlay.onclick();assert(!els.stage.classList.over)}
}
els.next.onclick(); assert(els.title.textContent.startsWith("00"));
document.keydown({key:'ArrowLeft'});assert(els.title.textContent.startsWith("10"));
document.keydown({key:'ArrowRight'});assert(els.title.textContent.startsWith("00"));
assert.equal(els.layerButtons.children.length,4);
for(const b of els.layerButtons.children){b.onclick();assert.equal(els.keys.innerHTML.split('class="key"').length,13);assert.equal(els.dials.innerHTML.split('<tr>').length,5)}
console.log('11 pairs + 33 link targets. Overlay opacity on 03/04. Four layers, 12 keys and four dials each. OK');
