"""Run five HSPICE decks one process at a time. Python 3.10+ standard library.
Only the supplied .sp decks are run. A second pass halves DELMAX.
The scratch directory is isolated from the deliverables; no license setting is changed.
"""
import argparse,csv,ctypes,gzip,hashlib,io,json,math,os,re,shutil,subprocess,sys,tempfile,time
from pathlib import Path
if not __debug__:raise SystemExit('Run Python without -O')
ROOT=Path(__file__).resolve().parent
SETS=['A_replug','B_foldback','C_fault','D_overlap','E_bias']
def scale(s):
    m=re.fullmatch(r'([\d.e+-]+)([munpk]?)',s.lower())
    assert m,s
    return float(m[1])*{'':1,'u':1e-6,'m':1e-3,'n':1e-9,'p':1e-12,'k':1e3}[m[2]]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def params(source):
    marks=re.split(r'(?mi)^\.alter[^\n]*\n',source)
    items=[]
    for chunk in marks:
        opts={}
        for row in re.findall(r'(?mi)^\.param (.*)$',chunk):
            for k,v in re.findall(r'(\w+)=([.\d]+[mkupn]?)\b',row):opts[k.lower()]=scale(v)
        if not items:base=opts
        items.append({**base,**opts})
    return items
class PMC(ctypes.Structure):
    _fields_=[('cb',ctypes.c_ulong),('faults',ctypes.c_ulong)]+[(k,ctypes.c_size_t) for k in ('peak','working','pp','p','np','n','page','max_page')]
def execute(exe,path,key):
    env=dict(os.environ,TEMP=str(path),TMP=str(path))
    flags={}
    if os.name=='nt':
        s=subprocess.STARTUPINFO()
        s.dwFlags|=subprocess.STARTF_USESHOWWINDOW
        s.wShowWindow=0
        flags.update(creationflags=subprocess.CREATE_NO_WINDOW,startupinfo=s)
    with (path/'solver.txt').open('wb')as stream:
        p=subprocess.Popen([str(exe),'-i',key+'.sp','-o',key],cwd=path,env=env,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,**flags)
        peak=0;start=time.monotonic()
        while p.poll() is None:
            if os.name=='nt':
                info=PMC();info.cb=ctypes.sizeof(info)
                if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(p._handle)),ctypes.byref(info),info.cb):
                    peak=max(peak,info.peak)
            if peak>350_000_000 or time.monotonic()-start>300:
                p.terminate();p.wait()
                raise RuntimeError('Resource limit in own HSPICE process '+key)
            time.sleep(.08)
        if p.returncode:raise RuntimeError('HSPICE exited unsuccessfully. See '+str(path))
    return peak
def parse(path,key,cases,needwaves):
    lis=(path/(key+'.lis')).read_text('ascii',errors='replace')
    entries=lis.count('job concluded')
    assert entries==len(cases),(path,entries)
    assert not re.search(r'(?i)\*\*(warning|error|fatal)\*\*|aborted|\bfailed\b',lis),path
    tables=[]
    if needwaves:
        lines=iter(lis.splitlines())
        for line in lines:
            if not re.match(r'\s*time\s+voltage',line):continue
            names=['time']+next(lines).split()
            cols={n:[]for n in names}
            for line in lines:
                if not re.match(r'\s*[\d.-]',line):break
                arr=line.split()
                if len(arr)!=len(names):break
                nums=list(map(float,arr))
                # Legacy HSPICE UIC may print the initial internal-node vector in a
                # different order at exactly t=0. Retain only positive-time rows.
                if nums[0]<=0:continue
                for name,v in zip(names,nums):cols[name].append(v)
            assert len(cols['time'])>3000,(path,len(cols['time']))
            assert all(b>a for a,b in zip(cols['time'],cols['time'][1:]))
            assert abs(cols['time'][-1]-dict(A=.190,B=.090,C=.160,D=.008,E=.008)[key[0]])<1e-8
            tables.append(cols)
        assert len(tables)==len(cases),(path,len(tables))
    mt=[]
    for j,par in enumerate(cases):
        raw=(path/(key+'.mt'+str(j))).read_text('ascii',errors='replace').splitlines()
        version=raw[0]
        words=' '.join(raw[2:]).split();n=len(words)//2
        meas=dict(zip(words[:n],map(float,words[n:])))
        assert int(meas.pop('alter#'))==j+1 and meas.pop('temper')==25
        assert all(math.isfinite(x) for x in meas.values())
        mt.append(meas)
    return mt,tables,version
def csvsave(name,rows):
    with (ROOT/name).open('w',encoding='utf-8-sig',newline='')as file:csv.writer(file).writerows(rows)
def edge(w,k,target,after=0):
    t=w['time'];ys=w[k]
    for i,y in enumerate(ys[:-1]):
        if t[i]>=after and y<target<=ys[i+1]:
            return t[i]+(target-y)*(t[i+1]-t[i])/(ys[i+1]-y)
    return None
