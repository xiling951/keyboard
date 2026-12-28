/* Run with Node.js 18+. The serial port and all DOM elements are synthetic. */
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const dir=path.resolve(__dirname,".."),text=fs.readFileSync(path.join(dir,"拾光改键台.html"),"utf8");
const source=[...text.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).join("\n");
class Elem {
  constructor(tag,value){this.tag=tag;this.children=[];this.value=value;this.textContent="";}
  append(...items){this.children.push(...items);}
  add(v){this.append(v);}
  replaceChildren(...items){this.children=items;}
}
const elements={};for(const m of text.matchAll(/id="([^"]+)"/g))elements[m[1]]=new Elem("stub");
const document={getElementById:id=>elements[id],createElement:t=>new Elem(t)};
let data,testing=false,resolveRead=null,signals=null;
function answer(s){
 const b=new TextEncoder().encode(s+"\r\n");
 resolveRead({done:false,value:b});
}
const port={
 open:async()=>{},setSignals:async s=>signals=s,close:async()=>{},
 readable:{getReader(){return {read:()=>new Promise(r=>resolveRead=r),releaseLock(){},cancel:async()=>resolveRead({done:true})};}},
 writable:{getWriter(){return {releaseLock(){},write:async buf=>{
  const s=new TextDecoder().decode(buf).trim();
  if(s==="HELLO")answer("SG01 518");
  else if(s==="GET")answer("DATA "+data);
  else if(s.startsWith("PUT ")){data=s.slice(4);answer("OK saved");}
  else if(s.startsWith("TEST ")){testing=s.endsWith("1");answer("OK mode");}
  else if(s==="STATUS")answer("STATE USB READY 0 MATRIX_OK LIVE");
  else throw Error("unexpected serial input");
 }};}}
};
const sandbox={document,window:{addEventListener(){}},navigator:{serial:{requestPort:async()=>port}},
  TextEncoder,TextDecoder,setTimeout,clearTimeout,Option:Elem,confirm:()=>true,console};
const context=vm.createContext(sandbox),run=s=>vm.runInContext(s,context);
run(source);
const initial=run("pack(factory())");
assert.equal(initial.length,1036);
assert.equal(initial.slice(0,8),"53473031");
assert.equal(run("pack(unpack(pack(factory())))"),initial);
assert.equal(run("label(cfg.keys[0][15])"),"Ctrl+Alt+J");
assert.equal(run("label(cfg.keys[0][6])"),"Ctrl+C");
assert.equal(elements.keys.children.length,12);
assert.equal(elements.encoders.children.length,4);
assert.equal(elements.steps.children.length,8);
assert.equal(elements.palette.children.length,20);
assert.equal(elements.layers.children.length,4);
assert.equal(elements.divisors.children.length,4);
assert.equal(run("cfg.macros.length"),16);
for(const mod of ["p.macros[0][0]=0x3000","p.keys[0][2]=0x7000","p.step[0]=3",
 "p.effect=4","p.rgb[0]='#fff'","p.level=17","p.keys.pop()","p.type='SG02'"]){
 assert.throws(()=>run("(()=>{const p=factory();"+mod+";pack(p);})()"));
}
assert.throws(()=>run("unpack('0000')"));
assert.equal(run("(()=>{let p=factory();p.step=[-4,1,-2,4];p.keys[2][18]=0x300f;p.macros[15][7]=0x10ea;p.rgb[4]='#abcdef';return JSON.stringify(p)===JSON.stringify(unpack(pack(p)));})()"),true);
console.log("PASS - initial UI, defaults, 518-byte binary round trip, input range checks");
(async()=>{
 data=initial;
 await elements.connect.onclick();
 assert.equal(run("online"),true);
 assert.equal(signals.dataTerminalReady&&signals.requestToSend,true);
 await elements.read.onclick();
 assert.equal(run("dirty"),false);
 elements.keys.children[1].onclick();
 assert.equal(run("slot"),5);
 const editor=elements.action.children[0].children[0];
 editor.value="65";editor.onchange();
 assert.equal(run("cfg.keys[0][5]"),0x141);
 await elements.write.onclick();
 assert.equal(data,run("pack(cfg)"));
 assert.equal(run("dirty"),false);
 assert.match(elements.status.textContent,/518/);
 await elements.query.onclick();
 assert.match(elements.testlog.textContent,/矩阵在线/);
 await elements.test.onclick();assert.equal(testing,true);
 run("receive('KEY 3 21')");
 assert.equal(run("slot"),21);assert.equal(run("page"),3);
 await elements.connect.onclick();assert.equal(testing,false);assert.equal(run("online"),false);
 console.log("PASS - emulated Web Serial HELLO, GET, PUT+GET, STATUS, TEST and disconnect");
 if(process.argv[2])fs.writeFileSync(process.argv[2],JSON.stringify(run("factory()"),null,2)+"\n");
})().catch(e=>{console.error(e);process.exitCode=1;});
