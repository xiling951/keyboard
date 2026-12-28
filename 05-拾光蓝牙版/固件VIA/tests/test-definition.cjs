/* npm i --no-save --ignore-scripts @the-via/reader@1.14.5 */
const via = require('@the-via/reader');
const assert = require('node:assert/strict');
const json = require('../Shiguang-VIA-v2.json');
assert(via.isKeyboardDefinitionV2(json),JSON.stringify(via.isKeyboardDefinitionV2.errors));
const converted = via.keyboardDefinitionV2ToVIADefinitionV2(json);
assert(via.isVIADefinitionV2(converted),JSON.stringify(via.isVIADefinitionV2.errors));
assert.equal(converted.vendorProductId,0x303a0002);
assert.deepEqual(converted.matrix,{rows:6,cols:4});
const slots=converted.layouts.keys.map(k=>k.row*4+k.col);
assert.deepEqual(slots,[4,5,6,7,16,0,17,18,1,19,8,9,10,11,20,2,21,22,3,23,12,13,14,15]);
assert.equal(new Set(slots).size,24);
console.log('PASS - VIA V2 source + converted schemas, USB identifiers, 24 positions including all 8 directions');
