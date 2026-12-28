"""Local, project-scoped MCP client. Use the same server as a stdio agent tool or with this client."""
import asyncio,sys,json,os
from pathlib import Path
from datetime import timedelta
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
HERE=Path(__file__).resolve().parent
async def run(name,args):
    env=dict(os.environ, PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
    env.pop('PYTHONPATH',None)
    srv=StdioServerParameters(command=sys.executable,args=['-X','utf8','-B',str(HERE/'server.py')],env=env,cwd=str(HERE))
    async with stdio_client(srv) as (r,w):
        async with ClientSession(r,w,read_timeout_seconds=timedelta(minutes=60)) as c:
            init=await c.initialize()
            if name=='tools':
                return {'mcp':init.serverInfo.name,'protocol':init.protocolVersion,'tools':[t.name for t in (await c.list_tools()).tools]}
            res=await c.call_tool(name,args)
            if res.isError:return {'ok':False,'error':res.content[0].text[-1700:]}
            return res.structuredContent if res.structuredContent is not None else json.loads(res.content[0].text)
if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    params={}
    for arg in sys.argv[2:]:
        k,sep,v=arg.partition('=')
        if not sep:raise SystemExit('expected key=value')
        if k in {'stack','tag','revision','variant','stage','action','kind'}:
            params[k]=v;continue
        try:params[k]=json.loads(v)
        except ValueError:params[k]=v
    a=asyncio.run(run(sys.argv[1] if len(sys.argv)>1 else 'tools',params))
    print(json.dumps(a,ensure_ascii=False,indent=2))
    if a.get('ok')==False:sys.exit(1)

