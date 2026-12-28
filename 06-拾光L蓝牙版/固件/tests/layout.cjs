// Node 24+. Argument 1 is the root of a trusted the-via/app checkout.
// This test loads the app's own v12 decoder and macro serializer. No browser or device.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {stripTypeScriptTypes}=require('node:module');
const utils=path.join(process.argv[2],'src','utils');
const read=s=>fs.readFileSync(path.join(utils,s+'.ts'),'utf8');
const ts=src=>stripTypeScriptTypes(src,{mode:'transform'}).replace(/\bexport /g,'');
const keys=read('key');
const ranges=keys.slice(keys.indexOf('export function getByteForCode('),keys.indexOf('function getCodeForLayerByte('));
assert(ranges.includes("case 'MACRO'"));
const loads=[read('key-to-byte/v12').replace("export default","const basic ="),read('advanced-keys'),ranges,
    read('macro-api/types'),read('macro-api/macro-api.common').replace(/import [^;]+;/gs,''),
    read('macro-api/macro-api.v11').replace(/import [^;]+;/gs,'')];
const parser=new Function(loads.map(ts).join('\n')+'\nreturn {getByteForCode,basic,MacroAPIV11,expressionToSequence,optimizedSequenceToRawSequence}')();
const byte=k=>parser.getByteForCode(k,parser.basic);
const codec=new parser.MacroAPIV11(null,parser.basic,{});
const JSONsrc=require('../Shiguang-L12-VIA-V3.json');
for(const file of ['Factory','F13-F23','Empty']){
 const src=require('../VIA/'+file+'.layout.json');
 const layers=src.layers.map(row=>row.map(byte));
 const encoders=src.encoders.map(enc=>enc.map(row=>row.map(byte)));
 const slots=src.macros.map(m=>parser.optimizedSequenceToRawSequence(parser.expressionToSequence(m)));
 const macros=codec.rawKeycodeSequencesToMacroBytes(slots);
 assert.equal(src.vendorProductId,Number(JSONsrc.vendorId)*65536+Number(JSONsrc.productId));
 assert.equal(layers.length,4);
 for(const row of layers)assert.equal(row.length,16);
 assert.equal(encoders.length,4);
 for(const enc of encoders){assert.equal(enc.length,4);for(const row of enc)assert.equal(row.length,2);}
 assert.equal(slots.length,16);
 assert.equal(macros.filter(x=>x===0).length,16);
 assert(macros.every(Number.isInteger));
 assert.deepEqual(layers[0].slice(0,11),Array.from({length:11},(_,i)=>0x7700+i));
 assert.equal(layers[0][11],0x5200);
 assert.equal(layers[3][11],0x50d);
 if(file==='Empty')assert.equal(macros.length,16);
 if(file==='F13-F23')for(let i=0;i<11;i++)assert(macros.includes(104+i));
 if(file==='Factory'){
   const expected=[[224,6],[224,4],[224,9],[60],[224,80],[224,79],[74],[77],[224,74],[224,77],[225,60]];
   const raw=expected.flatMap(e=>e.length===2?[1,2,e[0],1,2,e[1],1,3,e[1],1,3,e[0],0]:[1,1,e[0],0]);
   assert.deepEqual(macros,[...raw,0,0,0,0,0]);
 }
 console.log('PASS - VIA app parsed '+file+' layout with 64 keys, 32 encoder actions and '+macros.length+' macro bytes');
 if(process.argv[3]) fs.writeFileSync(path.join(process.argv[3],file+'.decoded.json'),JSON.stringify({layers,encoders,macros}));
}
