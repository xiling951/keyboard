const fs=require('fs'),vm=require('vm'),assert=require('node:assert');
const src=fs.readFileSync(process.argv[2],'utf8');const events={};
function elem(){return {textContent:'',attrs:{},setAttribute(k,v){this.attrs[k]=v},getComputedTextLength(){return this.textContent.length*4.6},classList:{toggle(k,v){this[k]=v}}}}
const ids=Object.fromEntries([...src.matchAll(/\bid="([^"]+)"/g)].map(m=>[m[1],elem()]));
const marks=[elem(),elem()];ids.copy.value='拾光 12L';
const document={getElementById:k=>ids[k],querySelectorAll:()=>marks,createElement:()=>({click(){events.save=true}})};
const scope={document,XMLSerializer:class{serializeToString(arg){events.serialized=arg;return 'test'}},Blob,URL,setTimeout:f=>f(),window:{print:()=>events.print=true}};
vm.runInNewContext(src.split('<script>')[1].split('</script>')[0],scope);
for(const input of ["春风得意","<b>姓名&</b>",'ABCDEFG0123456789abcdefghijklmn','']){
 ids.copy.value=input;ids.copy.oninput();assert.equal(marks[0].textContent,input);assert.equal(marks[1].textContent,input);assert.equal(ids.namePreview.textContent,input);
 if(input.length>20)assert(Number(ids.namePreview.attrs['font-size'])<2.7)
}
ids.berry.onclick();assert.equal(ids.marks.attrs.color,'#ae4862');ids.serif.onclick();assert(marks[0].attrs['font-family'].includes('SimSun'));
ids.save.onclick();assert(events.save&&events.serialized===ids.sheet);
ids.print.onclick();assert(events.print);ids.reset.onclick();assert.equal(ids.namePreview.textContent,'拾光 12L');assert.equal(ids.marks.attrs.color,'#23645c');
console.log('Name-entry, Unicode escaping, fit, colour, style, print, save and reset handlers PASS');
