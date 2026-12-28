"""Run offline against the checked-in R5/G4 evidence. All mutations are in memory or in private fixtures."""
from pathlib import Path
from copy import deepcopy
import asyncio,hashlib,os,sys,json,tempfile,unittest,shutil
from unittest.mock import patch
import server,review,eda,build,agent,audit,publish,native
ROOT=server.DESIGN
def get(f):return json.loads(f.read_text(encoding='utf8'))
def manifest(v='C',stack='R5'):
    return 'SG12L-'+('S-' if v=='S'else'')+'project'+stack
class Scope(unittest.TestCase):
    def test_tools(self):
        actual=asyncio.run(agent.run('tools',{}))
        self.assertEqual('lceda-board-workflow',actual['mcp'])
        self.assertEqual(set(actual['tools']),set('inspect_scope editor_status run_stage compare_costs make_project run_editor audit_cam render_docs publish_local'.split()))
    def test_tags(self):
        for s in ('','R5.','C:/z','..','A../B','CON','cOm1','A'*11,'A\n','B 1','12'):
            with self.subTest(tag=s),self.assertRaises(ValueError):build.tagcheck(s)
        self.assertEqual('New04',build.tagcheck('New04'))
    def test_no_reuse(self):
        for k in ('G4','R5','g4','r5'):
            with self.assertRaises(ValueError):build.prepare(k,'full','two')
        for v in ('C','S'):
            for code in ('G4','R5'):
                with self.assertRaises(ValueError):server.protect_revision(manifest(v,code))
            for task in ('generate','route','finish'):
                with self.assertRaises(ValueError):server.protect(task,'full' if v=='C'else'compact')
    def test_revision(self):
        for s in ('other','SG12L-projectR5.old','SG12L-projectR5/sub','SG12L-project../a','SG12L-projectR5 '):
            with self.assertRaises(ValueError):review.case(s)
    def test_editor_verification(self):
        with self.assertRaises(ValueError):native.validate_client(Path(__file__))
    def test_budget(self):
        for value in (-.1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):server.compare_costs.__wrapped__(value,0,0)
        result=server.compare_costs.__wrapped__(163.08,146.8,43)
        self.assertEqual(result['total_cny'],'352.88')
        self.assertEqual(result['budget'],'over')
        self.assertIs(result['can_order'],False)
    def test_identity(self):
        with tempfile.TemporaryDirectory()as tmp,patch.object(server,'SRC',Path(tmp)):
            for bad in [True,0,'false',None]:
                (Path(tmp)/'requirements.json').write_text(json.dumps({'id':'SG12L','can_order':bad}),encoding='utf8')
                with self.assertRaises(ValueError):server.req()
class Reopen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.circuit=get(ROOT/'电路/C/layout.json')
        cls.q=ROOT/'核验/C/native'/manifest()/'reopen'
        cls.pcb=get(cls.q/'read.json')
        cls.sch=get(cls.q/'sch.json')
    def test_deliveries(self):
        for v in ('C','S'):
            for stack in ('R5','G4'):
                n=manifest(v,stack)
                with self.subTest(n=n):
                    receipt=publish.check_local(n)
                    self.assertEqual(receipt['verified_files'],20)
                    self.assertFalse(receipt['can_order'])
    def test_geometry(self):
        with tempfile.TemporaryDirectory() as w:
            result=eda.compare(self.circuit,self.pcb,Path(w))
            self.assertTrue(result['ok'])
            cases={}
            for label,op in [('track',lambda a:a['lines'].pop(0)),('width',lambda a:a['lines'][0].__setitem__(2,1)),
                            ('via',lambda a:a['vias'].pop()),('drill',lambda a:a['vias'][0].__setitem__(4,14)),
                            ('pad',lambda a:a['pos'][0].__setitem__(2,'V33')),('mirror',lambda a:a['ids'][0].__setitem__(2,2))]:
                with self.subTest(edit=label):
                    p=deepcopy(self.pcb);op(p)
                    self.assertFalse(eda.compare(self.circuit,p,Path(w))['ok'])
    def test_schematic(self):
        with tempfile.TemporaryDirectory()as w:
            self.assertTrue(audit.schematic(self.circuit,self.sch,Path(w))['ok'])
            for i in range(4):
                b=deepcopy(self.sch)
                if i==0:b['strict']=False
                if i==1:b['pages'].pop()
                if i==2:b['pages'][0]['components'][0][1]='changed'
                if i==3:
                    a=next(p for p in b['netlist']['components'].values()if p['pinInfoMap'])
                    next(iter(a['pinInfoMap'].values()))['net']='changed'
                self.assertFalse(audit.schematic(self.circuit,b,Path(w))['ok'])
    def test_native_stack(self):
        v=get(self.q/'manifest.json')
        p=next((ROOT/'嘉立创'/manifest()/'pcb').glob('*.epcb2'))
        t=list(review.records(p))
        self.assertEqual([1,2],review.stack_records(t,v)['layer_ids'])
        with self.assertRaises(ValueError):review.stack_records([(h,b) for h,b in t if h['type']!='POUR'],v)
        with self.assertRaises(ValueError):review.stack_records(t,dict(v,copper_layers=4))
    def test_stale_portable(self):
        n=manifest()
        with tempfile.TemporaryDirectory()as temp:
            folder=Path(temp)
            qr=folder/'核验/C/native'/n/'reopen';qr.mkdir(parents=True)
            receipt=get(self.q/'publication.json')
            for root,target,section in ((ROOT,folder,'files'),(self.q,qr,'evidence')):
                for path in receipt[section]:
                    (target/path).parent.mkdir(exist_ok=True,parents=True)
                    shutil.copy2(root/path,target/path)
            for path in ('电路/C/layout.json','核验/C/native/'+n+'/reopen/publication.json'):
                shutil.copy2(ROOT/path,folder/path)
            with patch.object(review,'ROOT',folder),patch.object(publish,'ROOT',folder):
                self.assertTrue(publish.check_local(n)['ok'])
                for rel in ('嘉立创/'+n+'.epro2',receipt['gerber'],'电路/C/layout.json'):
                    f=folder/rel;original=f.read_bytes();f.write_bytes(original[:-1])
                    with self.assertRaises(ValueError):publish.check_local(n)
                    f.write_bytes(original)
if __name__=='__main__':
    if not __debug__:raise SystemExit('Run without -O')
    unittest.main(verbosity=2)
