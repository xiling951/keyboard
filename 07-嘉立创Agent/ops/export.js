// Manufacture data remains in the local QA area. Never opens a quoting or upload page.
const M=eda.pcb_ManufactureData;
const files={}, errors={};
const pack=async(name,work)=>{
  try {
    const f=await work(name);
    if(!f || !f.size || f.size>20000000)throw Error("Missing or oversized output");
    const b=new Uint8Array(await f.arrayBuffer());
    let content="";
    const chunk=3*8192;
    for(let i=0;i<b.length;i+=chunk)content+=btoa(String.fromCharCode(...b.subarray(i,i+chunk)));
    files[name]={size:b.length,mime:f.type,content};
  }catch(e){errors[name]=String(e).slice(0,320)}
};
await pack("Gerber.zip",n=>M.getGerberFile(n,false,"mm"));
await pack("IPC-D-356A.ipc",n=>M.getIpcD356AFile(n));
await pack("Netlist.net",n=>M.getNetlistFile(n));
await pack("Placement.tsv",n=>M.getPickAndPlaceFile(n,"csv","mm"));
await pack("BOM.tsv",n=>M.getBomFile(n,"csv"));
await pack("PcbInfo.txt",n=>M.getPcbInfoFile(n));
return {ok:!Object.keys(errors).length,files,errors};
