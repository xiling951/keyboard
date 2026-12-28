import csv, pathlib,subprocess,os,sys
W=pathlib.Path('_work/sgl/buy')
B=pathlib.Path('06-拾光L蓝牙版/采购')
f=W/'synthetic-fixture.csv'
d=list(csv.DictReader((B/'采购清单.csv').open(encoding='utf-8-sig')))
s=[{'方案':'S','编号':r['编号'],'名称':r['名称'],'料号或规格':r['料号或规格'],'实际数量':r['降本询购量'],'整行实付元':r['降本目标整行元'],'已核对':'是','零元说明':'仅用于软件测试的合成数据'}for r in d if r['方案']=='S']
from decimal import Decimal as D
limit=D('200')-sum(D(r['整行实付元'])for r in s)
def run(tag,s,expect):
 with f.open('w',encoding='utf-8-sig',newline='')as fp:
  w=csv.DictWriter(fp,fieldnames=s[0]);w.writeheader();w.writerows(s)
 t=subprocess.run([sys.executable,'-B',str(B/'核对采购.py'),str(f)],env={**os.environ,'PYTHONIOENCODING':'utf8'},encoding='utf8',capture_output=True)
 print(tag,t.returncode,(t.stderr+t.stdout).splitlines()[-1]if t.returncode==0 else t.stderr.strip())
 assert expect==t.returncode
run('target',s,0)
run('exact',s[:-1]+[{**s[-1],'整行实付元':str(limit)}],0)
run('over',s[:-1]+[{**s[-1],'整行实付元':str(limit+D('.01'))}],0)
run('incomplete',s[:-1],1)
run('missing_reason',s[:-1]+[{**s[-1],'零元说明':''}],1)
run('quantity',[{**s[0],'实际数量':'0'}]+s[1:],1)
run('unverified',[{**s[0],'已核对':'否'}]+s[1:],1)
run('mixed',[{**s[0],'方案':'C'}]+s[1:],1)
run('fraction',[{**s[0],'整行实付元':'3.000'}]+s[1:],1)
run('duplicate',[s[0]]+s,1)
