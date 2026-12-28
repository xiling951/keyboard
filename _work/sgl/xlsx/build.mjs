import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import { Workbook, SpreadsheetFile, FileBlob } from '@oai/artifact-tool';
const root=process.cwd(), base=path.join(root,'06-拾光L蓝牙版','采购'), work=path.join(root,'_work','sgl','xlsx');
const wb=Workbook.create({defaultFont:'Helvetica Neue'});
// Build the workbook in scratch first. run.ps1 publishes only after saved-file checks.
const out=path.join(root,'outputs','SG12L-20261228'), name='整机采购与实价核算.xlsx';
await fs.mkdir(out,{recursive:true});
const priorFile=process.argv.includes('--compare-M04')?path.join(root,'_work','sgl','xlsx-prior-M04-DBBDCCC3',name):null;
const prior=priorFile?await SpreadsheetFile.importXlsx(await FileBlob.load(priorFile)):null;
if(prior){
 for(const [sheet,range] of [['逐项报价','B50:O55'],['货源与条件','B55:R55'],['分色与选件','B5:J6']]){
  const snap=await prior.inspect({kind:'table',range:sheet+'!'+range,include:'values,formulas',tableMaxRows:8,tableMaxCols:17,maxChars:3200});
  await fs.writeFile(path.join(work,'prior-'+sheet+'.ndjson'),snap.ndjson);
  console.log('Previous',sheet,range,snap.ndjson.slice(0,220));
 }
 if(process.argv.includes('--prior-only'))process.exit(0);
}
const read=async filename=>(await fs.readFile(path.join(base,filename),'utf8')).replace(/^\uFEFF/,'');
async function csv(n){
 const text=await read(n+'.csv'), obj=await Workbook.fromCSV(text,{sheetName:'Source'});
 const [h,...rows]=obj.worksheets.getItemAt(0).getUsedRange().values;
 return rows.filter(row=>row[0]).map(r=>Object.fromEntries(h.map((v,i)=>[v,r[i]??''])));
}
const [all,items,prints,rescue,quote,small,bulk,group,stbl,l29,b7,source]=await Promise.all([
 ...['采购清单','36项选型复核','分色代打询价','救援选件'].map(csv),read('四层选购差价.md'),
 ...['C小批省钱询价','C无券合单清单','C无券合单分组','小批询价','合单立创29项','合单圣禾堂7项','商城价格证据'].map(csv)]);
