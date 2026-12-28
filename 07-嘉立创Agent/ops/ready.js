// CLI script body. Identity is checked again in the editor before addressing any document.
const p = __CLI__.args;
let treeReady = false;
for(let attempt=0;attempt<8&&!treeReady;attempt++){
  treeReady = await eda.dmt_Project.waitForReady(undefined,8000);
  if(!treeReady)await new Promise(resolve=>setTimeout(resolve,600));
}
if (!treeReady) throw Error("Project tree not ready");
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
if (pcbs.length!==1 || pcbs[0].uuid!==p.id || pcbs[0].name!==p.title) throw Error("PCB identity mismatch");
const ed = eda.dmt_EditorControl;
const tabId = await ed.openDocument(pcbs[0].uuid);
if (!await ed.waitForDocumentReady(tabId,40000)) throw Error("PCB document not ready");
const idCheck = await eda.dmt_Pcb.getCurrentPcbInfo();
if(!idCheck || idCheck.uuid!==p.id) throw Error("Inactive PCB");

