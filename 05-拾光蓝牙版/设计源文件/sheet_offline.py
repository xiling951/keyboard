"""Use this only on a NEW EMPTY sheet of the current SG12B-ENIG project."""
from dim import BOARD
import json
doc=json.loads((BOARD/'SG12B-Sheet.json').read_bytes())
assert str(doc['head']['docType'])=='1'
assert sum(s.startswith('LIB~') for s in doc['shape'])==82
js="""(function(){
var a=api('getSource',{type:'compress'});if(typeof a==='string')a=JSON.parse(a);
if(!a || !a.head || String(a.head.docType)!=='1' || (a.shape||[]).some(function(s){return s.split('~')[6]!=='frame_lib_1' || s.indexOf('LIB~')!==0})){
  alert('Only a new, blank schematic is accepted');return
}
var src=DESIGN;
api('applySource',{source:src,createNew:false});
setTimeout(function(){
var b=api('getSource',{type:'compress'});if(typeof b==='string')b=JSON.parse(b);
var c={LIB:0,W:0,N:0,O:0};(b.shape||[]).forEach(function(z){var k=z.split('~')[0];if(k in c)c[k]++});
alert('SG12B SCH '+JSON.stringify(c));
},1600);
})();""".replace('DESIGN',json.dumps(json.dumps(doc,ensure_ascii=True)))
(BOARD/'SG12B-SCH-empty-only.js').write_text(js,encoding='utf8')
