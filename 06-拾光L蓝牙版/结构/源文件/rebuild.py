"""SG12L project-local orchestrator. Default is a read-only standard-library audit."""
from pathlib import Path
import argparse,os,sys,subprocess,time
DIR=Path(__file__).resolve().parent
ROOT=DIR.parent.parent.parent
WORK=ROOT/'_work'/'sgl'/'mech'
def run(cmd,python=sys.executable,render=False):
    prog,*opts=cmd.split()
    script=DIR/(prog+'.py')
    if not script.is_file():raise FileNotFoundError(script)
    command=[str(python),'-X','utf8','-B',str(script),*opts]
    env=dict(os.environ)
    env.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
    print('\n>>>',cmd,flush=True)
    if prog in ('audit','cad_sources','cad_summary'):
        subprocess.run(command,env=env,check=True)
        return
    WORK.mkdir(exist_ok=True,parents=True)
    env.update(MPLCONFIGDIR=str(WORK),TMP=str(WORK),TEMP=str(WORK))
    if render:
        env.update(BLENDER_USER_CONFIG=str(WORK),CUDA_CACHE_PATH=str(WORK/'cuda'),OPTIX_CACHE_PATH=str(WORK/'optix'))
        env.pop('PYTHONPATH',None)
    else:
        extra=[str(p)for p in [ROOT/'_work'/'deps',WORK,WORK/'gltest'] if p.is_dir()]
        env['PYTHONPATH']=os.pathsep.join(extra)
    import psutil
    with subprocess.Popen(command,env=env)as task:
        child=psutil.Process(task.pid)
        if os.name=='nt':
            child.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
            available=child.cpu_affinity()
            child.cpu_affinity(available[::2][:4] if render and len(available)>=8 else available[:3])
        peak=0
        while task.poll() is None:
            try:peak=max(peak,child.memory_info().rss/1048576)
            except psutil.NoSuchProcess:break
            if peak>args.limit_mib:
                task.terminate()
                task.wait()
                raise MemoryError(f'{prog} peak {peak:.1f} MiB, exceeds {args.limit_mib} MiB budget')
            time.sleep(.20)
        result=task.wait()
        print(f'{prog} sampled peak RSS {peak:.1f} MiB',flush=True)
        if result:raise subprocess.CalledProcessError(result,command)
def group(*commands):
    for cmd in commands:run(cmd)
def cad(generate):
    run('cad_sources')
    for mode in ['unit','paste']:
        for board in ['C','S']:
            if generate:run(f'cad_export {board} {mode}')
            run(f'cad_check {board} {mode}')
    run('cad_summary')
def frames(views):
    path=Path(args.blender_python or ROOT/'_work/sgl/mech/venv-still/Scripts/python.exe').resolve()
    if not path.is_file():raise FileNotFoundError(path)
    for view in views:
        if view.startswith('ref'):
            if view[3:]not in ('00','02','03','04'):raise ValueError(view)
            cmd=f'render C reference --style={view[3:]}'
        else:
            if view not in [f'{j:02}'for j in range(1,14)]:raise ValueError(view)
            version='S'if view in ('02','04','06','08')else'C'
            cmd=f'render {version} {view}'
        run(cmd+' --cpu-small',path,True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['audit','print','fit','cad','read-step','viewer','docs','stills','models'],nargs='?',default='audit')
    parser.add_argument('--blender-python')
    parser.add_argument('--views',nargs='+',default=['03','04','08','10'])
    parser.add_argument('--limit-mib',type=int,default=1340)
    args=parser.parse_args()
    stage=args.stage
    if stage in ('print','models'):
        group('build','recheck','options','pilot','print_dfa','layer_test','materials')
    if stage in ('fit','models'):
        group('fit','ports','wiring','branches','draw','mount','rf')
    if stage in ('cad','read-step','models'):cad(stage!='read-step')
    if stage in ('viewer','models'):
        group('scene','viewer','visibility','measure','photo_scene')
    if stage in ('docs','models'):
        group('compare','transfer','manual','manual')
    if stage=='stills':frames(args.views)
    if stage in ('audit','models'):run('audit')
