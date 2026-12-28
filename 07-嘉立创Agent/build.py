"""Run the actual MCP through the same guarded high-level tools used by the operator.
No edits of the released project in rebuild mode. No uploads or ordering.
"""
import os,sys,re,asyncio,shutil,json,hashlib,argparse,datetime,time
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import timedelta
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
HOME=Path(__file__).resolve().parents[1]
A=Path(__file__).resolve().parent.name
C='06-拾光L蓝牙版'
STAGES=('checks','layout','make','draw','reopen','illustrate','review','docs','publish')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(cond,issue):
    if not cond:raise ValueError(issue)
def data(p):return json.loads(p.read_text(encoding='utf8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def today():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def tagcheck(tag):
    if not re.fullmatch('[A-Za-z][0-9a-zA-Z]{1,9}',tag) or re.fullmatch('CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]',tag,re.I):
        raise ValueError('Use a new 2–10 character ASCII tag beginning with a letter')
    return tag
def pinned():
    return {v+'/'+key:sha(HOME/C/'电路'/v/key)for v in ['C','S'] for key in ('placement.json','layout.json','io.json')}
def slug(variant):return 'C' if variant=='full'else'S'
def revision(variant,tag):return 'SG12L-'+('S-'if variant=='compact'else'')+'project'+tag
def workspace(label):
    anchor=HOME/'_work'/'rebuild'
    path=anchor/tagcheck(label)
    need(path.resolve().parent==anchor.resolve()and path.resolve().is_relative_to(HOME),'Bad output location')
    return path
def prepare(label,variant,stack):
    need(label.lower() not in ('r5','g4'),'Reserved delivery tag. Choose a new tag.')
    dest=workspace(label)
    need(not dest.exists(),'Choose a fresh tag. This workspace already exists.')
    dest.mkdir(parents=True,exist_ok=False)
    for folder in ('01-原作资料',A,C+'/设计',C+'/采购',C+'/结构',C+'/固件',C+'/钢网'):
        src=HOME/folder
        need(src.resolve().is_relative_to(HOME)and src.is_dir(),'Missing '+folder)
        shutil.copytree(src,dest/folder,ignore=shutil.ignore_patterns('__pycache__','.git','.*tmp','.venv','.ocp*','*.pyc','*.pyo','node_modules'))
    for v in 'CS':
        # The mechanical audit verifies two literal citations in the MCAD readme.
        # They are reference-only. New native jobs run in fresh _work and 核验 directories.
        cite=Path('制板')/v/revision('full' if v=='C' else 'compact','R5')/'Gerber.zip'
        (dest/C/cite).parent.mkdir(parents=True)
        shutil.copy2(HOME/C/cite,dest/C/cite)
        folder=dest/C/'电路'/v;folder.mkdir(parents=True)
        for orig in (HOME/C/'电路'/v).iterdir():
            if orig.is_file() and orig.suffix in ('.json','.csv'):shutil.copy2(orig,folder/orig.name)
    # Always derive the active variant from source, never from an old layout file.
    for key in ['placement.json','layout.json','io.json']:
        ghost=dest/C/'电路'/slug(variant)/key
        need(ghost.resolve().is_relative_to(dest) and not ghost.is_symlink(),'Unexpected path')
        ghost.rename(ghost.with_suffix('.reference'))
    (dest/'_work/sgl/runs').mkdir(parents=True)
    dump(dest/'job.json',dict(variant=variant,stack=stack,revision=revision(variant,label),tag=label,created=today(),baseline=pinned(),completed=[],can_order=False))
    print('Workspace',dest,flush=True)
    return dest
@asynccontextmanager
async def session(root):
    env=dict(os.environ,PYTHONUTF8='1',PYTHONUNBUFFERED='1',PYTHONDONTWRITEBYTECODE='1')
    env.pop('PYTHONPATH',None);env.pop('PYTHONOPTIMIZE',None)
    for key in ['SG12L_VARIANT','SG12L_STACK','SG_TRIES','SG_GRID','SG_SEED']:env.pop(key,None)
    env.setdefault('EASYEDA_FORMAT_SKILL',str(HOME/'_work/sgl/docs/easyeda-format-skill/skill_zh-cn'))
    st=StdioServerParameters(command=sys.executable,args=['-X','utf8','-B',str(root/A/'server.py')],env=env,cwd=str(root/A))
    async with stdio_client(st)as(r,w):
        async with ClientSession(r,w,read_timeout_seconds=timedelta(minutes=60))as c:
            identity=(await c.initialize()).serverInfo.name
            need(identity=='lceda-board-workflow','Unexpected MCP')
            async def call(tool,**payload):
                print(today(),tool,json.dumps(payload,ensure_ascii=False),flush=True)
                reply=await c.call_tool(tool,payload)
                if reply.isError:raise RuntimeError(reply.content[0].text[-1400:])
                res=reply.structuredContent if reply.structuredContent is not None else json.loads(reply.content[0].text)
                need(res.get('ok') is True,tool+' '+str(res)[-1900:])
                if tool=='run_stage':print(res.get('summary','')[-270:].strip(),flush=True)
                if tool=='run_editor'and 'drc'in res:print('DRC',res['drc']['state'],'violations',res['drc']['totalCount'],'ratlines',res['ratlines'],flush=True)
                return res
            yield call
async def local_check(variant,stack,visible):
    rev=revision(variant,'R5' if stack=='two' else 'G4')
    async with session(HOME)as call:
        await call('inspect_scope')
        receipt=await call('publish_local',revision=rev,verify_only=True)
        if visible:
            await call('editor_status')
            await call('run_editor',revision=rev,action='present')
        print(json.dumps(receipt,ensure_ascii=False))
async def do_build(folder,until):
    path=folder/'job.json'
    cur=data(path);done=cur['completed'];label=cur['tag']
    rev,variant,stack=map(cur.get,['revision','variant','stack'])
    need(not cur['can_order']and folder==workspace(label)and variant in ('full','compact')and stack in ('two','7628')and rev==revision(variant,label),'Job mismatch')
    need(list(STAGES[:len(done)])==done,'Invalid completed-stage history')
    need(cur['baseline']==pinned(),'Original baseline changed')
    v=slug(variant);qa=folder/C/'核验'/v/'native'/rev
    def mark(k):
        done.append(k);cur['updated']=today();dump(path,cur)
    async with session(folder)as call:
        await call('inspect_scope')
        async def stage(key):return await call('run_stage',stage=key,variant=variant)
        async def editor(act):return await call('run_editor',revision=rev,action=act)
        for item in STAGES[:STAGES.index(until)+1]:
            if item in done:continue
            if item=='checks':
                await stage('calibrate')
            if item=='layout':
                for k in ('generate','route','finish','verify'):await stage(k)
                for k in ('pin_check','firmware_check','supply','budget','enclosure'):await stage(k)
                actual={key:sha(folder/C/'电路'/key) for key in cur['baseline']if key.startswith(v+'/')}
                cur['layout']=actual
                same=all(cur['baseline'][k]==val for k,val in actual.items())
                dump(folder/'comparison.json',dict(reference=cur['baseline'],actual=actual,exact=same))
                need(same,'Layout differs from validated baseline. New design needs a complete review in its own workspace.')
            if item=='make':
                await call('editor_status')
                await call('make_project',kind='project',tag=label,variant=variant,stack=stack)
            if item=='draw':
                marker=folder/'native-write-started.txt'
                need(not marker.exists(),'Existing native write attempt. Inspect retained folder, rebuild with a fresh tag.')
                marker.write_text(today(),encoding='utf8')
                try:
                    await editor('design')
                    await editor('snapshot')
                except Exception:
                    try:await editor('close')
                    except Exception:pass
                    raise
            if item in ('reopen','illustrate'):
                try:await editor(item)
                finally:await editor('reclose')
            if item=='review':
                result=await call('audit_cam',revision=rev)
                need(result.get('cam')and not result['opens']and not result['shorts']and not result['unmapped_or_floating'],'Unresolved nets')
            if item=='docs':
                await call('render_docs',revision=rev,kind='both')
                # A copied interactive board viewer should return to the isolated workspace.
                front=folder/C/'工程入口.html'
                view='电路/'+v+('/四层'if stack=='7628'else'')+'/交互查板.html'
                front.write_text('<!doctype html><meta charset="utf-8"><title>'+rev+'</title><h1>'+rev+' · 隔离复跑</h1><p>工程复核副本，未下单。</p><p><a href="'+view+'">交互查板</a>　<a href="电路/'+v+'/'+rev+'-原理图.pdf">原理图</a>　<a href="嘉立创/'+rev+'.epro2">专业版工程</a></p>',encoding='utf8')
            if item=='publish':
                cur['receipt']=await call('publish_local',revision=rev)
                await call('publish_local',revision=rev,verify_only=True)
            need(pinned()==cur['baseline'],'The source workspace changed while building')
            mark(item)
    print('Verified stages',', '.join(done),flush=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=('check','show','prepare','rebuild','resume'))
    ap.add_argument('--variant',choices=('full','compact'),default='full')
    ap.add_argument('--stack',choices=('two','7628'),default='two')
    ap.add_argument('--tag',type=tagcheck)
    ap.add_argument('--through',choices=STAGES,default='publish')
    z=ap.parse_args()
    if z.mode in ('check','show'):return asyncio.run(local_check(z.variant,z.stack,z.mode=='show'))
    if not z.tag:ap.error('An unused --tag is required for rebuild or prepare, or an isolated job label for resume.')
    folder=workspace(z.tag)if z.mode=='resume'else prepare(z.tag,z.variant,z.stack)
    if z.mode!='prepare':asyncio.run(do_build(folder,z.through))
if __name__=='__main__':
    if not __debug__:raise SystemExit('Optimized Python is not supported')
    main()
