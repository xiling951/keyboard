from sg_link import ClientSession, StdioServerParameters, stdio_client, asyncio, sys, json, Path,AUDIT
async def main():
    srv=StdioServerParameters(command=sys.executable,args=['-B',str(Path(__file__).with_name('sg_mcp.py'))])
    async with stdio_client(srv) as (r,w):
        async with ClientSession(r,w) as c:
            res=await c.initialize()
            a=await c.call_tool('stage_offline',{})
            if a.isError:raise RuntimeError(a.content)
            data=dict(server=res.serverInfo.name,protocol=res.protocolVersion,**(a.structuredContent or json.loads(a.content[0].text)))
            print(data)
            (AUDIT/'MCP-offline.json').write_text(json.dumps(data,indent=2),encoding='utf8')
if __name__=='__main__':asyncio.run(main())
