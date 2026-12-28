const detail=await eda.pcb_Drc.checkDetailed({includeGroups:false});
const rats=await eda.pcb_Document.getRatlines({limit:100});
return {detail,rats};