def rounded(v,m=1):return round(v*m,6)
def row(key,index,p,m,w):
    n=key[0]+str(index)
    if key[0]=='A':
        delay=(m['tsecond']-m['traw'])*1e3
        assert delay>-.002
        first=edge(w,'vin',2.35)
        return [n,rounded(p['gap'],1e3),p['vgate'],m['vres'],rounded(m['tfirst']-first,1e3),max(0,rounded(delay)),rounded(m['maxcurr'],1000)]
    if key[0]=='B':
        wake=edge(w,'port',4.5)
        alert=edge(w,'trip',.5)
        return [n,p['ff'],rounded(p['load'],1e3),rounded(p['cport'],1e6),p['knee'],rounded(p['cfilter'],1e6),rounded(p['tdflag'],1e3),p['vup'],rounded(wake-.001,1e3)if wake else '未达到',m['vend'],m['vmax'],rounded(alert-.001,1e3)if alert else '未越过',rounded(m['ipk'],1e3)]
    if key[0]=='C':
        return [n,'0.65 V + 1 kΩ'if p['clamp']else '假设漏电',rounded(p['ileak'],1e6),p['vth'],rounded(p['tallow'],1e3),rounded(p['rp'],.001),m['rawpre'],m['ocpre'],m['portend'],m['mxoc']]
    if key[0]=='E':
        return [n,p['vm'],rounded(p['store']-.1e-6,1e6),*row('D',index,p,m,w)[1:]]
    if key[0]=='D':
        return [n,*[rounded(p[k],mult) for k,mult in zip(('iload','iradio','pulsew','iset','ihub','rw','cv33','store','cv5'),(1000,1000,1000,1000,1000,1,1e6,1e6,1e6))],m['head'],m['vmin5'],m['vmin3'],m['pmin'],rounded(m['maxcurr'],1e3),m['tail']]
heads={
 'A':'工况,断电间隔/ms,假设门极参数/V,重插前栅压/V,初插延时/ms,重插延时/ms,J1重插窗口峰值/mA',
 'B':'工况,折返比例,外设/mA,PORT5电容/µF,负载启动电压/V,滤波电容/µF,报警消隐/ms,阈值/V,至4.5V/ms,89ms输出/V,OC_RC峰值/V,首次越阈/ms,U5峰值/mA',
 'C':'工况,无电支路,假定漏电/µA,Q2门极参数/V,允许时刻/ms,上拉/kΩ,允许前1ms故障线/V,允许前1ms积分/V,159ms输出/V,OC_RC峰值/V',
 'D':'工况,外设/mA,U3峰值/mA,平台宽/ms,U4设定/mA,Hub/mA,源阻/Ω,V33电容/µF,PORT5电容/µF,V5电容/µF,初始V5/V,V5最低/V,V33最低/V,PORT5最低/V,J1峰值/mA,末V5/V'}
heads['E']='工况,源电压/V,四只1210合计/µF,'+heads['D'].split(',',1)[1]
def writeout(key,cases,mt,tables,fine):
    rows=[heads[key[0]].split(',')]
    delta={}
    with (ROOT/(key+'.csv.gz')).open('wb')as raw:
        with gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0)as f:
            with io.TextIOWrapper(f,encoding='ascii',newline='')as txt:
                c=csv.writer(txt);c.writerow(['case',*tables[0].keys()])
                for j,(p,m,w,m2)in enumerate(zip(cases,mt,tables,fine),1):
                    assert m.keys()==m2.keys()
                    for k,value in m.items():delta[k]=max(delta.get(k,0),abs(value-m2[k]))
                    rows.append(row(key,j,p,m,w))
                    assert len(rows[-1])==len(rows[0])
                    for a in zip(*w.values()):c.writerow([key[0]+str(j),*a])
    csvsave(key+'.csv',rows)
    return delta
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--hspice',type=Path,default=Path('F:/Hspice/BIN/hspice.exe'))
    parser.add_argument('--work',type=Path,default=ROOT.parents[2]/'_work/sgl/firmware/power-sim')
    parser.add_argument('--read-existing',type=Path,help='Read an existing scratch run with matching netlists; never starts HSPICE')
    args=parser.parse_args()
    if args.read_existing:
        directory=args.read_existing.resolve()
    else:
        if not args.hspice.is_file():raise SystemExit('Specify the installed, licensed HSPICE executable with --hspice')
        args.work.mkdir(exist_ok=True,parents=True)
        directory=Path(tempfile.mkdtemp(prefix='isolated_',dir=args.work)).resolve()
    print('Scratch:',directory,flush=True)
    trends=[['deck','quantity','max_abs_delta_SI']]
    report=['HSPICE transient verification. Behavioural assumptions only. No hardware measurements.']
    data={}
    for key in SETS:
        source=(ROOT/(key+'.sp')).read_text('ascii')
        cases=params(source)
        for suffix in ('primary','halfstep'):
            path=directory/(key+'_'+suffix)
            deck=path/(key+'.sp')
            if suffix=='halfstep':
                buf=re.sub(r'delmax=([\d.]+u)',lambda m:'delmax=%.3fu'%(scale(m[1])*5e5),source)
                assert buf!=source
                buf=re.sub(r'(?mi)^\.print[^\n]*\n','',buf)
            else:buf=source
            if args.read_existing:
                assert deck.read_text('ascii')==buf
                peak=int((path/'peak.txt').read_text('ascii'))
            else:
                path.mkdir()
                deck.write_text(buf,encoding='ascii',newline='\n')
                peak=execute(args.hspice.resolve(),path,key)
                (path/'peak.txt').write_text(str(peak),encoding='ascii')
            mt,tables,version=parse(path,key,cases,suffix=='primary')
            if suffix=='primary':
                baseline=mt;waves=tables
            report.append(f'{key}  {suffix}  {len(mt)} concluded, no logged errors or warnings, peak {peak} B, {digest(deck)}')
            print(report[-1],flush=True)
        diff=writeout(key,cases,baseline,waves,mt)
        trends.extend([[key,k,f'{v:.8g}']for k,v in diff.items()])
        data[key]={str(j):{'params_SI':p,'measure_SI':x,'halfstep_SI':y}for j,(p,x,y)in enumerate(zip(cases,baseline,mt),1)}
    report.insert(1,version)
    (ROOT/'run_log.txt').write_text('\n'.join(report)+'\n',encoding='utf-8')
    (ROOT/'measures.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    csvsave('convergence.csv',trends)
    if (ROOT/'plot.py').exists():
        subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'plot.py')],check=True)
if __name__=='__main__':main()
