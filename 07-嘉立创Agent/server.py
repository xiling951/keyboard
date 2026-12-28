"""SG12L workflow MCP, fixed project scope and stage names. No order or account tools."""
from mcp.server.fastmcp import FastMCP
from pathlib import Path
import json,os,sys,time,subprocess,hashlib,datetime,contextlib
from typing import Literal
from functools import wraps
HERE=Path(__file__).resolve().parent
DESIGN=HERE.parent/'06-拾光L蓝牙版'
SRC=DESIGN/'设计'
CHECKS=DESIGN/'核验'
STORE=HERE.parent/'_work'/'sgl'
LOG=CHECKS/'agent.jsonl'
m=FastMCP('lceda-board-workflow',log_level='ERROR')
def hashfile(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def req():
    cfg=json.loads((SRC/'requirements.json').read_text(encoding='utf8'))
    if cfg.get('id')!='SG12L' or cfg.get('can_order')is not False:raise ValueError('Project identity or order boundary mismatch')
    return cfg
def trace(tool,**kw):
    entry=dict(at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),tool=tool,**kw)
    CHECKS.mkdir(exist_ok=True,parents=True)
    with LOG.open('a',encoding='utf-8') as out:
        out.write(json.dumps(entry,ensure_ascii=False)+'\n')
def snapshot():
    names=['设计/'+n for n in ['requirements.json','board.py','route.py','footprints.py','power.py','negotiate.py','fixed.py','pro.py','schematic.py','camcheck.py','stackup.py','finish.py','stitch.py','placement.py','pathfinder.c']]
    names += ['电路/'+v+'/'+f for v in 'CS' for f in ['layout.json','placement.json','io.json']]
    names += ['固件/SHA256SUMS.txt','采购/采购清单.csv','结构/装配说明.html']
    return {i:hashfile(DESIGN/i) for i in names if (DESIGN/i).is_file()}
def protect(stage,variant):
    if stage not in ('generate','route','finish'):return
    path=CHECKS/('C'if variant=='full' else'S')/'native'
    if any(path.glob('*/reopen/publication.json')):
        raise ValueError('This variant is already published. Use a new build.py workspace for changes.')
def protect_revision(n):
    if (DESIGN/'嘉立创'/n).exists() or (DESIGN/'嘉立创'/(n+'.epro2')).exists():
        raise ValueError('This project is published. Use build.py with a new tag.')
def guarded(func):
    @wraps(func)
    def call(*args,**kwargs):
        req()
        started=time.time()
        try:
            out=func(*args,**kwargs)
            trace(func.__name__,**dict(input=kwargs,ok=out.get('ok',True),seconds=round(time.time()-started,2),files=snapshot()))
            return out
        except Exception as e:
            trace(func.__name__,ok=False,error=type(e).__name__)
            raise
    return call
@m.tool()
@guarded
def inspect_scope()->dict:
    """Review target design, installed tooling and exact artifact digests before a build."""
    import importlib.metadata as md
    return dict(ok=True,project=req(),files=snapshot(),dependencies={i:md.version(i) for i in ['mcp','shapely','gerbonara','trimesh','manifold3d']})
@m.tool()
@guarded
def editor_status()->dict:
    """Check the matching JLCEDA Pro MCP identity and local mode, without listing other projects."""
    import asyncio
    async def query():
        from native import NativeMCP,EXE
        async with NativeMCP() as native:
            doc=await native.call('doctor')
            ok=bool(doc.get('connected')and doc.get('versionMatch'))
            mode=(await native.call('mode.query')).get('mode','')if ok else ''
            return dict(ok=ok and mode.upper()in ('OFFLINE','HALF_OFFLINE'),server=native.identity,connected=bool(doc.get('connected')),version_match=bool(doc.get('versionMatch')),mode=mode,executable_sha256=hashfile(EXE),can_order=False)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=1) as pool:return pool.submit(asyncio.run,query()).result()
script_map={'calibrate':'设计/calibrate.py','generate':'设计/board.py','route':'设计/negotiate.py','verify':'设计/verify.py','enclosure':'结构/源文件/audit.py','firmware_check':'固件/tests/check_firmware.py','pin_check':'固件/tests/check_board.py','supply':'固件/tests/rail_paths.py','budget':'采购/核对采购.py'}
script_map['finish']='设计/finish.py'
@m.tool()
@guarded
def run_stage(stage:Literal['calibrate','generate','route','finish','verify','enclosure','firmware_check','pin_check','supply','budget'],variant:Literal['full','compact']='full')->dict:
    """Build or check one local SG12L stage. Requires the corresponding project source. Never edits an open EDA file."""
    protect(stage,variant)
    path=DESIGN/script_map[stage]
    if not path.exists():return dict(ok=False,missing=path.name)
    if not path.resolve().is_relative_to(DESIGN.resolve()):raise ValueError(path.name)
    board=DESIGN/'电路'/('C'if variant=='full'else'S')
    extra={'pin_check':[str(board/'placement.json')],'supply':[str(board/'layout.json')],'firmware_check':['--io',str(board/'io.json')]}.get(stage,[])
    logs=STORE/'runs';logs.mkdir(parents=True,exist_ok=True)
    logfile=logs/f'{stage}-{variant}.log'
    with logfile.open('w',encoding='utf-8') as f:
        p=subprocess.run([sys.executable,'-X','utf8','-B',str(path),*extra],env=dict(os.environ,SG12L_VARIANT=variant,PYTHONUNBUFFERED='1'),cwd=DESIGN,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,timeout=3100)
    return dict(ok=p.returncode==0,stage=stage,variant=variant,code=p.returncode,summary=logfile.read_text(encoding='utf8',errors='replace')[-1560:],log=logfile.name)
