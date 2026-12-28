'use strict';
/** Batch API of the official easyeda-format 1.5.0 validator. Also run validate-source.js on each complete document. */
const fs = require('node:fs'), path = require('node:path');
const [folder,...files] = process.argv.slice(2);
const {validateFormat,validateOuter}=require(path.resolve(folder,'validate.js'));
let total=0,failed=0,errors={},stats={};
for(const f of files) {
  let doc, line=0;
  for(const row of fs.readFileSync(f,'utf8').split('\n')) {
    ++line;
    if (!row.trim()) continue;
    let i = row.indexOf('||');
    if(i<=0) throw Error('Missing separator at '+f+'#'+line);
    let meta=JSON.parse(row.slice(0,i)), type=meta.type;
    let inner=row.slice(i+2).replace(/\|$/,'');
    if (inner==='') continue;
    let data=JSON.parse(inner);
    if (type==='DOCHEAD') doc=data.docType;
    let key=doc+'.'+type;
    total++;
    stats[key]=(stats[key]||0)+1;
    try{
      const p=validateFormat(type,data,doc);
      const h=validateOuter(meta);
      if (!p.valid||!h.valid) {
        failed++;
        errors[key]??={file:path.basename(f),line,reasons:[...h.errors,...p.errors].slice(0,10)};
      }
    }catch(ex){failed++;errors[key]??={file:path.basename(f),line,error:String(ex)};}
  }
}
console.log(JSON.stringify({valid:failed===0,total,failed,stats,errors},null,2));
process.exitCode=failed?1:0;
