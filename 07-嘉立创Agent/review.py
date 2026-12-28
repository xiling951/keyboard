"""Reparse real manufacturing files, prove the native folder and epro2 contain the same copper.
Usage: review.py SG12L-projectR5. The project-scoped MCP also exposes audit_cam.
"""
from pathlib import Path
import hashlib,sys,os,json,re,zipfile,collections,datetime
from native import BASE,TMP
from snapshot import records,digest
ROOT=BASE/'06-拾光L蓝牙版'
def load(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def need(ok,msg):
    if not ok:raise ValueError(msg)
def case(n):
    m=re.fullmatch(r'SG12L(-S)?-project[a-zA-Z0-9]{1,10}',n)
    if not m:raise ValueError("Use a locally generated C or S project revision")
    v='S' if m[1]else'C'
    return v,ROOT/'核验'/v/'native'/n,ROOT/'电路'/v
def line_record(raw):
    for line in raw.splitlines():
        h,sep,b=line.partition('||')
        if not sep or not b or b=='|':continue
        yield json.loads(h),json.loads(b.removesuffix('|'))
def native_geometry(items):
    got={}
    for hd,data in items:
        if not data:continue
        k=hd['type']
        if k=='LINE'and data.get('layerId')in [1,2] and 'netName' in data:
            t=[data[p]for p in ('netName','layerId','width','startX','startY','endX','endY')]
        elif k=='VIA' and 'netName'in data:
            t=[data[p]for p in ('netName','centerX','centerY','viaDiameter','holeDiameter')]
        else:continue
        if (k,hd['id'])in got:raise ValueError('Duplicate trace or via id')
        got[k,hd['id']]=t
    return got
def stack_records(items,manifest):
    doc=None;plane=[];signal=set();phys=[];stamps=[]
    for h,b in items:
        if not b:continue
        kind=h['type']
        if kind=='DOCHEAD':doc=b['docType']
        if doc!='PCB':continue
        if kind=='LAYER'and b['layerType'] in ('TOP','BOTTOM','SIGNAL','PLANE') and b['use']:signal.add(json.loads(h['id'])[1])
        if kind=='LAYER_PHYS'and 1000<=b['zIndex']<=9000:
            phys.append([json.loads(h['id'])[1],b['zIndex'],round(b['thickness']*.0254,5)])
        if kind=='POUR':plane.append((b['layerId'],b['netName']))
        if kind=='STRING' and b.get('text','').startswith('SG12L'):stamps.append(b['text'])
    layers=manifest.get('copper_layers',2)
    ids=[1,2]if layers==2 else [1,2,15,16]
    need(sorted(signal)==ids and sorted(plane)==[(p,'GND') for p in ids],'Unexpected stack or pours '+str((signal,plane)))
    phys.sort(key=lambda p:p[1])
    if layers==4:
        need(manifest.get('stack_name')=='JLC04161H-7628','Unrecognized 4 layer stackup')
        need(phys==[row[:3]for row in manifest['physical_mm']],'Physical stack changed '+str(phys))
        need([p[0]for p in phys]==[1,361,15,362,16,363,2]and abs(sum(p[2]for p in phys)-1.5862)<.0001,'Dielectric order')
    else:need([p[0]for p in phys]==[1,361,2],'Extra copper layer')
    mark=manifest['pcb_title'].rsplit('-',1)
    need(' '.join(mark) in stamps,'Incorrect silk version '+str(stamps))
    return dict(layer_ids=ids,order_with_dielectrics=phys,mark=' '.join(mark),stack=manifest.get('stack_name','FR4 2L'))
def validate_native(n):
    v,work,design=case(n)
    q=work/'reopen';folder=TMP/'reopen'/n;manifest=load(q/'manifest.json')
    if not folder.is_dir():folder=ROOT/'嘉立创'/n
    need(folder.is_dir() and folder.resolve().is_relative_to(BASE),'Missing project')
    files=manifest['files'];src=design/'layout.json'
    need(manifest['name']==n and manifest['design_sha256']==digest(src),'stale native project')
    need(all((folder/k).resolve().is_relative_to(folder.resolve())and digest(folder/k)==s for k,s in files.items()),'Native project changed after validation')
    approved=load(q/'status-reopen.json')
    need(approved.get('ok') and approved.get('drc_pass') and approved.get('issues')==0 and approved.get('pages')==8 and approved['schematic_check']['ok'],'Native reopen check failed')
    need(approved['drc']['totalCount']==approved['drc']['failedItems']==approved['ratlines']==0 and not approved['has_more'],'Incomplete DRC or connectivity')
    need(load(q/'sch-compare.json')['ok'] and load(q/'compare.json')['ok'],'Pin/track compare failed')
    report=load(q/'saved-format/atoms.json')
    need(report['valid'] and report['failed']==0,'Folder schema')
    for rel in files:
        p=Path(rel)
        if p.suffix=='.eprj3':continue
        need(load(q/'saved-format'/(p.name+'.json'))['ok']and load(q/('cli-'+p.name+'.json'))['ok'],'Source format '+rel)
    exported={}
    for doc in ['export','sheets','bundle']:
        cur=load(q/(doc+'.json'));need(cur['ok'],doc)
        for filename,e in cur['files'].items():
            path=q/'export'/filename
            need(path.stat().st_size==e['size'] and digest(path)==e['sha256'],'Changed export '+filename)
            exported[filename]=e['sha256']
    need(len(exported)==8,'incomplete exports')
    pcbfiles=[folder/k for k in files if k.endswith('.epcb2')]
    need(len(pcbfiles)==1,'Unexpected number of PCBs')
    pcbfile=pcbfiles[0]
    geom=native_geometry(records(pcbfile))
    stack=stack_records(records(pcbfile),manifest)
    write(q/'checked-stack.json',stack)
    with zipfile.ZipFile(q/'export/Editable.epro2')as z:
        need(z.testzip()is None,'epro2 CRC')
        files2=[p for p in z.namelist() if p.endswith('.epru')]
        need(len(files2)==1,'No full project data')
        text=z.read(files2[0]).decode('utf-8-sig')
        same=native_geometry(line_record(text))
        need(stack_records(line_record(text),manifest)==stack,'Portable stack diverges')
        need(same.keys()==geom.keys(),'Folder and epro2 differ on track or via IDs')
        for ref,foo in geom.items():
            bar=same[ref]
            need(foo[0]==bar[0] and all(abs(a-b)<.0003 for a,b in zip(foo[1:],bar[1:],strict=True)),str(ref)+' geometry mismatch')
        dat=collections.Counter(d['docType']for h,d in line_record(text)if h['type']=='DOCHEAD')
        need(dat['PCB']==1 and dat['SCH_PAGE']==8,'epro2 sheets '+str(dat))
    with zipfile.ZipFile(q/'export/Schematic.zip')as z:
        sheets=[p for p in z.namelist() if p.endswith('.svg')]
        need(len(sheets)==8 and z.testzip()is None,'native schematics missing')
    counts=collections.Counter(k for k,key in geom)
    actual=load(q/'compare.json')['counts']
    need((counts['LINE'],counts['VIA'])==(actual['lineCount'],actual['viaCount']),'Native source counts')
    return dict(ok=True,project=n,variant=v,eda=approved['mcp'],saved_atoms=report['total'],schema_failures=report['failed'],
                folder_files=len(files),bundle_counts=dat,readback=counts,schematic_pins=approved['schematic_check']['logical_pins'],
                components=approved['counts']['count'],exports=exported,layout_sha256=digest(src))
def run(n):
    v,work,source=case(n);q=work/'reopen'
    out=validate_native(n);write(q/'native-consistency.json',out)
    os.environ['SG12L_VARIANT']='compact' if v=='S'else'full'
    sys.path.insert(0,str(ROOT/'设计'))
    from camcheck import CAM
    before=CAM(n);after=CAM(n,True)
    if not (work/'CAM.json').is_file():
        need(before.run(),'in-session CAM')
    else:
        st=load(work/'CAM.json')
        need(st['ok']and st['gerber_sha256']==digest(work/'export/Gerber.zip') and st['layout_sha256']==out['layout_sha256'],'First CAM record stale')
        before.layers();need(not before.errors,'before CAM layers')
    need(after.run(),'reopened CAM')
    need(after.board.equals(before.board),'Board outline changed')
    old=load(work/'CAM.json');new=load(q/'CAM.json')
    for key in ('pads','real_nets','vias','metal_slots','plated_lands','non_plated','ipc_records','pcb_pins','flying_probe_entries','nc'):
        need(old[key]==new[key],'Post-open CAM changed '+key)
    # Rounding at EDA save and export can change shape vertices by single micrometres.
    checks={}
    for layer,a in sorted(before.layer.items()):
        b=after.layer[layer];diff=a.symmetric_difference(b)
        ok=(a.buffer(.006).covers(b)and b.buffer(.006).covers(a))
        checks[layer]=dict(unmatched_mm2=round(diff.area,7),both_within_6um=bool(ok))
        need(ok,'Reopen changed layer '+layer)
    used=load(q/'checked-stack.json')
    need(new.get('copper_layers',2)==len(used['layer_ids']),'Gerber layer count')
    if len(used['layer_ids'])==4:
        need(all(new[g+'_ground']['joined']>0 and new[g+'_ground']['islands']==1 for g in ['G1','G2']),'Incomplete internal grounding')
    out.update(stackup=used,cam=True,networks=new['real_nets'],opens=new['opens'],shorts=new['shorts'],unmapped_or_floating=new['floating'],
               enIG_estimated_pct=new['coverage_pct'],enIG_with_walls_pct=new['incl_full_hole_walls_pct'],layers=checks,can_order=False)
    write(q/'replay.json',out)
    return out
if __name__=='__main__':
    if not __debug__:raise SystemExit('Validation requires Python without optimization')
    result=run(sys.argv[1])
    print(json.dumps({k:v for k,v in result.items()if k not in {'bundle_counts','exports','layout_sha256'}},ensure_ascii=False))
