const comps=await eda.pcb_PrimitiveComponent.getAll();
const ids=[];
const pos=[];
const cp=c=>[c.getState_Designator(),c.getState_PrimitiveId(),c.getState_Layer(),c.getState_X(),c.getState_Y(),c.getState_Rotation(),c.getState_UniqueId()];
for(const c of comps){
 const r=c.getState_Designator();
 ids.push(cp(c));
 const ps=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
 if(!ps)continue; if(!Array.isArray(ps))return {r,type:typeof ps,fields:Object.keys(ps).slice(0,15)}; for(const p of ps)pos.push([r,p.getState_PadNumber(),p.getState_Net(),p.getState_X(),p.getState_Y(),p.getState_Layer(),p.getState_Rotation(),p.getState_Pad(),p.getState_Hole(),p.getState_HoleRotation()]);
}
const nets=await eda.pcb_Net.getAllNetsName();
const lineCount=(await eda.pcb_PrimitiveLine.getAllPrimitiveId()).length;
const viaCount=(await eda.pcb_PrimitiveVia.getAllPrimitiveId()).length;
const routes=(await eda.pcb_PrimitiveLine.getAll()).filter(t=>t.getState_Layer()===1||t.getState_Layer()===2);
const lineIds=routes.map(t=>t.getState_PrimitiveId());
const lines=routes.map(t=>[t.getState_Net(),t.getState_Layer(),t.getState_LineWidth(),t.getState_StartX(),t.getState_StartY(),t.getState_EndX(),t.getState_EndY()]);
const vias=(await eda.pcb_PrimitiveVia.getAll()).map(t=>[t.getState_Net(),t.getState_X(),t.getState_Y(),t.getState_Diameter(),t.getState_HoleDiameter()]);
const copperLayers=(await eda.pcb_Layer.getAllLayers()).filter(x=>x.type==="SIGNAL"&&x.layerStatus===1).map(x=>x.id).sort((a,b)=>a-b);
return {copperLayers,count:ids.length,padCount:pos.length,pos,ids,nets,lineCount,viaCount,lines,vias,lineIds};
