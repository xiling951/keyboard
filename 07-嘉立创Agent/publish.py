"""Create a local handover only from the saved, reopened and independently audited project.
This module provides no remote transfer, vendor interaction or purchasing calls.
"""
from pathlib import Path
from review import case,ROOT,TMP,load,validate_native,need,write
from snapshot import digest
import sys,os,shutil,zipfile,json,datetime,hashlib
def checked(n):
    v,work,circuit=case(n);q=work/'reopen'
    verified=validate_native(n)
    approval=load(q/'replay.json')
    for k,val in verified.items():need(approval[k]==val,'Stale review '+k)
    need(approval.get('ok')and approval.get('cam') and not approval['can_order'],'Run audit_cam first')
    need(all(p['both_within_6um']for p in approval['layers'].values()),'CAM comparison')
    required={'GTL','GTP','GTO','GTS','GBL','GBP','GBO','GBS'}
    need(required.issubset(approval['layers']),'Missing layers')
    for k in ['opens','shorts','unmapped_or_floating']:need(not approval[k],k)
    for base in [work,q]:
        cam=load(base/'CAM.json')
        need(cam['ok']and cam['gerber_sha256']==digest(base/'export/Gerber.zip') and cam['layout_sha256']==digest(circuit/'layout.json'),'CAM changed')
        need(cam['real_nets']==approval['networks'],'Net change')
    need(load(q/'export.json')['files']['Gerber.zip']['sha256']==verified['exports']['Gerber.zip'],'Gerber receipt')
    printed=load(q/'print.json')
    need(len(printed['sheets'])==8 and printed['file']==n+'-原理图.pdf'and printed['sha256']==digest(circuit/printed['file']) and printed['source']==verified['exports']['Schematic.zip'],'PDF changed')
    need(load(work.parents[1]/'geometry.json')['ok'],'Geometry')
    return verified
def release(n):
    info=checked(n);v,work,circuit=case(n);q=work/'reopen';src=TMP/'reopen'/n
    manifest=load(q/'manifest.json')
    target=ROOT/'嘉立创'/n
    cam=ROOT/'制板'/v/n
    outputs=[]
    def add(original,dest,expect):
        need(original.is_file() and not original.is_symlink()and digest(original)==expect,'Bad input '+str(original))
        need(dest.resolve().is_relative_to(ROOT.resolve()) and not dest.is_symlink(),'Unexpected output')
        if dest.exists():need(dest.is_file()and digest(dest)==expect,'Will not overwrite '+str(dest))
        outputs.append((original,dest,expect))
    for rel,val in manifest['files'].items():add(src/rel,target/rel,val)
    for key,val in info['exports'].items():
        dst=ROOT/'嘉立创'/(n+'.epro2')if key=='Editable.epro2' else circuit/(n+'-原理图SVG.zip')if key=='Schematic.zip'else cam/key
        add(q/'export'/key,dst,val)
    need(len({dst.resolve() for orig,dst,h in outputs})==len(outputs),'Duplicate file')
    need(all(not path.is_file() or path in {p for _,p,_ in outputs}for path in [*target.rglob('*'),*cam.rglob('*')]),'Unexpected files in the publication folders. Use a fresh revision tag.')
    for orig,dest,h in outputs:
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            with orig.open('rb')as fp,dest.open('xb')as output:shutil.copyfileobj(fp,output)
        need(digest(dest)==h,'Copy failed '+dest.name)
    entries={dest.relative_to(ROOT).as_posix():h for _,dest,h in outputs}
    pr=load(q/'print.json');entries[(circuit/pr['file']).relative_to(ROOT).as_posix()]=pr['sha256']
    receipt={'ok':True,'project':n,'variant':v,'can_order':False,'engineering_only':True,
             'project_entry':(target/(n+'.eprj3')).relative_to(ROOT).as_posix(),
             'gerber':(cam/'Gerber.zip').relative_to(ROOT).as_posix(),
             'gerber_sha256':info['exports']['Gerber.zip'],'files':entries,
             'evidence':{key:digest(q/key)for key in ('manifest.json','replay.json','print.json','status-reopen.json','CAM.json')}}
    write(q/'publication.json',receipt)
    return {k:v for k,v in receipt.items()if k not in ['files','evidence']}|{'verified_files':len(entries)}
def check_local(n):
    """Verify user-facing copies without requiring the local temp project or editor."""
    v,work,circuit=case(n);q=work/'reopen'
    receipt=load(q/'publication.json')
    need(receipt['project']==n and receipt['variant']==v and not receipt['can_order'] and receipt['engineering_only'],'Unknown revision')
    for root,section in ((ROOT,'files'),(q,'evidence')):
        for rel,code in receipt[section].items():
            path=root/rel
            need(path.is_file() and path.resolve().is_relative_to(root.resolve()) and digest(path)==code,'Modified '+rel)
    replay=load(q/'replay.json')
    need(replay['ok']and replay['cam']and replay['layout_sha256']==digest(circuit/'layout.json') and replay['exports']['Gerber.zip']==digest(ROOT/receipt['gerber'])and not replay['can_order'],'Stale manifest')
    need(load(q/'status-reopen.json')['drc_pass'],'DRC')
    return {'ok':True,'project':n,'verified_files':len(receipt['files']),'evidence':len(receipt['evidence']),'can_order':False}
if __name__=='__main__':
    print(json.dumps((check_local if '--check' in sys.argv else release)(sys.argv[1]),ensure_ascii=False))
