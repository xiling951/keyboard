"""Project-scoped MCP stdio server. Only the Rev B board can be staged."""
from mcp.server.fastmcp import FastMCP
from dim import BOARD, AUDIT
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import json, hashlib, collections, time, secrets
M=FastMCP("SG12B-JLCEDA-Standard")
server=None
STATE={'phase':'idle'}
def summary(arr):
    histogram=collections.Counter(p.split('~')[0] for p in arr)
    return {'objects':dict(histogram),'pads':sum(s.count('PAD~') for s in arr),'primitives':len(arr)}
@M.tool()
def inspect_board()->dict:
    """Check the current Standard PCB file, prior to opening the editor."""
    data=(BOARD/'SG12B.json').read_bytes()
    pcb=json.loads(data)
    assert str(pcb['head']['docType'])=='3'
    assert all(s.startswith(('LIB~','VIA~','TRACK~','HOLE~','TEXT~')) for s in pcb['shape'])
    return dict(sha256=hashlib.sha256(data).hexdigest(),**summary(pcb['shape']))
@M.tool()
def begin_new_board()->dict:
    """Offer a fixed, immutable snapshot of SG12B to a new tab via Standard's documented API. Only aggregate counts come back."""
    global server
    expectation=inspect_board()
    data=(BOARD/'SG12B.json').read_bytes()
    if hashlib.sha256(data).hexdigest()!=expectation['sha256']:raise ValueError('snapshot changed')
    if server:return STATE
    key='/sg12b/'+secrets.token_urlsafe(20)
    class Snapshot(BaseHTTPRequestHandler):
        def log_message(self,fmt,*args):pass
        def respond(self,status,payload):
            self.send_response(status)
            self.send_header("Access-Control-Allow-Origin","*")
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.end_headers();self.wfile.write(payload)
        def do_GET(self):
            if self.path!=key or STATE['phase']=='verified':self.respond(404,b'{}');return
            self.respond(200,data);STATE['phase']='fetched'
        def do_POST(self):
            if self.path!=key+'/count' or int(self.headers.get('Content-Length','999'))>850:self.respond(400,b'{}');return
            try:
                raw=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
                got={k:int(raw.get(k,0)) for k in ['LIB','TRACK','HOLE','VIA','PAD']}
                exp={**expectation['objects'],'PAD':expectation['pads']}
                STATE['active_counts']=got
                STATE['phase']='verified' if all(exp[k]==v for k,v in got.items()) else 'mismatch'
            except Exception:STATE['phase']='no_counts'
            self.respond(200,b'{}')
    server=ThreadingHTTPServer(('127.0.0.1',0),Snapshot)
    url='http://127.0.0.1:'+str(server.server_port)+key
    js="""(function(){
var url=URL_HERE;
fetch(url).then(function(r){return r.text()}).then(function(s){
var obj=JSON.parse(s);
if(!obj.shape || String(obj.head.docType)!=='3') throw Error('No PCB');
api('applySource',{source:s,createNew:true});
setTimeout(function(){
var a=api('getSource',{type:'compress'});if(typeof a==='string') a=JSON.parse(a);
var counts={LIB:0,TRACK:0,HOLE:0,VIA:0,PAD:0};
(a.shape||[]).forEach(function(z){var k=z.split('~')[0];if(k in counts)counts[k]++;counts.PAD+=(z.match(/PAD~/g)||[]).length});
fetch(url+'/count',{method:'POST',body:JSON.stringify(counts)});
},3000);
}).catch(function(e){alert('SG12B: '+String(e))});
})();""".replace('URL_HERE',json.dumps(url))
    (BOARD/'载入新画布.js').write_text(js,encoding='utf8')
    STATE.update(phase='waiting',expected=expectation,editor='JLCEDA Standard 6.5.51',mode='api.applySource/createNew')
    Thread(target=server.serve_forever,daemon=True).start()
    return STATE
@M.tool()
def active_board_status()->dict:
    """Counts reported by the editor. A staged file alone is never a verified opening."""
    return STATE
@M.tool()
def stage_offline()->dict:
    """Write a self-contained editor extension file and a count-only inspector. No network needed."""
    meta=inspect_board()
    data=(BOARD/'SG12B.json').read_bytes().decode('utf8')
    assert hashlib.sha256(data.encode('utf8')).hexdigest()==meta['sha256']
    body="""var a=api('getSource',{type:'compress'});
if(typeof a==='string')a=JSON.parse(a);
var counts={LIB:0,TRACK:0,HOLE:0,VIA:0,PAD:0};
(a.shape||[]).forEach(function(z){var k=z.split('~')[0];if(k in counts)counts[k]++;counts.PAD+=(z.match(/PAD~/g)||[]).length});
alert('SG12B counts '+JSON.stringify(counts));"""
    cmd="api('applySource',{source:"+json.dumps(data,ensure_ascii=True)+",createNew:true});"
    (BOARD/'SG12B-Offline.js').write_text("(function(){"+cmd+"setTimeout(function(){"+body+"},2200);})();",encoding='utf8')
    (BOARD/'SG12B-Verify.js').write_text("(function(){"+body+"})();",encoding='utf8')
    return dict(meta,mode='offline',phase='staged',file='SG12B-Offline.js')
if __name__=='__main__':M.run(transport='stdio')

