"""Create a new, portable local handover. Does not edit archived sources, open EDA, or submit anything."""
from pathlib import Path
import argparse,sys,io,json,zipfile,re,shutil,hashlib,os,stat
from verify_delivery import A,C,O,INDEX,SUM,BASE,files,clean,safe,run,need,digest,js
ARCHIVE='拾光L12-复刻蓝牙版-工程与采购.zip'
FOLDER=BASE/'_work/sgl/release'
def payload(base,file):
    # Archive-only navigation fixes for links originally pointing at an unrelated Pico project.
    # The source photos and all original local notes remain untouched.
    if file.is_relative_to(base/O)and file.suffix in {'.md','.html'}:
        text=file.read_text(encoding='utf-8-sig')
        text=text.replace('../00-从这里开始.html','../'+INDEX)
        text=re.sub(r'<a href="\.\./03-[^"]+">拾光定制版</a>',r'旧版拾光定制版（另案，未收录）',text)
        text=text.replace('[拾光定制版](../03-拾光定制版/制作手册.md)','旧版拾光定制版（另案，未收录）')
        return text.encode('utf-8')
    return file.read_bytes()
def folder_for(label):
    need(re.fullmatch(r'[A-Za-z][a-zA-Z0-9]{1,9}',label) and not Path(label).is_reserved(),'Use 2–10 simple tag characters')
    base=FOLDER/label
    need(base.resolve().is_relative_to(BASE)and base.resolve().parent==FOLDER.resolve(),'Destination')
    return base
def prepare(base):
    base.mkdir(parents=True,exist_ok=False)
    pack=base/ARCHIVE
    entries={}
    with zipfile.ZipFile(pack,'x',zipfile.ZIP_DEFLATED,compresslevel=6)as target:
        for fi in files(BASE):
            rel=clean(fi.relative_to(BASE).as_posix())
            need(rel not in entries and not fi.is_symlink(),rel)
            buf=payload(BASE,fi)
            entries[rel]=hashlib.sha256(buf).hexdigest()
            target.writestr(rel,buf)
        summary=''.join(h+'  '+name+'\n'for name,h in entries.items()).encode('utf-8')
        target.writestr(SUM,summary)
    print('Archive',len(entries)+1,'members',pack.stat().st_size,'bytes',digest(pack),flush=True)
    test=base/'out'
    test.mkdir(exist_ok=False)
    with zipfile.ZipFile(pack)as original:
        expected=list(entries)+[SUM]
        need(original.namelist()==expected and len({k.casefold()for k in expected})==len(expected),'Members mismatch')
        for row in original.infolist():
            dest=safe(test,row.filename)
            need(not row.is_dir()and not stat.S_ISLNK(row.external_attr>>16),'Unexpected member '+row.filename)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with original.open(row)as inp,dest.open('xb')as out:shutil.copyfileobj(inp,out)
    run(test,must=True)
    receipt={'verified':True,'archive':pack.name,'sha256':digest(pack),'files':len(entries),'manifest_sha256':digest(test/SUM),'can_order':False}
    with (base/'verified.json').open('x',encoding='utf8')as fp:json.dump(receipt,fp,ensure_ascii=False,indent=2)
    print('Verified extraction at',test,'longest path',max(len(str(k))for k in test.rglob('*')),flush=True)
def promote(base):
    receipt=js(base/'verified.json');pack=base/ARCHIVE
    need(receipt['verified']and receipt['archive']==pack.name and digest(pack)==receipt['sha256'] and not receipt['can_order'],'Archive was changed')
    need(digest(base/'out'/SUM)==receipt['manifest_sha256'],'Manifest was changed')
    expected=''.join(hashlib.sha256(payload(BASE,fi)).hexdigest()+'  '+fi.relative_to(BASE).as_posix()+'\n'for fi in files(BASE)).encode('utf8')
    need(hashlib.sha256(expected).hexdigest()==receipt['manifest_sha256'],'Sources have changed since packaging. Use a new tag.')
    dst=BASE/ARCHIVE
    check=dst.with_suffix('.zip.sha256')
    need(not dst.exists()and not check.exists(),'Existing handover preserved')
    with pack.open('rb')as i,dst.open('xb')as o:shutil.copyfileobj(i,o)
    need(digest(dst)==receipt['sha256'],'Copy failed')
    with check.open('x',encoding='utf8')as fp:fp.write(receipt['sha256']+'  '+dst.name+'\n')
    print('Published locally',dst,digest(dst),flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',required=True)
    parser.add_argument('--promote',action='store_true')
    opt=parser.parse_args()
    folder=folder_for(opt.tag)
    if opt.promote:promote(folder)
    else:prepare(folder)
