const pg=await eda.dmt_Schematic.getAllSchematicPagesInfo();
if (pg.length!==p.pageIds.length||pg.some(v=>!p.pageIds.includes(v.uuid)))throw Error("Missing schematic pages");
for(const sheet of pg.slice(0,1)){
  const tab=await ed.openDocument(sheet.uuid);
  if(!await ed.waitForDocumentReady(tab,40000))throw Error("Schematic not ready");
}
const barrier=await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:40000});
if(!barrier.ok)throw Error("Unstable sheets");
const files={}, errors={};
const pack=async(name,work)=>{
  try {
    const f=await Promise.race([work(name),new Promise((_,reject)=>setTimeout(()=>reject(Error("SVG timeout")),72000))]);
    if(!f || !f.size || f.size>20000000)throw Error("Missing or oversized output");
    const b=new Uint8Array(await f.arrayBuffer());
    let content="";
    const chunk=3*8192;
    for(let i=0;i<b.length;i+=chunk)content+=btoa(String.fromCharCode(...b.subarray(i,i+chunk)));
    files[name]={size:b.length,mime:f.type,content};
  }catch(e){errors[name]=String(e).slice(0,320)}
};
await pack("Schematic.zip",n=>eda.sch_ManufactureData.getSvgFile(n));
return {ok:!Object.keys(errors).length,files,errors};
