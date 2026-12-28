// Populate the approved signal, power and high speed nets, then mark the revision, in one native undo unit.
const L = eda.pcb_PrimitiveLine, T = eda.pcb_PrimitiveString, D = eda.pcb_Document;
const allowed = new Set(p.pending);
const old = (await L.getAll()).filter(l=>allowed.has(l.getState_Net()));
const marks = (await T.getAll()).filter(l=>l.getState_Text()===p.stamp.text);
const oldVias=await eda.pcb_PrimitiveVia.getAll();
if (old.length && marks.length===1 && (!p.vias.length || p.vias.length===oldVias.length)) return {ok:true,existing:old.length,changed:false};
if (old.length || marks.length || (p.vias.length && oldVias.length)) throw Error("Partial manually changed state. Generate a new revision.");
if (!p.lines.length || p.lines.some(row=>!allowed.has(row[0]) || row.length!==7 || !row.slice(1).every(Number.isFinite)))
  throw Error("Unapproved high-speed batch");
const mil=x=>Math.round(x/.0254*1e5)/1e5;
if(p.vias.some(row=>!allowed.has(row[0]) || row.length!==5 || !row.slice(1).every(Number.isFinite))) throw Error("Unapproved via");
const group=await D.beginCommandGroup("SG12L route nets + mark revision");
if(!group || !group.groupId)throw Error("Cannot group changes");
let made=0;
try {
  for(const [n,x,y,o,h] of p.vias) {
    const v=await eda.pcb_PrimitiveVia.create(n,mil(x),mil(-y),mil(h),mil(o),0);
    if(!v)throw Error("Rejected via "+n);
  }
  for(const [n,z,w,x,y,a,b] of p.lines){
    const line=await L.create(n,z+1,mil(x),mil(-y),mil(a),mil(-b),mil(w),false);
    if(!line)throw Error("Rejected segment "+n+" #"+made);
    made++;
  }
  const s=p.stamp;
  if(!await T.create(3,mil(s.x),mil(-s.y),s.text,"default",mil(s.size),mil(.16),5,0,false,0,false,false))
    throw Error("Mark rejected");
  if(!await D.commitCommandGroup(group.groupId))throw Error("Batch commit failed");
} catch(ex){
  await D.rollbackCommandGroup(group.groupId);
  throw ex;
}
const saved=await D.save();
return {ok:!!saved,made,createdVias:p.vias.length,changed:true,saved,stamp:p.stamp.text,nets:[...allowed]};
