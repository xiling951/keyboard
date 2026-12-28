const pours=await eda.pcb_PrimitivePour.getAll();
if(pours.length!==p.copperLayers)throw Error("Copper region count "+pours.length);
const copperLayers=(await eda.pcb_Layer.getAllLayers()).filter(x=>x.type==="SIGNAL"&&x.layerStatus===1).map(x=>x.id).sort((a,b)=>a-b);
if(copperLayers.length!==p.copperLayers)throw Error("Copper stack "+copperLayers);
const result=await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
if(result===false)throw Error("Copper fill failed");
const saved=await eda.pcb_Document.save();
return {ok:!!saved,regions:pours.length,saved};
