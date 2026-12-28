"""JLCEDA Pro built-in stdio MCP. Local named-pipe application bridge. No open HTTP service."""
import asyncio,datetime,hashlib,logging,json,os,sys
from pathlib import Path
from contextlib import AsyncExitStack
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
BASE=Path(__file__).resolve().parents[1]
TMP=BASE/'_work'/'sgl'
EXE=Path(os.getenv('LCEDA_PRO_EXE',str(Path(os.environ.get('LOCALAPPDATA',''))/'SG12L-build/LCEDA-4.1.128/app/lceda-pro.exe')))
PINNED_EXE_SHA256='2093e35d77eab5b10e05f507fc5822de8893c30f8457a22c81793afbf068a3e5'
def validate_client(path):
    if not path.is_file():raise FileNotFoundError(path)
    with path.open('rb')as source:
        if hashlib.file_digest(source,'sha256').hexdigest()!=PINNED_EXE_SHA256:
            raise ValueError('Unexpected Pro binary. Verify the signed build with bootstrap.ps1.')
# A blank line precedes the first response from 4.1.128 on Windows.
class EmptyLine(logging.Filter):
    def filter(self,record):
        return not (record.getMessage().startswith('Failed to parse JSONRPC message') and record.exc_info and "input_value='\\r'" in str(record.exc_info[1]))
logging.getLogger("mcp.client.stdio").addFilter(EmptyLine())
class NativeMCP:
    async def __aenter__(self):
        self.stack=AsyncExitStack()
        validate_client(EXE)
        (TMP/'runs').mkdir(parents=True,exist_ok=True)
        err=self.stack.enter_context((TMP/'runs/native-stdio.log').open('a',encoding='utf8'))
        st=StdioServerParameters(command=str(EXE),args=['--mcp','stdio'],cwd=str(EXE.parent),env=dict(os.environ))
        try:
            r,w=await self.stack.enter_async_context(stdio_client(st,errlog=err))
            self.cli=await self.stack.enter_async_context(ClientSession(r,w,read_timeout_seconds=datetime.timedelta(seconds=240)))
            resp=await self.cli.initialize()
            self.identity=resp.serverInfo.name+' '+resp.serverInfo.version
            names={q.name for q in (await self.cli.list_tools()).tools}
            if resp.serverInfo.name!='JLCEDA Pro' or not {'lceda-pro.help','lceda-pro.call'}.issubset(names):
                raise RuntimeError('Unexpected MCP service')
            self.helped={}
            self.helped['']=await self.request('help',{})
            return self
        except BaseException:
            await self.stack.aclose()
            raise
    async def __aexit__(self,*exc):
        await self.stack.aclose()
    async def request(self,verb,args):
        res=await self.cli.call_tool('lceda-pro.'+verb,args)
        body='\n'.join(v.text for v in res.content if hasattr(v,'text'))
        try:obj=json.loads(body) if body else res.structuredContent
        except ValueError:obj=body
        if res.isError or (isinstance(obj,dict)and obj.get('ok')==False):
            raise RuntimeError('MCP '+args.get('path','')+' '+str(obj)[:930])
        return obj
    async def help(self,path):
        if path not in self.helped:self.helped[path]=await self.request('help',{'path':path})
        return self.helped[path]
    async def call(self,path,/,**kw):
        await self.help(path)
        obj=await self.request('call',{'path':path,'input':kw})
        return obj.get('data',obj)if isinstance(obj,dict)else obj
    async def invoke(self,session,code,args=None,timeout=120000):
        payload={'session':str(session),'code':code,'timeout':timeout}
        if args:payload['args']=json.dumps(args,ensure_ascii=False,separators=(',',':'))
        return await self.call('invoke',**payload)

