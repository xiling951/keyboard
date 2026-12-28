/* Offline DOM/GL command checks. No screen, browser or network. */
const fs=require("node:fs"),vm=require("node:vm");
const page=fs.readFileSync(process.argv[2],"utf8"),objs={},noop=()=>{},els=Array.from(page.matchAll(/data-mode="(.*?)"/g),m=>({dataset:{mode:m[1]}}))
const context={buffers:0,draws:0,select:0};
const host=new Proxy({getShaderParameter:()=>1,getProgramParameter:()=>1,getUniformLocation:(p,name)=>name,bufferData:(g,b)=>{context.buffers++;if(!b.byteLength||b.byteLength%48)throw Error("Buffer");context.faces=b.byteLength/48},drawArrays:(m,k,n)=>{context.draws++;if(n/3!==context.faces)throw Error('Array length');},uniform3fv:(location,val)=>{if(Math.abs(Math.hypot(...val)-1)>1e-8)throw Error('Axis');},uniform2f:(l,x,y)=>{if(!Number.isFinite(x+y))throw Error('Not finite')},readPixels:(x,y,w,h,a,b,v)=>{v[0]=1;context.select++;}},{get:(o,k)=>o[k]||noop});
const mk=()=>({dataset:{},style:{},clientWidth:1200,clientHeight:760,addEventListener:noop,setPointerCapture:noop,getBoundingClientRect:()=>({left:0,top:0,width:1200,height:760}),getContext:()=>host,append:noop});
global.document={body:mk(),querySelectorAll:()=>els,createElement:mk,getElementById:(k)=>objs[k]??(objs[k]=mk())}; global.window={DecompressionStream,devicePixelRatio:1,addEventListener:noop};
for(const [,k,str]of page.matchAll(/<script id="(.*?)"[^>]*>([^]*?)<\/script>/g)){
 if(k!=="app"){document.getElementById(k).textContent=str;continue;}
 vm.runInThisContext(str+"\n;global.test={cache,check,change,orbit,load,paint,canvas,select,vs,fs};");
}
(async()=>{
 for(const v of ["C","S"]){
 await test.load(v);if(objs.status.textContent)throw Error(objs.status.textContent);
 for(const el of els){el.onclick(); test.orbit(.50,.12)}
 for(const cb of test.check){cb.checked=false;cb.onchange()}
 objs.all.onclick(); objs.pull.oninput({target:{value:63}}); objs.home.onclick();
 test.select({clientX:10,clientY:10});if(!objs.picked.textContent.includes("底板"))throw Error("pick failed");
 test.select({clientX:10,clientY:10});console.log(v,context,objs.size.innerHTML);
 }
 fs.writeFileSync("_work/sgl/mech/assembly.vert",test.vs);fs.writeFileSync("_work/sgl/mech/assembly.frag",test.fs);
})().catch(e=>{console.log(e);process.exitCode=1})
