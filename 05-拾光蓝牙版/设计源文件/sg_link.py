"""Launch with python sg_link.py. Use Advanced > Extensions > Run Script in the Standard editor."""
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import asyncio,sys,time,json
from dim import *
async def main():
    log=AUDIT/'MCP-session.json'
    async with stdio_client(StdioServerParameters(command=sys.executable,args=['-B',str(Path(__file__).with_name('sg_mcp.py'))])) as (r,w):
        async with ClientSession(r,w) as c:
            res=await c.initialize()
            meta=dict(server=res.serverInfo.name,protocol=res.protocolVersion,tools=[t.name for t in (await c.list_tools()).tools])
            for name in ['inspect_board','begin_new_board']:
                data=await c.call_tool(name,{})
                if data.isError:raise RuntimeError(data.content)
            prev=''
            for _ in range(480):
                data=await c.call_tool('active_board_status',{})
                state=data.structuredContent or json.loads(data.content[0].text)
                if state['phase']!=prev:
                    prev=state['phase'];print(prev,flush=True)
                    log.write_text(json.dumps(dict(**meta,**state),indent=2),encoding='utf8')
                if prev=='verified' or (BOARD/'close.session').exists():break
                await asyncio.sleep(2)
if __name__=='__main__':asyncio.run(main())