@m.tool()
@guarded
def compare_costs(pcb:float,other:float,shipping:float,confirmed:bool=False)->dict:
    """Sum upfront batch and whole-unit cost in CNY. Discounts require a verified quote."""
    from decimal import Decimal
    vals=[Decimal(str(v)) for v in (pcb,other,shipping)]
    if any(not v.is_finite() or v<0 for v in vals):raise ValueError('Invalid CNY amount')
    total=sum(vals);rest=Decimal(req()['limit_cny'])-total
    return dict(ok=True,total_cny=str(total),remaining_cny=str(rest),budget=('over' if rest<0 else 'verified' if confirmed else 'estimate'),can_order=False)
@m.tool()
@guarded
def make_project(kind:Literal['placed','routed','project'],tag:str,variant:Literal['full','compact']='full',stack:Literal['two','7628']='two')->dict:
    """Generate a new local eprj3 revision from the selected design, validate each atom and each full source file."""
    import re
    if not re.fullmatch(r'[a-zA-Z0-9]{1,10}',tag):raise ValueError('Invalid revision tag')
    protect_revision(('SG12L-'if variant=='full'else'SG12L-S-')+kind+tag)
    r=subprocess.run([sys.executable,'-X','utf8','-B',str(SRC/'pro.py'),kind,tag],env=dict(os.environ,SG12L_VARIANT=variant,SG12L_STACK=stack),cwd=DESIGN,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1200)
    return dict(ok=r.returncode==0,project=('SG12L-' if variant=='full'else'SG12L-S-')+kind+tag,detail=r.stdout.decode('utf8',errors='replace')[-780:])
@m.tool()
@guarded
def run_editor(revision:str,action:Literal['inspect','check','close','open','copper','draw','sch','export','release','refresh','sheets','bundle','snapshot','reopen','illustrate','reclose','present','design']='inspect')->dict:
    """Drive only one verified SG12L revision in the local JLCEDA Pro client via its built-in MCP. No purchase operation."""
    import re
    if not re.fullmatch(r'SG12L(-S)?-(placed|routed|project)[a-zA-Z0-9]{1,10}',revision):raise ValueError('Invalid project')
    if action not in ('present','close','reclose'):protect_revision(revision)
    if action=='present':
        from publish import check_local
        check_local(revision)
    r=subprocess.run([sys.executable,'-X','utf8','-B',str(HERE/'eda.py'),revision,action],cwd=HERE,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=1620)
    if r.returncode and r.stderr:return dict(ok=False,detail=r.stderr.decode('utf8',errors='replace')[-920:])
    return json.loads(r.stdout.decode('utf8'))
@m.tool()
@guarded
def audit_cam(revision:str)->dict:
    """Reparse all exported manufacturing files plus schematic and saved copper. This is a local engineering review."""
    from review import case
    v,q,layout=case(revision)
    r=subprocess.run([sys.executable,'-X','utf8','-B',str(HERE/'review.py'),revision],cwd=HERE,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=900)
    if r.returncode:return dict(ok=False,detail=r.stdout.decode('utf8',errors='replace')[-960:])
    record=json.loads((q/'reopen/replay.json').read_text(encoding='utf8'))
    return {k:v for k,v in record.items() if k not in ['exports','layers','bundle_counts']}
@m.tool()
@guarded
def render_docs(revision:str,kind:Literal['schematic','artwork','both']='both')->dict:
    """Print the eight static native sheets locally or make an offline interactive board viewer using the actual CAM."""
    from review import case
    v,q,layout=case(revision)
    if kind in ('schematic','both'):protect_revision(revision)
    result={}
    for k,p in [('schematic',HERE/'printdocs.py'),('artwork',SRC/'artwork.py')]:
        if kind not in ['both',k]:continue
        r=subprocess.run([sys.executable,'-X','utf8','-B',str(p),revision],env=dict(os.environ,SG12L_VARIANT='compact' if v=='S' else 'full'),cwd=HERE,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=540)
        result[k]=r.stdout.decode('utf8',errors='replace')[-940:]
        if r.returncode:return dict(ok=False,details=result)
    return dict(ok=True,project=revision,generated=result)
@m.tool()
@guarded
def publish_local(revision:str,verify_only:bool=False)->dict:
    """Copy audited native and CAM files within the local project. Refuse changed or incomplete releases. Never upload or order."""
    from publish import release,check_local
    return check_local(revision) if verify_only else release(revision)
if __name__=='__main__':m.run(transport='stdio')

