"""Transactional, project-bound JLCEDA MCP client. Output target is local. No purchase verbs."""
import asyncio,sys,os,re,json,hashlib,math,collections,csv,datetime
from audit import routes,schematic,uid
from native import BASE, TMP, NativeMCP
from pathlib import Path
ROOT=BASE/'06-拾光L蓝牙版'
OPS=Path(__file__).resolve().parent/'ops'
def check(expr,msg):
    if not expr:raise ValueError(msg)
def write(p,v):
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def receive(d,q):
    import base64
    dst=q/'export'
    dst.mkdir(exist_ok=True)
    check(dst.resolve().is_relative_to(q.resolve()),'Bad export path')
    for name,file in d['files'].items():
        check(re.fullmatch(r'[a-zA-Z0-9_-]+[.](zip|ipc|net|tsv|txt|pdf|epro2)',name),'Unexpected filename')
        raw=base64.b64decode(file.pop('content'),validate=True)
        check(len(raw)==file['size'],'Incomplete byte stream')
        path=dst/name
        check(not path.is_symlink(),'Linked file path')
        path.write_bytes(raw)
        file['sha256']=sha(path)
    return d
def compare(layout,out,q):
    report={'counts':{k:out.get(k)for k in ['count','padCount','lineCount','viaCount']}}
    netset=sorted({p['net']for p in layout['pads']} - {''})
    A={r[0]:r for r in out['ids']}
    errors=[]
    if sorted(out['nets'])!=netset:errors.append('network list mismatch')
    if sorted(A)!=sorted(layout['parts']):errors.append('reference list mismatch')
    if len(A)!=out['count']:errors.append('duplicate designator')
    if out['viaCount']!=len(layout['vias']):errors.append('via count mismatch')
    rows=[]
    pads=collections.defaultdict(list)
    for value in out['pos']:pads[value[0],value[1]].append(value)
    for ref,c in layout['parts'].items():
        if ref not in A:continue
        r,g,z,x,y,angle,unique=A[ref]
        if unique!=uid(layout['name'],ref):errors.append(ref+' wrong PCB Unique ID')
        if abs((angle-180*c['side']+c['rot']+180)%360-180)>.001:errors.append(ref+' rotation')
        if math.hypot(x*.0254-c['x'],-y*.0254-c['y'])>.006 or z!=c['side']+1:errors.append(ref+' origin, side')
    for pad in layout['pads']:
        if not pad['plated']:continue
        key=pad['ref'],pad['pin']
        a=pads[key]
        if not a:errors.append('.'.join(key)+' missing');continue
        def gap(rec):return math.hypot(rec[3]*.0254-pad['x'],-rec[4]*.0254-pad['y'])
        best=min(a,key=gap);a.remove(best)
        ref,pin,n,x,y,z,angle,geom,hole,hangle=best
        e=gap(best)
        if (n or '')!=pad['net'] or e>.006 or z!=[1,2,12][pad['z']]:errors.append(ref+'.'+pin+' net, XY or layer')
        rows.append([ref,pin,pad['net'],n,pad['x'],pad['y'],round(x*.0254,5),round(-y*.0254,5),z,round(e,6)])
    if any(pads.values()):errors.append('unexpected pads')
    with (q/'焊盘回读.csv').open('w',encoding='utf-8-sig',newline='')as fp:
        w=csv.writer(fp);w.writerow(['器件','焊盘','目标网络','回读网络','目标X','目标Y','回读X','回读Y','层','距离mm']);w.writerows(rows)
    report.update(routes=routes(layout,out,errors))
    report.update(checked_pads=len(rows),nets=len(out['nets']),max_xy_error_mm=max((r[-1]for r in rows),default=None),errors=errors,ok=not errors)
    write(q/'compare.json',report)
    return report
