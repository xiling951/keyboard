"""Convert editor defaults to the official folder schema on an isolated, saved copy.
Record editor-created junctions missing from the on-disk source using native IDs and positions.
A second native read/DRC plus CAM is mandatory."""
import json,shutil,sys,hashlib,collections,zipfile,math,re
from pathlib import Path
from native import TMP,BASE
ROOT=BASE/'06-拾光L蓝牙版'
def encode(value):return json.dumps(value,separators=(',',':'),ensure_ascii=False)
def records(path):
    for line in path.read_text(encoding='utf8').splitlines():
        if not line:continue
        k,mark,v=line.partition('||')
        if not mark:raise ValueError(path.name+' malformed record')
        yield json.loads(k),json.loads(v.removesuffix('|')) if len(v)>1 else None
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def normalise(src,dst,live):
    """Native 4.1.128 writes numeric 0 as a null group and 0/1 for text options.
    PRIMITIVE items are viewer colours and visibility only. Never change conductor parameters."""
    counts=collections.Counter()
    rows=[];on_disk={};used=set();ticket=0
    for hd,item in records(src):
        ticket=max(ticket,hd.get('ticket',0))
        if hd.get('id'):used.add(hd['id'])
        if hd['type']=='LINE' and item and item.get('layerId')in (1,2) and 'netName'in item:
            if hd['id'] in on_disk:raise ValueError('Duplicate persisted trace')
            on_disk[hd['id']]=item
        kind=hd['type']
        if item is not None:
            if kind=='PRIMITIVE':
                if 'color' in item and item['color'] is None:
                    item.pop('color');counts['omit_null_view_colour']+=1
                if 'display' not in item:
                    item['display']=True;counts['show_default_view']+=1
            if kind in {'VIA','LINE','STRING'} and item.get('groupId')==0:
                item['groupId']='';counts['no_group_'+kind]+=1
            if kind=='STRING':
                for k in ['italic','bold']:
                    if type(item.get(k))is int and item[k]in(0,1):
                        item[k]=bool(item[k]);counts['typed_'+k]+=1
        rows.append(encode(hd)+'||'+(encode(item)if item is not None else '')+'|\n')
    # This Windows build sometimes serializes an edited T junction without all automatically split
    # children. Only restore exact live ID/coordinates returned by the editor after final DRC.
    # A surplus or edited disk segment means the two versions are inconsistent. Never guess.
    keys=live['lineIds']
    editor=dict(zip(keys,live['lines'],strict=True))
    if not editor or len(editor)!=len(keys) or on_disk.keys()-editor.keys():raise ValueError('Unexpected physical lines on disk')
    for ident,(net,layer,width,x,y,u,v) in editor.items():
        if not re.fullmatch('[A-Za-z0-9_-]+',ident) or layer not in (1,2) or not(net and width>0 and all(map(math.isfinite,[width,x,y,u,v]))):
            raise ValueError('Malformed trace from editor')
        if ident in on_disk:
            old=on_disk[ident]
            if net!=old['netName'] or layer!=old['layerId']:raise ValueError('Line identity mismatch')
            one=[x,y,u,v];two=[old[k]for k in ['startX','startY','endX','endY']]
            if abs(old['width']-width)>.00015 or min(math.dist(one,two),math.dist(one,two[2:]+two[:2]))>.0003:
                raise ValueError('Unexpected geometry change on disk '+ident)
            continue
        if ident in used:raise ValueError('Non-line ID collision')
        ticket+=1;used.add(ident)
        head=dict(type='LINE',ticket=ticket,id=ident)
        part=dict(partitionId='',groupId='',netName=net,layerId=layer,startX=x,startY=y,endX=u,endY=v,width=width,locked=False,zIndex=-1)
        rows.append(encode(head)+'||'+encode(part)+'|\n')
        counts['restored_native_junction_segments']+=1
    counts['native_lines']=len(editor)
    with dst.open('x',encoding='utf8',newline='\n')as file:file.writelines(rows)
    return dict(counts)

def save_checked(name,qa):
    root=TMP/'native'/name
    goal=TMP/'reopen'/name
    if root.resolve().parent!=(TMP/'native').resolve()or goal.resolve().parent!=(TMP/'reopen').resolve():raise ValueError('unexpected project')
    info=json.loads((qa/'manifest.json').read_text(encoding='utf8'))
    if info['name']!=name or info['stage']!='project':raise ValueError('source identity')
    # Never replace a user working file. Work from the saved project only.
    goal.mkdir(parents=True,exist_ok=False)
    stats={}
    files=[];admitted=set(info['files'])
    for s in sorted(root.rglob('*')):
        if not s.is_file():continue
        if s.is_symlink()or not s.resolve().is_relative_to(root.resolve()):raise ValueError('linked source')
        rel=str(s.relative_to(root))
        if rel not in admitted and s.suffix!='.ecfg':raise ValueError('Unrecognised managed file '+rel)
        dst=goal/rel;dst.parent.mkdir(parents=True,exist_ok=True)
        changed={}
        if s.suffix=='.epcb2':
            changed=normalise(s,dst,json.loads((qa/'read.json').read_text(encoding='utf8')))
        else:shutil.copyfile(s,dst)
        if s.suffix in ['.epcb2','.esch2','.ecfg']:files.append(dst)
        stats[rel]={'saved_sha256':digest(s),'copy_sha256':digest(dst),'editor_defaults':changed}
    if not admitted.issubset(stats):raise ValueError('Saved drawing absent')
    if len([p for p in files if p.suffix=='.esch2'])!=8:raise ValueError('Sheet count')
    out=qa/'reopen'
    out.mkdir(exist_ok=True)
    (out/'normalization.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
    sys.path.insert(0,str(ROOT/'设计'))
    from pro import validate
    validate(files,out/'saved-format')
    info['files']={n:v['copy_sha256']for n,v in stats.items()}
    (out/'manifest.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
    return dict(ok=True,checked_files=len(files),project=name,normalized=[t['editor_defaults']for t in stats.values()if t['editor_defaults']])
