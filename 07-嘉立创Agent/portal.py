"""Local release portal. All data paths are derived from the signed-off copies."""
from pathlib import Path
import sys,os,json,csv,re,hashlib,html,urllib.parse
from review import load,ROOT,need
from handbook import quote_audit,AGENT
from publish import check_local
def records():
    quote_audit()
    orders=load(ROOT/'下单参数.json')
    models={}
    for opt in orders['试算']:
        v,tag,n=(opt[x]for x in ('版型','版本','原生工程'))
        layers=orders['层别'][tag]['层数']
        key=v+str(layers)
        color=opt['阻焊与丝印'][:1]
        price=dict(pcb=opt['板费合计'],low=opt['小批目标'],all=opt['合单估算'],done=opt['已点表单检查'])
        if key in models:
            models[key]['prices'][color]=price
            continue
        check_local(n)
        prefix='核验/'+v+'/native/'+n+'/reopen/'
        post=ROOT/prefix
        r=load(post/'replay.json');data=load(post/'publication.json');cam=load(post/'CAM.json')
        out='电路/'+v+'/'
        outer=out+('四层/'if layers==4 else '')
        nav={'native':data['project_entry'],'bundle':'嘉立创/'+n+'.epro2','sch':out+n+'-原理图.pdf',
             'viewer':outer+'交互查板.html','atlas':out+'贴装定位.pdf','gerber':data['gerber'],
             'drawing':'制板/审稿图/'+n+'.pdf','drc':prefix+'drc.json','proof':prefix+'CAM回读.txt','replay':prefix+'replay.json',
             'cad':'结构/MCAD/SG12L-'+('S-'if v=='S'else'')+'projectR5-Assembly.step',
             'parts':out+'位号.csv','netlist':out+'网表.csv','bare':outer+'制板图/正面裸板.svg',
             'component':out+'贴装定位.html','silk':outer+'制板图/背面裸板.svg',
             'low':('采购/C小批省钱询价.csv' if v=='C'else '采购/S无券小批询价.csv'),
             'stencil':'钢网/'+v+'/SG12L-'+('S-'if v=='S'else'')+'C5-STENCIL-ONLY-HAND-0125mm.zip'}
        if layers==4:nav.update(innerA=outer+'制板图/内地1.svg',innerB=outer+'制板图/内地2.svg')
        for k,path in nav.items():need((ROOT/path).is_file(),k+' '+path)
        models[key]=dict(v=v,t=tag,n=n,l=layers,mark=r['stackup']['mark'],w=cam['outline_mm'][0],
                         refs=r['components'],nets=r['networks'],lines=r['readback']['LINE'],vias=r['readback']['VIA'],
                         sha=data['gerber_sha256'],links=nav,prices={color:price},npth=cam['non_plated'],pth=cam['plated_lands']+cam['vias'])
    return models
def main():
    data=records()
    template=(AGENT/'portal.html.in').read_text(encoding='utf8')
    src=template.replace('@@DATA@@',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
    # Supply useful initial URLs even if local JS is blocked.
    def default_link(m):
        key=m.group(1)
        return 'data-file="'+key+'" href="'+html.escape(data['C2']['links'].get(key,data['C4']['links'].get(key,'')),quote=True)+'"'
    src=re.sub(r'data-file="([A-Za-z]+)"',default_link,src)
    (ROOT/'工程入口.html').write_text(src,encoding='utf-8')
    print('4 models',[(k,v['sha'][:12]) for k,v in data.items()])
if __name__=='__main__':main()
