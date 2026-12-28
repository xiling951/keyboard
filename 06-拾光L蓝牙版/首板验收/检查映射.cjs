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
const def=require('./VIA/Shiguang-L12-VIA-V3.json');
const map=require('./VIA/Bench.layout.json');
const factory=require('./VIA/Factory.layout.json');
assert.equal(map.vendorProductId,Number(def.vendorId)*65536+Number(def.productId));
assert.equal(map.vendorProductId,factory.vendorProductId);
const slotdata=map.macros.map(m=>parser.optimizedSequenceToRawSequence(parser.expressionToSequence(m)));
assert.deepEqual(codec.rawKeycodeSequencesToMacroBytes(slotdata),Array(16).fill(0));
assert.equal(map.layers.length,4);assert.equal(map.encoders.length,4);
for(let layer=0;layer<4;layer++){
 const codes=map.layers[layer].map(byte);
 assert.equal(codes.length,16);
 for(let e=0;e<4;e++){
  assert.equal(map.encoders[e].length,4);assert.equal(map.encoders[e][layer].length,2);
  codes.push(...map.encoders[e][layer].map(byte));
 }
 const known=Array.from({length:24},(_,i)=>i===0?30+layer:4+((i-1+layer*5)%23));
 assert.deepEqual(codes,known);
 console.log('PASS VIA v12 decoder L'+layer+' K1=Digit'+(layer+1)+' followed by 23 distinct ordinary usages; no modifiers or macros');
}
const fw=path.resolve(__dirname,'..','固件');
if(fs.existsSync(fw)){
 for(const [name,ref]of [['VIA/Factory.layout.json','VIA/Factory.layout.json'],['VIA/Shiguang-L12-VIA-V3.json','Shiguang-L12-VIA-V3.json']]){
  assert.deepEqual(fs.readFileSync(path.join(__dirname,name)),fs.readFileSync(path.join(fw,ref)));
 }
 console.log('PASS bundled Factory and VIA definition byte-identical to the firmware release');
}
