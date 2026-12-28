const doc=eda.sch_Document;
const pages=await eda.dmt_Schematic.getAllSchematicPagesInfo();
if(pages.length!==p.pageIds.length||pages.some(t=>!p.pageIds.includes(t.uuid)))throw Error("Unexpected pages "+pages.length);
const summary=[];
for(const pg of pages){
 const tab=await ed.openDocument(pg.uuid);
 if(!await ed.waitForDocumentReady(tab,40000))throw Error("Sheet open failed "+pg.uuid);
 const page=await eda.dmt_Schematic.getCurrentSchematicPageInfo();
 if(!page||page.uuid!==pg.uuid)throw Error("Inactive sheet");
 const stable=await doc.waitForAllDocsConsistent({timeoutMs:40000});
 if(!stable.ok)throw Error("Unstable sheet "+pg.uuid+" "+JSON.stringify(stable).slice(0,200));
 const cs=await eda.sch_PrimitiveComponent.getAll();
 const components=cs.map(x=>[x.getState_Designator(),x.getState_UniqueId(),x.getState_X(),x.getState_Y()]);
 const over=await doc.checkComponentOverlaps();
 summary.push({id:pg.uuid,title:pg.name||pg.title,count:cs.length,components,over});
}
const finalCheck=await doc.waitForAllDocsConsistent({timeoutMs:40000});
if(!finalCheck.ok)throw Error("Sheet consistency barrier failed");
const issues=await eda.sch_Drc.check(true,false,true);
const strict=await eda.sch_Drc.check(true,false,false);
const nettext=await eda.sch_Netlist.getNetlist();
if(!nettext||nettext.length<100)throw Error("Empty schematic netlist");
return {ok:!!strict && Array.isArray(issues) && !issues.length,strict,issues,pages:summary,netlist:JSON.parse(nettext)};
