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
await pack("Editable.epro2",n=>eda.sys_FileManager.getProjectFile("Editable",undefined,"epro2"));
return {ok:!Object.keys(errors).length,files,errors};
