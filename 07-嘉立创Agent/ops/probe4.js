// Only executed against a blank SG12L-placed scratch project.
if((await eda.pcb_PrimitiveLine.getAll()).some(v=>v.getState_Net())||(await eda.pcb_PrimitiveVia.getAll()).length)throw Error('Require a placement fixture');
const A=eda.pcb_Layer;
const copper=async()=> (await A.getAllLayers()).filter(x=>x.type==='SIGNAL' && x.layerStatus===1);
const before=await copper();
if(before.length!==2)throw Error("Expected a new fixture");
const result=await A.setTheNumberOfCopperLayers(4);
const after=await copper();
const saved=await eda.pcb_Document.save();
return {ok:!!saved&&after.length===4,result,after};
