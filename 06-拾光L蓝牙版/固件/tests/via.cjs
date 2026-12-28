// Install @the-via/reader 1.14.5 locally before running this test.
const via=require('@the-via/reader'),assert=require('node:assert/strict');
const src=require('../Shiguang-L12-VIA-V3.json');
assert(via.isKeyboardDefinitionV3(src), JSON.stringify(via.isKeyboardDefinitionV3.errors)?.slice(-1000));
const parsed=via.keyboardDefinitionV3ToVIADefinitionV3(src);
assert(via.isVIADefinitionV3(parsed),JSON.stringify(via.isVIADefinitionV3.errors)?.slice(-1000));
assert.equal(parsed.vendorProductId>>>0,0x53475c12);
assert.equal(parsed.firmwareVersion,65536);
const keys=parsed.layouts.keys;
assert.equal(keys.length,16);
assert.deepEqual(keys.map(k=>4*k.row+k.col).sort((a,b)=>a-b),Array.from({length:16},(_,i)=>i));
assert.deepEqual(keys.filter(k=>k.row===3).map(k=>k.ei),[0,1,2,3]);
const controls=parsed.menus.flatMap(m=>m.content.flatMap(group=>group.content));
const ids=controls.map(x=>x.content[1]*256+x.content[2]);
assert.equal(new Set(ids).size,58);
assert.equal(controls.filter(c=>c.type==='color').length,25);
assert.equal(controls[0].options.length,9);
console.log('PASS - VIA V3 source and converted schemas, 4x4 slots and encoder IDs 0..3, 58 controls');