async def job(name,action):
    match=re.fullmatch(r'(SG12L(?:-S)?)-(placed|routed|project)([A-Za-z0-9]{1,10})',name)
    check(match,'Invalid revision')
    variant='S'if match[1]=='SG12L-S'else 'C'
    proof=action in {'reopen','illustrate','reclose','present'}
    storage=ROOT/'嘉立创' if action=='present' else TMP/('reopen' if proof else 'native')
    base=storage/name
    q=ROOT/'核验'/variant/'native'/name
    if proof:q=q/'reopen'
    info=read(q/'manifest.json')
    project=base/(name+'.eprj3')
    title=info.get('pcb_title',match[1]+'-C1')
    layout=ROOT/'电路'/variant/('placement.json'if match[2]=='placed'else'layout.json')
    check(info['name']==name and info['stage']==match[2],'Wrong manifest')
    check(project.resolve().is_relative_to(storage.resolve())and project.is_file(),'Wrong project path')
    check(action in ['probe4','inspect','check','copper','release','open','close','draw','sch','export','refresh','sheets','bundle','snapshot','reopen','illustrate','reclose','present','design'],'Invalid operation')
    current=read(project)
    check(info['pcbId']in current['profile']['pcbs'],'Project profile mismatch')
    if action not in {'close','reclose'}:
        raw=layout.read_bytes()
        check(info['design_sha256']==hashlib.sha256(raw).hexdigest(),'Placement or routing changed, regenerate the source')
        target=json.loads(raw)
    if proof and action!='reclose':
        for rel,expected in info['files'].items():
            p=base/rel
            check(p.resolve().is_relative_to(base.resolve())and p.is_file() and sha(p)==expected,'Checked project changed '+rel)
    if action=='probe4':check(match[2]=='placed','Calibration requires a new blank placement')
    alljobs={'probe4':['probe4'],'inspect':['read'],'check':['read','drc'],'copper':['copper','read','drc'],'open':['show'],'draw':['draw','copper','read','drc'],'sch':['sch'],'sheets':['sheets'],'bundle':['bundle'],'release':['read','drc','export'],'export':['read','drc','export'],'refresh':['read','drc']}
    alljobs.update(design=['draw','copper','read','drc','sch','export'],
                   reopen=['read','drc','sch','export','bundle'],illustrate=['sheets'],present=['read','drc','show'])
    async with NativeMCP()as n:
        status=await n.call('doctor')
        if not status.get('connected') or not status.get('versionMatch'):raise RuntimeError('Start the matching signed Pro client, then retry')
        mode=(await n.call('mode.query')).get('mode','')
        check(mode.upper()in ['OFFLINE','HALF_OFFLINE'],'Only local projects are permitted')
        summary={'ok':True,'project':name,'mcp':n.identity,'mode':mode}
        def owned(s):
            return s.get('origin')=='cli' and s.get('path') and Path(s['path']).resolve()==project.resolve() and s.get('status')=='alive'
        sessions=[s for s in await n.call('session.list') if owned(s)]
        if action in {'close','snapshot','reclose'}:
            if action=='snapshot':
                check(not any(not s['headless'] for s in sessions),'Project open in an interactive window')
                check(read(q/'compare.json')['ok'] and read(q/'sch-compare.json')['ok'] and read(q/'export.json')['ok'],'Require approved readback, SCH and CAM export')
                check(read(q/'drc.json')['detail']['totalCount']==0,'Require DRC')
            for s in sessions:
                if s['headless']:await n.call('session.close',session=s['sessionId'])
            if action=='snapshot':
                from snapshot import save_checked
                summary.update(save_checked(name,q))
            return {**summary,'closed_hidden_sessions':len([s for s in sessions if s['headless']])}
        if not sessions:
            counts={}
            for file in [*sorted(base.rglob('*.epcb2')),*sorted(base.rglob('*.esch2')),*sorted(base.rglob('*.ecfg'))]:
                rel=str(file.relative_to(base))
                check(file.resolve().is_relative_to(base.resolve()) and rel in info['files'],'File not in manifest')
                v=await n.call('format.validate',file=str(file),maxProblems=15)
                write(q/('cli-'+file.name+'.json'),v)
                check(v.get('ok'),file.name+' invalid')
                counts[file.name]=v['input']['records']
            summary['validated']=counts
            check(len(counts)>0,'No native files')
            rec=await n.call('open',path=str(project),headless=action not in {'open','present'})
            sessions=[s for s in await n.call('session.list')if owned(s)and s['sessionId']==rec['sessionId']]
        check(len(sessions)==1,'Expected a single local session')
        session=sessions[0]
        if action in {'open','present'}:check(not session['headless'],'Close the checked hidden session before opening a window')
        if action in ['probe4','draw','copper','design']:check(session['headless'],'Will not write into interactive editor windows')
        def js(key):return (OPS/(key+'.js')).read_text(encoding='utf8')
        for key in alljobs[action]:
            params=dict(id=info['pcbId'],title=title,design=match[1],copperLayers=info.get('copper_layers',2))
            if key in ['sch','sheets']:
                params['pageIds']=list(current['profile']['sheets'])
                check(match[2]=='project'and len(params['pageIds'])==8,'Schematic pages absent')
            if key=='draw':
                s=target
                pending=info['mcp_nets']
                check(0<len(pending)<=140,'No interactive tracks in this revision')
                if info.get('draw_all'):check(set(pending)=={t[0]for t in s['tracks']},'Incomplete approved net list')
                stamp=s['stamp'] if params['copperLayers']==2 else dict(s['stamp'],text=match[1]+' G4')
                params.update(stamp=stamp,pending=pending,lines=[t for t in s['tracks']if t[0]in pending],vias=s['vias'] if info.get('draw_all') else [])
            code=js('ready')+'\n'+js(key)
            for attempt in range(4):
                try:
                    data=await n.invoke(session['sessionId'],code,params,timeout=200000)
                    break
                except RuntimeError as ex:
                    # Only a failed precondition is safe to retry. Never repeat a timed-out mutation.
                    if "Project tree not ready" not in str(ex) or attempt>=3:raise
                    await asyncio.sleep(1+attempt)
            if not isinstance(data,dict):raise RuntimeError(key+': bad reply')
            if key in ['export','bundle','sheets']:receive(data,q)
            write(q/(('visible-' if action=='present' else '')+key+'.json'),data)
            if key in ['export','bundle','sheets'] and not data['ok']:
                summary.update(ok=False,errors=data['errors']);break
            if key=='sch':
                summary.update(pages=len(data['pages']),placed=sum(pg['count']for pg in data['pages']),strict=data['strict'],issues=len(data['issues'])if isinstance(data['issues'],list)else str(data['issues'])[:60])
                report=schematic(target,data,q)
                summary.update(schematic_check=report)
                if not report['ok']:summary['ok']=False;break
            elif key=='read':
                check(data['copperLayers']==([1,2]if params['copperLayers']==2 else [1,2,15,16]),'Copper layer selection mismatch')
                summary['layers']=data['copperLayers']
                result=compare(target,data,q)
                summary.update({k:v for k,v in result.items()if k!='errors'})
                if not result['ok']:
                    summary['errors']=result['errors'][:6];break
            elif key=='drc':
                detail=data['detail']
                summary['drc']={k:detail.get(k)for k in ['state','totalCount','failedItems','checkedAt']}
                summary['by_type']=dict(collections.Counter(v['errorType']for v in detail['violations']))
                summary['ratlines']=data['rats'].get('total',len(data['rats']['items']))
                summary['has_more']=data['rats'].get('hasMore')
                summary['drc_pass']=detail['totalCount']==0 and not detail['failedItems'] and not detail['violations'] and not summary['ratlines'] and not summary['has_more'] and detail['state'] in ['success','passed','pass']
                if not summary['drc_pass']:
                    summary['ok']=False
                    break
            else:
                check(data.get('ok')==True,'MCP operation failed: '+key)
                summary[key]=str(data)[:96]
        check(sha(layout)==info['design_sha256'],'Layout changed while in editor')
        write(q/('status-'+action+'.json'),summary)
        return summary
if __name__=='__main__':
    try:
        obj=asyncio.run(job(*sys.argv[1:3]))
        print(json.dumps(obj,ensure_ascii=False))
        if not obj['ok']:sys.exit(1)
    except BaseExceptionGroup as e:
        def leaves(g):
            for ex in g.exceptions:
                if isinstance(ex,BaseExceptionGroup):yield from leaves(ex)
                else:yield str(ex)
        print(json.dumps({'ok':False,'reason':' | '.join(leaves(e))[:1200]},ensure_ascii=False));sys.exit(1)