const guide=await read('C整板采购路径.md');
assert(guide.includes('352.88')&&guide.includes('525.33'));
const refs=quote.split(/\r?\n/).filter(x=>/^\| [CS] /.test(x)).map(x=>x.split('|').slice(1,-1).map(s=>s.trim()));
const pcb=refs.map(([n,cost,delta,lo,hi])=>({id:n[0]+' '+n.slice(2,6),raw:n,cost:+cost,goals:[+lo,+hi]}));
const cash=n=>Math.round((n+1e-9)*100)/100;
const check=(x,y,n='amount')=>assert(Math.abs(x-y)<.0001,n+' '+x+' / '+y);
const sources=[...all.filter(x=>x.方案==='C'),...all.filter(x=>x.方案==='S')];
const pick=(v,k)=>sources.find(r=>r.方案===v&&r.编号===k);
const adhesiveAdvice='先试舌片，牢靠可免胶。SN1174 高粘仅供比价，补胶选薄可移款，试配约 0.27 mm 间隙。';
for(const v of ['C','S']){
 const m=pick(v,'M04');
 assert.equal(m.名称,'薄型可移双面胶');
 assert(!m.料号或规格.includes('SN1174'));
 for(const a of [m.降本条件,m.合单条件])assert.equal(a,adhesiveAdvice);
 for(const p of [m.降本目标整行元,m.合单预算整行元])check(+p,2.50,v+' M04');
}
const records=pcb.map((f,i)=>({...pick(f.id[0],'P01'),scope:f.id,cn:f.id[0],quote:f,cat:'沉金板',名称:'沉金板五片'}));
for(const r of all.filter(r=>r.方案==='S'&&r.编号!=='P01')){
 const k=r.编号, c=pick('C',k);
 const variants=['M01','M02','F03'].includes(k)?[c,r]:[c||r];
 for(const a of variants){
 const scope=variants.length===1&&c?'共用':a.方案;
 if(scope==='共用')for(const key of ['名称','单台用量','降本询购量','合单购买量','降本目标整行元','合单预算整行元','立创编号','降本渠道','合单渠道'])assert.equal(r[key],c[key],k+key);
 records.push({...a,scope,cat:a.类别,cn:a.方案});
 }
}
const ids=records.map(a=>a.scope+'/'+a.编号);
assert.equal(new Set(ids).size,71);assert.equal(all.length,127);assert.equal(items.length,36);assert.equal(prints.length,28);
for(const [v,list,key]of [['C',small,'降本目标整行元'],['S',stbl,'降本目标整行元'],['C',bulk,'合单预算整行元']]){
 for(const row of list){const ref=pick(v,row.编号);check(+ref[key],+row[key],v+row.编号)}
}
check(bulk.reduce((s,t)=>s+(+t.借工位自购焊材计入元),0),525.33,'合单明细');
check(group.reduce((s,t)=>s+(+t.含邮预估元),0),525.33,'合单分组');
assert.equal(l29.length,29);assert.equal(b7.length,7);
for(const x of items){
 const ref=pick('C',x.编号);assert.equal(x.商品编号,ref.立创编号);
 assert(source.some(y=>y.商品编号===x.商品编号));
}
for(const row of all){
 for(const [qty,rate,cost]of [['降本询购量','降本目标单价元','降本目标整行元'],['合单购买量','合单预算单价元','合单预算整行元']]){
   check(cash(+row[qty]*+row[rate]),+row[cost],row.编号);
   assert(+row[qty]>=+row.单台用量);
 }
}
const names=['整机核价','逐项报价','货源与条件','型号核对','分色与选件'];
const [sum,build,links,spec,parts]=names.map(n=>wb.worksheets.add(n));
const navy='#103E42',mint='#DBEEEA',muted='#496C6A',ink='#142C31',amber='#FFF1C8',yellow='#FFF8DC',blue='#204D9E',rule='#98C6BD',faint='#F2F8F7',white='#FFFFFF';
const red={fill:'#FDE0DC',font:{color:'#99322D',bold:true}},warn={fill:'#FFE8BA',font:{color:'#754006',bold:true}};
const font='Helvetica Neue',yuan='"¥"#,##0.00;[Red]("¥"#,##0.00);"¥"0.00',rate='"¥"0.00####',count='#,##0';
const col=i=>String.fromCharCode(65+i),rg=(sh,ref)=>sh.getRange(ref), val=(sh,ref,data)=>rg(sh,ref).values=[[data]], fx=(sh,ref,f)=>rg(sh,ref).formulas=[['='+f]],fmt=(sh,ref,obj)=>rg(sh,ref).format=obj;
const head=(sh,range,h)=>{rg(sh,range).values=[h];fmt(sh,range,{fill:navy,font:{name:font,size:10,color:white,bold:true},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,borders:{insideVertical:{style:'thin',color:white}},rowHeight:26})};
const style=(sh,last,rows,title,widths)=>{
 sh.showGridLines=false;
 fmt(sh,'A1:'+last+rows,{font:{name:font,size:10,color:ink},rowHeight:18,verticalAlignment:'center'});
 widths.forEach((w,i)=>rg(sh,col(i+1)+'1').format.columnWidthPx=w);
 rg(sh,'A1').format.columnWidth=2;
 for(const [r,h]of [[1,6],[2,26],[3,18],[4,7]])rg(sh,'A'+r).format.rowHeight=h;
 val(sh,'B2',title);val(sh,'B3',sh.name);
 fmt(sh,'B2:'+last+'2',{borders:{bottom:{style:'thin',color:rule}}});fmt(sh,'B2',{font:{name:font,size:14,color:navy,bold:true}});
 fmt(sh,'B3',{font:{name:font,size:10,color:muted}});
};
const band=(sh,row,last,title)=>{val(sh,'A'+row,'x');fmt(sh,'A'+row,{font:{name:font,size:10,color:'#B4C9C5'}});val(sh,'B'+row,title);fmt(sh,'B'+row+':'+last+row,{fill:mint,font:{name:font,size:10,bold:true,color:navy},rowHeight:21,borders:{outside:{style:'thin',color:rule}}});rg(sh,'A'+(row+1)).format.rowHeight=6};
const note=(sh,at,text)=>{val(sh,at,text);fmt(sh,at,{font:{name:font,size:10,color:muted,italic:true}})};
const inp=(sh,ref)=>fmt(sh,ref,{fill:amber,font:{name:font,size:10,color:blue,bold:true}});
const sel=(sh,ref,options=[])=>{
 fmt(sh,ref,{horizontalAlignment:'center',verticalAlignment:'center',font:{name:font,size:10,bold:true,color:navy},borders:{outside:{style:'dashed',color:'#9DB4AC'}}});
 if(options.length){val(sh,ref,options[0]);inp(sh,ref);rg(sh,ref).dataValidation={rule:{type:'list',values:options},errorAlert:{show:true,style:'stop',message:'请从列表中选择。'}}}
};
const num=(sh,ref,code=yuan)=>{rg(sh,ref).setNumberFormat(code);rg(sh,ref).format.horizontalAlignment='right'};
const nonnegative=(sh,ref,whole=false)=>{rg(sh,ref).dataValidation={rule:{type:whole?'whole':'decimal',operator:'greaterThanOrEqual',formula1:0},ignoreBlanks:true,errorAlert:{show:true,style:'stop',message:whole?'请填非负整数。':'请填非负金额。'}}};
const cond=(sh,r,f,style=red)=>rg(sh,r).conditionalFormats.addCustom('='+f,style);
const linkRecords=[];
function hyper(sh,ref,url,label){
 if(!url)return;
 if(!/^https?:\/\//.test(url)){console.log('No URL',url.slice(0,32));return}
 const f='HYPERLINK("'+url.replaceAll('"','""')+'","'+label+'")';
 linkRecords.push([sh.name,ref,f,label]);fx(sh,ref,f);
 fmt(sh,ref,{font:{name:font,size:10,color:'#145C8C',underline:'single'}});
}
function table(sh,ref,n,h,w){const t=sh.tables.add(ref,true,n);t.style='TableStyleLight1';t.showFilterButton=true;t.showBandedRows=false;
 sh.freezePanes.freezeRows(h);sh.freezePanes.freezeColumns(w)}
function stripe(sh,start,end,last,ht){for(let r=start;r<=end;r++){if(r%2===0)rg(sh,'B'+r+':'+last+r).format.fill=faint;rg(sh,'A'+r).format.rowHeight=ht}}
const entry=9,last=entry+records.length-1,span=(c)=>'$'+c+'$'+entry+':$'+c+'$'+last;
const boards=pcb.map(p=>p.id),modes=['小批','合单'],share=['随采购方式','共享焊材和工具','仅借工具','全部自购'];
assert.equal(new Set(boards).size,5);
console.log(boards,records.length);
if(process.argv.includes('--validate-source'))process.exit(0);
style(sum,'H',39,'拾光 L 键盘首购预算',[204,149,140,132,130,156,166]);sum.tabColor=navy;
const sc=(r,v)=>val(sum,r,v),sf=(r,f)=>fx(sum,r,f);
sc('B5','板型和工艺');sc('D5','采购方式');sc('F5','工位条件');sel(sum,'C5',boards);sel(sum,'E5',modes);sel(sum,'G5',share);
rg(sum,'A5').format.rowHeight=24;
sc('B6','主板');sf('C6','LEFT(C5,1)');sc('D6','计价档');sf('E6','IF(E5="小批",1,IF(E5="合单",2,0))');
sc('F6','实际工位');sf('G6','IF(G5="随采购方式",IF(E5="小批","共享焊材和工具","仅借工具"),G5)');
for(const cell of ['C6','E6','G6'])fmt(sum,cell,{horizontalAlignment:'center',font:{name:font,size:10,color:muted}});
sc('B7','参考额');sc('C7',200);inp(sum,'C7');num(sum,'C7');nonnegative(sum,'C7');
sc('D7','核算状态');sc('F7','较参考额增减');sf('G7','IF(OR(E7<>"可计算",COUNT(C7)<>1,C7<0),"待核",ROUND(C9-C7,2))');num(sum,'G7');
cond(sum,'G7','AND(COUNT(G7)=1,G7>0)',warn);cond(sum,'C7','OR(COUNT(C7)<>1,C7<0)');
sf('E7','IF(OR(COUNTIFS($B$32:$B$36,C5)<>1,E6=0,AND(G5<>"随采购方式",G5<>"共享焊材和工具",G5<>"仅借工具",G5<>"全部自购")),"重选方案",IF(OR(C21<>IF(C6="C",63,64),H21>0),"检查明细","可计算"))');
fmt(sum,'E7',{horizontalAlignment:'center'});cond(sum,'E7','E7<>"可计算"');
sc('B9','当前含运总额');sf('C9','G21');sc('D9','已填实价');sf('E9','E21');sc('F9','沿用估价');sf('G9','F21');sc('H9','一台，含五片板');
for(const x of ['C9','E9','G9'])num(sum,x);
fmt(sum,'B9:H9',{fill:mint,font:{name:font,size:10,bold:true,color:navy},rowHeight:26,borders:{outside:{style:'thin',color:rule}}});
rg(sum,'A8').format.rowHeight=8;rg(sum,'A10').format.rowHeight=10;rg(sum,'A11').format.rowHeight=21;
sc('B11','一台费用构成');sc('A11','x');fmt(sum,'A11',{font:{size:10,name:font,color:'#B4C9C5'}});fmt(sum,'B11',{font:{bold:true,size:10,name:font,color:navy}});
note(sum,'D11','金额为人民币。已填实价替换对应估算，未填的项目继续沿用估价。');
head(sum,'B12:H12',['类别','本单项数','原估整行','已填实价','沿用估价','当前合计','待补或有误']);
const cats=['沉金板','电子与轴体','结构','烧录与线材','装配耗材','工具','物流','另计'];
const lookup=(letter)=>"'逐项报价'!"+span(letter);
stripe(sum,13,20,'H',19);
for(let i=0;i<cats.length;i++){
 const r=i+13;sc('B'+r,cats[i]);
 const criteria=lookup('P')+',B'+r+','+lookup('Q')+',1';
 sf('C'+r,'COUNTIFS('+criteria+')');sf('H'+r,'COUNTIFS('+criteria+','+lookup('J')+',"需核对")');
 sf('D'+r,'IF(OR(H'+r+'>0,COUNTIFS('+criteria+','+lookup('H')+',"待核")>0),"待核",SUMIFS('+lookup('H')+','+criteria+'))');
 sf('E'+r,'IF(H'+r+'>0,"待核",SUMIFS('+lookup('I')+','+criteria+','+lookup('W')+',1))');
 sf('F'+r,'IF(H'+r+'>0,"待核",SUMIFS('+lookup('I')+','+criteria+','+lookup('W')+',0))');
 sf('G'+r,'IF(H'+r+'>0,"待核",SUM(E'+r+':F'+r+'))');
}
sc('B21','全部费用');
for(const c of ['C','H'])sf(c+'21','SUM('+c+'13:'+c+'20)');
sf('D21','IF(OR(E7<>"可计算",COUNT(D13:D20)<>8),"待核",ROUND(SUM(D13:D20),2))');
for(const c of ['E','F','G'])sf(c+'21','IF($E$7="可计算",ROUND(SUM('+c+'13:'+c+'20),2),"待核")');
num(sum,'C13:C21',count);num(sum,'D13:G21');num(sum,'H13:H21',count);cond(sum,'H13:H21','H13>0');
fmt(sum,'B21:H21',{fill:mint,rowHeight:22,borders:{top:{style:'thin',color:rule}},font:{name:font,size:10,bold:true,color:navy}});
sc('B23','如何替换估算');fmt(sum,'B23',{font:{name:font,size:10,bold:true,color:navy}});
sf('C23','IF(C6="S","S 版需手焊左列三只轴座和三颗灯。","C 整板左列无需另接飞线。")');
sc('B24','1   确定工位');sc('C24','小批默认借工具和焊材。合单默认借工具、自购焊材。实际能借到什么，就选对应条件。');
sc('B25','2   登记商家报价');sc('C25','在逐项报价填同一行的数量和含税总价。小批填 K、L 列，合单填 M、N 列。数量留空时按参考量核对。');
sc('B26','3   运费只算一次');sc('C26','Y01 至 Y06 分组填运费。已包邮填 0，可在 O 列记依据。Z01 仅填新增费用。切换方案后重选筛选条件。');
sc('B27','4   检查金额');sc('C27','共用行在 C、S 间沿用同一报价。同一采购方式的实价优先于工位假设。删除实价与实购量即可恢复估算。');
sc('B28','价格时点');note(sum,'C28','2026 年 12 月 27 日询价资料及 28 日四层试算。未扣优惠券，仍需确认库存、运费与板厂附加费。');
band(sum,29,'H','五片沉金制板试算');head(sum,'B31:H31',['可选工艺','整批不含邮','试算来源','板框宽 mm','板框高 mm','工程代号','过孔工艺']);
for(const [i,p]of pcb.entries()){
 const r=i+32;const two=p.id.includes('双层'),isC=p.id[0]==='C';
 sc('B'+r,p.id);sc('C'+r,p.cost);hyper(sum,'D'+r,'https://www.jlc.com/newOrder/#/pcb/pcbPlaceOrder','嘉立创试算');
 sc('E'+r,isC?125.7:99.9);sc('F'+r,93.8);sc('G'+r,(isC?'C ':'S ')+(two?'R5':'G4'));sc('H'+r,two?'盖油':'塞油');
}
num(sum,'C32:C36');num(sum,'E32:F36','0.0');cond(sum,'B32:H36','$B32=$C$5',{fill:'#D7E9E5',font:{bold:true,color:navy}});
val(sum,'B38','板厂条件');note(sum,'C38','1.6 mm，沉金 1 µin。四层用 G4 生产文件，双层用 R5。S 四层白油缺报价，未列入选择。');
val(sum,'B39','装配范围');note(sum,'C39','自行装配，未计个人工时、代焊与选件。担心返工时先确认密脚芯片和底部焊盘的焊接条件。');
style(build,'Y',last,'逐项填实购量与含税总价',[94,230,125,94,85,133,111,110,125,88,114,88,115,245,140,90,102,105,130,100,130,100,130,150]);
function linked(sh){for(const [a,b]of [['B5','C5'],['D5','E5'],['F5','G5']]){
 const label={B5:'已选板型',D5:'采购方式',F5:'工位'}[a];val(sh,a,label);
 fx(sh,b,"'整机核价'!"+(a==='F5'?'G6':b));sel(sh,b);
}rg(sh,'A5').format.rowHeight=23}
linked(build);
fx(build,'C6',"'整机核价'!C6");fx(build,'E6',"'整机核价'!E6");val(build,'B6','主板');val(build,'D6','计价档');
for(const a of ['C6','E6'])fmt(build,a,{horizontalAlignment:'center'});
note(build,'F6','1 为小批，2 为合单。J 列标为未选的行不计入本单。实价填整行总额，运费分行填。');
note(build,'B7','询价依据见采购清单和四层试算。共用行适用于两版。M04 先试铭牌舌片，免胶时数量留空、实价填 0。SN1174 高粘，仅供比价。');
note(build,'K7','M01 按套、小数克或低于净需克数时，数量留空。整套实付填 L（小批）或 N（合单），O 记计费方式和件数。无需补买。');
const headers=['编号','物料','适用板型','单位','净需','参考量','原估整行','本单计入','状态','小批量','小批实价','合单量','合单实价','商家和报价依据','类别','入选','计价依据','小批购量','小批单价','合单购量','合单单价','实价项','金额或数量','编号校验'];
head(build,'B8:Y8',headers);stripe(build,entry,last,'Y',24);
const body=records.map(x=>[x.编号,x.名称.replace(' · ',' '),x.scope,x.计价单位,+x.单台用量]);
rg(build,'B9:F'+last).values=body;
rg(build,'P9:P'+last).values=records.map(r=>[r.cat]);
rg(build,'S9:V'+last).values=records.map(a=>[+a.降本询购量,a.quote?null:+a.降本目标单价元,+a.合单购买量,a.quote?null:+a.合单预算单价元]);
for(let i=0;i<5;i++){
 const r=i+entry;
 fx(build,'T'+r,"'整机核价'!$C$"+(32+i));fx(build,'V'+r,'T'+r);
}
for(let r=entry;r<=last;r++){
 const g=(c,f)=>fx(build,c+r,f.replaceAll('@',String(r)));
 g('Q','IF(OR(D@="共用",D@=$C$6,D@=$C$5),1,0)');
 g('R','IF(Q@=0,"未选",IF(P@="工具",IF($G$5="全部自购","合单","借用"),IF(OR(P@="装配耗材",B@="Y04"),IF($G$5="共享焊材和工具","借用","合单"),$E$5)))');
 g('Y','IF(OR(B@="",P@="",COUNTIFS('+span('B')+',B@,'+span('D')+',D@)<>1),"查编号","唯一")');
 g('G','IF(Q@=0,"",IF(R@="合单",U@,S@))');
 g('W','IF(Q@=0,0,IF($E$6=1,IF(ISBLANK(L@),0,1),IF(ISBLANK(N@),0,1)))');
 g('X','IF(Q@=0,"",IF($E$6=1,IF(OR(AND(NOT(ISBLANK(K@)),OR(COUNT(K@)<>1,K@<F@,W@=0)),AND(W@=1,OR(COUNT(L@)<>1,L@<0))),"核对小批","正常"),IF(OR(AND(NOT(ISBLANK(M@)),OR(COUNT(M@)<>1,M@<F@,W@=0)),AND(W@=1,OR(COUNT(N@)<>1,N@<0))),"核对合单","正常")))');
 const sourceMissing = r<14 ? "COUNT('整机核价'!$C$"+(r+23)+")<>1" : 'FALSE';
 g('H','IF(Q@=0,"",IF(OR(COUNT(F@)<>1,F@<=0,G@<F@,IF(R@="合单",OR(COUNT(U@:V@)<>2,V@<0),OR(COUNT(S@:T@)<>2,T@<0)),'+sourceMissing+'),"待核",ROUND(G@*IF(R@="借用",0,IF(R@="合单",V@,T@)),2)))');
 g('J','IF(Q@=0,"未选",IF(OR(X@<>"正常",Y@<>"唯一",AND(W@=0,COUNT(H@)<>1)),"需核对",IF(W@=1,IF(IF($E$6=1,ISBLANK(K@),ISBLANK(M@)),"实价按参考量","实价"),IF(R@="借用","待确认借用","估价"))))');
 g('I','IF(Q@=0,"",IF(J@="需核对","待核",IF(W@=0,H@,ROUND(IF($E$6=1,L@,N@),2))))');
}
for(const a of ['F','G','K','M','S','U','Q','W'])num(build,a+entry+':'+a+last,count);
for(const a of ['H','I','L','N','T','V'])num(build,a+entry+':'+a+last,['T','V'].includes(a)?rate:yuan);
for(const a of ['K','L','M','N']){inp(build,a+entry+':'+a+last);nonnegative(build,a+entry+':'+a+last,['K','M'].includes(a))}
fmt(build,'O9:O'+last,{fill:yellow,font:{name:font,size:10,color:blue},wrapText:true});rg(build,'C9:C'+last).format.wrapText=true;
table(build,'B8:Y'+last,'QuoteLines',8,3);
cond(build,'B9:J'+last,'$Q9=0',{font:{color:'#869693'},fill:'#F1F3F2'});
cond(build,'I9:J'+last,'$J9="需核对"');cond(build,'J9:J'+last,'$J9="待确认借用"',warn);
cond(build,'K9:L'+last,'$E$6=2',{fill:'#EFF2F2',font:{color:'#6C7B79'}});
cond(build,'M9:N'+last,'$E$6=1',{fill:'#EFF2F2',font:{color:'#6C7B79'}});
rg(build,'I9:I'+last).format.font.bold=true;
function rowsTable(sh,top,end,labels,data,label,width){
 const lastCol=col(labels.length);
 head(sh,'B'+top+':'+lastCol+top,labels);
 const stop=top+data.length;
 rg(sh,'B'+(top+1)+':'+lastCol+stop).values=data;
 stripe(sh,top+1,stop,lastCol,end);
 rg(sh,'B'+(top+1)+':'+lastCol+stop).format.wrapText=true;
 table(sh,'B'+top+':'+lastCol+stop,label,top,width);
}
style(links,'R',last,'各项货源和起购条件',[85,126,215,157,121,177,112,318,178,111,311,310,114,128,128,133,127]);
note(links,'B5','对照采购清单，按编号和适用板型查价。小批目标需商家拆售，合单按包装备料。网址只用于询价，成交前核对规格。');
note(links,'B6','A、T 和 Y04 以合单单价作为自购成本。S 手焊架用胶 M06 只计入 S 版。实际订货请再核实最低起购量、库存和税运。');
rg(links,'A7').format.rowHeight=6;
const offerRows=records.map(r=>{
 const bd=r.quote,is4=bd?.id.includes('四层');
 const spec=bd?(bd.id[0]==='C'?'125.7':'99.9')+' × 93.8 mm，'+bd.raw+'，沉金 1 µin，1.6 mm':r.料号或规格;
 const terms=is4?'五片整批。内层 0.5 oz，外层 1 oz，塞油。手动确认两次。运费另计。':r.降本条件;
 return [r.编号,r.scope,r.名称.replace(' · ',' '),r.立创编号||null,r.封装||null,r.降本渠道,bd?'参数试算':r.降本依据,bd&&!is4?r.合单条件:terms,r.合单渠道,is4?'参数试算':r.合单依据,is4?terms:r.合单条件,spec,r.计价单位,null,null,null,null];
});
rowsTable(links,8,65,['编号','适用板型','物料','立创料号','封装','小批渠道','小批依据','小批报价条件','合单渠道','合单依据','合单报价条件','规格及型号','计价单位','小批出处','合单出处','原料号页','另查'],offerRows,'VendorTerms',4);
for(const [i,r]of records.entries()){
 let row=i+entry, urls=[r.降本链接,r.合单直达,r.商品或服务页,r.比价页];
 if(r.quote)urls=['https://www.jlc.com/newOrder/#/pcb/pcbPlaceOrder',null,null,null];
 const seen=new Set();
 const back=['小批','合单','原件','比价'];
 for(let j=0;j<urls.length;j++){
  const u=urls[j];
  if(!u)continue;
  if(seen.has(u)){val(links,col(14+j)+row,'同'+back[urls.indexOf(u)]);continue}
  seen.add(u);hyper(links,col(14+j)+row,u,r.quote?'嘉立创制板':r.编号==='M04'?'SN1174 比价':r.编号+back[j]);
 }
}
style(spec,'Q',43,'三十六项电子料和轴体核对',[85,223,129,106,164,245,225,239,177,170,118,114,319,118,113,112]);
note(spec,'B5','选型复核与商城价格证据按料号对应。换算数仅用于整包估算。净需按一台，S 的板外手焊件已计入。');
const spRows=items.map(x=>{
 const a=source.find(s=>s.商品编号===x.商品编号);
 return [x.编号,x.设计值,x.商品编号,+x.每台净需,x.设计封装,x.订货料号,x.规格与电压,
  x.C板上位号||null,x.S板上位号||null,x.S板外位号||null,a.minBuyNumber===''?null:+a.minBuyNumber,
  a.convesionRatio===''?null:+a.convesionRatio,x.采购注意,null,null,null];
});
assert(!spRows.flat().some(v=>typeof v==='number'&&!Number.isFinite(v)));
rowsTable(spec,7,59,['编号','设计值','立创编号','每台净需','封装','订货料号','规格与电压','C 板上位号','S 板上位号','S 手焊位号','起订字段','换算字段','采购核对','查型号','查规格书','商城页'],spRows,'PartIDs',3);
num(spec,'E8:E43',count);num(spec,'L8:M43',count);
for(const [i,r]of items.entries()){
 const x=source.find(s=>s.商品编号===r.商品编号);
 hyper(spec,'O'+(i+8),r.核对页,r.编号+' 核对');hyper(spec,'P'+(i+8),r.参考规格书,r.编号+' 手册');
 if(x.商品页!==r.核对页)hyper(spec,'Q'+(i+8),x.商品页,r.编号+' 商城');else val(spec,'Q'+(i+8),'同核对页');
}
style(parts,'J',45,'打印分色和救援选件',[132,152,139,101,113,137,325,104,333]);
note(parts,'B5','按分色代打询价表，选一个板型和一套键帽。每套 29 件成品外加 10 件试样，统一在 M01 计一次，运费填 Y03。');
note(parts,'B6','170 g 含试片、支撑和余量。按套、小数克或低于净需克数时，核齐件数后数量留空，填整套实付，O 列记计费方式和件数。无需凑克重。S 版含左架，细线另购。');
const printRows=prints.map(r=>[r.板型,r.键帽,r.颜色建议,+r.件数,r.成品实心克?+r.成品实心克:null,r.含支撑及外圈估克?+r.含支撑及外圈估克:null,r.文件位于结构文件夹,+r.打印份数,r.核价提示]);
rowsTable(parts,8,45,['板型','键帽套系','建议颜色','件数','实心克','含支撑估克','加工件名称','份数','核价提示'],printRows,'PrintSets',3);
num(parts,'E9:E36',count);num(parts,'F9:G36','0.000');num(parts,'I9:I36',count);
for(const v of ['C','S'])for(const c of ['樱花粉F区','薄荷数字区']){
 const set=printRows.filter(r=>r[0]===v&&r[1]===c);
 assert.equal(set.length,7);assert.equal(set.slice(0,5).reduce((s,r)=>s+r[3],0),29);
 assert.equal(set.slice(5).reduce((s,r)=>s+r[3],0),10);
}
band(parts,38,'J','救援选件');note(parts,'D38','按需购买。确认额外花费后合并填在 Z01，已计运费无需重复。');
head(parts,'B40:J40',['编号','用途','查价','预留金额','类型','是否已计','规格','单位','核对事项']);
for(const [i,r]of rescue.entries()){
 let k=41+i;
 rg(parts,'B'+k+':J'+k).values=[[r.编号,['串口板','SWD','第二条数据线','增补物流'][i],null,+r.按需预算元,r.类别,'未计入',r.规格,'组',r.说明]];
 hyper(parts,'D'+k,r.链接,r.编号+' 参考');num(parts,'E'+k);rg(parts,'B'+k+':J'+k).format.wrapText=true;rg(parts,'A'+k).format.rowHeight=54;
}
for(const addr of ['D5:D7','F5:F7','D9','F9','H9','D32:D36','G32:H36'])rg(sum,addr).format.horizontalAlignment='center';
for(const addr of ['D5:D6','F5','J9:J79','R9:R79','X9:Y79'])rg(build,addr).format.horizontalAlignment='center';
for(const sh of [links,spec,parts]){
 const cols=sh===parts?['B9:D36']:sh===spec?['B8:B43','F8:F43','O8:Q43']:['B9:C79','N9:R79'];
 for(const c of cols)rg(sh,c).format.horizontalAlignment='center';
}
for(const ch of ['B5:H5','B7:H7'])rg(sum,ch).format.rowHeight=26;
for(const sh of [sum,build,links,spec,parts])rg(sh,'A1').format.columnWidth=2;
wb.worksheets.setActiveWorksheet('整机核价');
wb.recalculate();
const get=(s,k)=>s.getRange(k).values[0][0];
console.log('Headline',get(sum,'C9'),get(sum,'E7'),get(sum,'G7'),get(sum,'G21'),get(sum,'C21'));
console.log('Lines',get(build,'I9'),get(build,'I14'),get(build,'I79'),get(build,'X9'));
console.log('links',linkRecords.length,get(spec,'O8'));
const file=path.join(work,name);
const exported=await SpreadsheetFile.exportXlsx(wb);await exported.save(file);
console.log('Saved',file);
const loaded=await SpreadsheetFile.importXlsx(await FileBlob.load(file));
const saved=loaded.worksheets;
const [re,book,off,mat,pr]=names.map(name=>saved.getItem(name));
console.log('Reopened',get(re,'C9'),get(re,'E7'),get(re,'G7'),get(re,'G21'),get(re,'C21'),get(mat,'O8'));
const pic=async(sh,range,saveName)=>{const blob=await loaded.render({sheetName:sh.name,range,scale:1,format:'png'});await fs.writeFile(path.join(work,saveName+'.png'),new Uint8Array(await blob.arrayBuffer()));};
if(!process.argv.includes('--quick'))for(const [idx,address]of ['A1:H39','A1:O16','A1:M13','A1:N11','A1:J15'].entries())await pic(saved.getItemAt(idx),address,'sheet'+idx);
if(!process.argv.includes('--quick')){await pic(book,'P8:Y16','checks');await pic(off,'M8:R16','links');await pic(book,'B49:O57','variants');await pic(pr,'B38:J44','rescue');}
if(!process.argv.includes('--quick')){await pic(book,'B5:T8','quote-entry');await pic(off,'B54:R56','adhesive');}
const results=[], report=(name,range,value)=>results.push([name,range,value]);
const verifyTab=await loaded.inspect({kind:'sheet',include:'id,name'});
console.log('Worksheets',verifyTab.ndjson.slice(0,410));
assert.equal(saved.getSheetCount(),names.length);
assert.equal(saved.getActiveWorksheet().name,names[0]);
for(let i=0;i<names.length;i++){
 const sh=saved.getItemAt(i);
 assert.equal(sh.name,names[i]);assert.equal(get(sh,'B3'),sh.name);
 if(i)assert.equal(sh.tables.items.length,1);
 const excerpt=await loaded.inspect({kind:'table',range:sh.name+'!'+['B5:H21','B8:P15','B8:R13','B7:Q13','B8:J14'][i],include:'values,formulas',tableMaxRows:18,tableMaxCols:18,maxChars:4000});
 assert(excerpt.ndjson.length>0);
 await fs.writeFile(path.join(work,'audit-'+i+'.ndjson'),excerpt.ndjson);
}
for(const [tab,cell,formula,label]of linkRecords){
 const sh=saved.getItem(tab);
 assert.equal(rg(sh,cell).formulas[0][0].replace(/^=/,''),formula,tab+cell);
 assert.equal(get(sh,cell),label,tab+cell);
}
const regex='#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!';
const errors=await loaded.inspect({kind:'match',searchTerm:regex,options:{useRegex:true,maxResults:300},summary:'Saved formula scan'});
console.log('Error scan',errors.ndjson.slice(0,160));assert(!new RegExp(regex).test(errors.ndjson));
const form=(sh,ref)=>rg(sh,ref).formulas[0][0];
const changed=[];
if(prior){
 prior.recalculate();
 const allowed=[[],['B7','K7','C55'],['D55','I55','L55','M55','O55'],[],['B6']];
 for(const [i,n]of names.entries()){
  const src=prior.worksheets.getItem(n),dst=saved.getItem(n),before=src.getUsedRange(),after=dst.getUsedRange();
  const v=before.values,v2=after.values,f=before.formulas,f2=after.formulas;
  assert.equal(v.length,v2.length);assert.equal(v[0].length,v2[0].length);
  for(let r=0;r<v.length;r++)for(let j=0;j<v[r].length;j++){
   const cell=col(j)+(r+1),loc=n+'!'+cell;
   if(v[r][j]===v2[r][j]&&f[r][j]===f2[r][j])continue;
   assert(allowed[i].includes(cell),loc+' changed outside M01/M04: '+v[r][j]+' / '+v2[r][j]);
   if(f[r][j]!==f2[r][j]){
    assert.equal(loc,'货源与条件!O55');
    assert.equal(f[r][j].replace('M04小批','SN1174 比价'),f2[r][j],loc);
   }
   changed.push(loc);
  }
 }
 console.log('Changed cells',changed.join(', '));
}
assert.equal(get(book,'C55'),'薄型可移双面胶');assert.equal(get(off,'D55'),get(book,'C55'));
for(const a of ['I55','L55'])assert.equal(get(off,a),adhesiveAdvice);
assert.equal(get(off,'O55'),'SN1174 比价');assert.equal(get(off,'M55'),'铭牌用薄可移胶，厚度按试配确定');
assert(form(off,'O55').includes('https://www.chuangzaomi.com/product/54553.html'));
assert(get(book,'B7').includes('免胶时数量留空、实价填 0'));
for(const [sh,cell] of [[book,'K7'],[pr,'B6']]){
 const line=get(sh,cell);for(const part of ['按套','小数克','数量留空','整套实付','件数','无需'])assert(line.includes(part));
}
for(const [sh,range]of [[book,'B7:T7'],[book,'B50:O55'],[off,'B55:R55'],[pr,'B5:J6']]){
 const a=await loaded.inspect({kind:'table',range:sh.name+'!'+range,include:'values,formulas',tableMaxRows:8,tableMaxCols:20,maxChars:4200});
 await fs.writeFile(path.join(work,'M01-M04-'+sh.name+'-'+range.split(':')[0]+'.ndjson'),a.ndjson);
}
for(const [src,dst]of [[sum,re],[build,book],[spec,mat],[parts,pr],[links,off]]){
 const v=src.getUsedRange().values, v2=dst.getUsedRange().values, formulas=src.getUsedRange().formulas, reopened=dst.getUsedRange().formulas;
 for(let i=0;i<v.length;i++)for(let j=0;j<v[i].length;j++){
 const loc=dst.name+'!'+col(j)+(i+1);
 if(formulas[i][j]){
 assert.equal(formulas[i][j],reopened[i][j],loc);
 assert(!/ISNUMBER|IFERROR\(|LET\(|LAMBDA\(|_xlfn|#REF!/i.test(reopened[i][j]),loc);
 }
 let x=v[i][j],y=v2[i]?.[j];
 if(typeof x==='number')check(x,y,loc);else if(x!==''&&x!==null&&x!==undefined)assert.equal(x,y,loc);
 }
}
for(const letter of 'GHIJQRWXY')for(let r=entry;r<=last;r++)assert(form(book,letter+r).startsWith('='),letter+r);
for(const address of ['C5','E5','G5'])assert.equal(get(re,address),get(sum,address));
const lines=records.map((r,i)=>[r,entry+i]);
function scenario(i,k,t){
 const p=pcb[i],mode=modes[k],bench=share[t],v=p.id[0];
 val(re,'C5',p.id);val(re,'E5',mode);val(re,'G5',bench);loaded.recalculate();
 const src=all.filter(r=>r.方案===v);
 const stage=t===0?k+1:t;
 let total=0;
 const own={};
 for(const a of src){
 let amount=+(k===0?a.降本目标整行元:a.合单预算整行元);
 if(a.编号==='P01')amount=p.cost;
 if(a.编号[0]==='A'||a.编号==='Y04')amount=stage===1?0:+a.合单预算整行元;
 if(a.编号[0]==='T')amount=stage===3?+a.合单预算整行元:0;
 own[a.编号]=amount;total+=amount;
 }
 if(!t)check(total,p.goals[k],p.id+mode);
 const used=new Set(),table=rg(book,'B9:J79').values;
 for(const [n,row]of table.entries()){
 const [code,title,scope,unit,need,q,est,cost,checkStatus]=row;
 if(checkStatus==='未选'){assert([null,''].includes(cost));continue}
 assert(scope==='共用'||scope===v||scope===p.id,p.id+' '+scope);
 assert(!used.has(code));used.add(code);checkCost(code,cost,est,q,need);
 }
 function checkCost(code,cost,est,q,need){const src=own[code];check(src,cost,code);check(src,est,code);assert(q>=need)}
 assert.equal(used.size,src.length);assert.equal(get(re,'C21'),src.length);
 check(get(re,'C9'),cash(total),p.id+' '+mode+' '+bench);check(get(re,'G7'),cash(total-200));
 assert.equal(get(re,'H21'),0);assert.equal(get(re,'E7'),'可计算');
 report(p.id+' '+mode+' '+bench,'整机核价!C9',get(re,'C9'));
}
function set(sh,ref,value,expected,note,addr='C9'){
 if(value===null)rg(sh,ref).clear({applyTo:'contents'});else val(sh,ref,value);
 loaded.recalculate();
 const target=get(re,addr);report(note,sh.name+'!'+ref+'='+String(value)+' → 整机核价!'+addr,target);
 if(typeof expected==='number')check(target,expected,note);else assert.equal(target,expected,note);
}
const idx=(code,scope='共用')=>entry+ids.indexOf(scope+'/'+code);
console.log('Testing combinations');
for(let i=0;i<5;i++)for(let k=0;k<2;k++)for(let t=0;t<4;t++)scenario(i,k,t);
console.log('40 combinations PASS');
for(const i of [0,3])for(const k of [0,1]){
 scenario(i,k,0);
 const v=pcb[i].id[0],m=idx('M01',v),glue=idx('M04'),q=k?'M':'K',price=k?'N':'L';
 const base=pcb[i].goals[k],estimate=k?25.50:10.20,paid=18.38,withQuote=cash(base-estimate+paid),label=v+' '+modes[k];
 assert.equal(get(book,q+m),null);check(get(book,'I'+m),estimate);check(get(book,'I'+glue),2.50);
 set(book,price+m,paid,withQuote,label+' 按套代打实付，数量留空');
 assert.equal(get(book,'J'+m),'实价按参考量');check(get(book,'I'+m),paid);
 set(book,'O'+m,'按套，129.8 g，29 件成品和 10 件试样',withQuote,label+' 备注小数克和件数');
 set(book,q+m,1,'待核',label+' 误把一套填进克数');
 set(book,q+m,null,withQuote,label+' 清空克数，无需补料');
 set(book,price+glue,0,cash(withQuote-2.5),label+' 免胶零实付');
 check(get(book,'I'+glue),0);assert.equal(get(book,'J'+glue),'实价按参考量');
 set(book,price+glue,null,withQuote,label+' 恢复胶带预留');
 set(book,price+m,null,base,label+' 恢复代打预留');
 set(book,'O'+m,null,base,label+' 清空代打备注');
}
console.log('M01 and M04: 4 board / ordering combinations PASS');
scenario(0,0,0);
set(book,'L14',0,341.76,'商家赠品');
set(book,'L14',2.015,343.78,'整行金额四舍五入');
set(book,'K14',0,'待核','低于单台用量');
set(book,'K14',1,343.78,'足量');
set(book,'L14',null,'待核','只录数量');
set(book,'K14',null,352.88,'恢复默认');
set(book,'L14',-1,'待核','负金额');
set(book,'L14','abc','待核','文字金额');
set(book,'L14',25,366.76,'商家替换');
set(re,'E5','合单',525.33,'小批不串合单');
set(book,'N14',30,534.56,'合单替换');
set(re,'E5','小批',366.76,'回到小批');
set(book,'N14',null,366.76,'未选行清空');
set(book,'L14',null,352.88,'清空实价');
set(book,'T14',null,'待核','缺已选参考单价');
set(book,'L14',0,341.76,'零元实价取代缺价');
set(book,'L14',null,'待核','恢复缺价');
set(book,'T14',0,341.76,'原始单价为零');
set(book,'T14',11.12,352.88,'恢复参考单价');
set(book,'V14',null,352.88,'非当选单价缺失');
set(re,'E5','合单','待核','切换后缺失');
set(book,'V14',20.77,525.33,'恢复合单');
set(re,'E5','小批',352.88,'恢复起始采购方式');
set(book,'B14','B02','待核','重复编号');
set(book,'B14',null,'待核','空编号');
set(book,'B14','B01',352.88,'恢复编号');
set(book,'L9',180,369.80,'PCB 整批替换');
set(re,'C5',boards[1],520.55,'板型报价隔离');
set(book,'L9',null,520.55,'非当前制板报价清除');
set(re,'C5',boards[0],352.88,'恢复制板方式');
set(re,'C32',null,'待核','缺板费');
set(re,'C32',163.08,352.88,'恢复板费');
set(re,'C5','S 四层白油','待核','无报价的组合');
set(re,'C5',boards[0],352.88,'恢复有效方案');
set(re,'E5',null,'待核','漏选采购方式');
set(re,'E5','小批',352.88,'恢复采购方式');
set(re,'C7',0,352.88,'零目标额','G7');
set(re,'C7',null,'待核','空目标额','G7');
set(re,'C7',200,152.88,'恢复目标','G7');
set(book,'L'+idx('Y02'),0,334.88,'包邮');
set(book,'L'+idx('Y02'),null,352.88,'恢复运费');
set(book,'L'+idx('Z01'),12.25,365.13,'新增工费');
set(book,'L'+idx('Z01'),null,352.88,'恢复工费');
set(re,'C5',boards[3],325.56,'S 小批');
set(book,'L12',3,199.00,'仅假设实际板费三元');
set(book,'L12',null,325.56,'不默认计券');
scenario(0,0,0);
assert.equal(get(re,'E7'),'可计算');
await fs.writeFile(path.join(work,'验证记录.json'),JSON.stringify({default:get(re,'C9'),cases:results,validLinks:linkRecords.length,changed},null,2));
console.log('Workbook PASS',results.length,'checks and',linkRecords.length,'links');
// NEXT
