"""Register the MCP and skill in this project only. Never edit account or global trust settings."""
from pathlib import Path
from hashlib import sha256
import json,os,sys,tomllib,shutil
HERE=Path(__file__).resolve().parent
HOME=HERE.parent
KEY='lceda-board-workflow'
def install():
    if not (HOME/'06-拾光L蓝牙版/设计/requirements.json').is_file():
        raise ValueError('Place this script in the SG12L workspace')
    exe=Path(sys.executable).resolve()
    if not exe.is_relative_to((HOME/'_work/sgl/toolpy').resolve()):raise ValueError('Use the project Python environment')
    target=HOME/'.codex'/'config.toml'
    if not target.resolve().is_relative_to(HOME):raise ValueError('Unexpected project config path')
    target.parent.mkdir(exist_ok=True)
    raw=target.read_text(encoding='utf-8-sig')if target.exists()else''
    old=tomllib.loads(raw)
    entry={'command':str(exe),'args':['-X','utf8','-B',str(HERE/'server.py')],'cwd':str(HERE),'startup_timeout_sec':90,'tool_timeout_sec':3600}
    if KEY in old.get('mcp_servers',{}):
        if old['mcp_servers'][KEY]!=entry:raise ValueError('Existing MCP definition differs. Preserve it and use agent.py for this session.')
    else:
        add=('\n' if raw else '')+'[mcp_servers.'+KEY+']\n'+''.join(k+' = '+json.dumps(v,ensure_ascii=False)+'\n' for k,v in entry.items())
        if tomllib.loads(raw+add)['mcp_servers'][KEY]!=entry:raise ValueError('Bad project MCP definition')
        with target.open('a',encoding='utf8') as fp:fp.write(add)
    sk=HERE/'skill'/KEY;local=HOME/'.agents/skills'/KEY
    for file in sk.rglob('*'):
        if not file.is_file():continue
        dest=local/file.relative_to(sk)
        if not dest.resolve().is_relative_to(HOME):raise ValueError('Unexpected destination')
        if dest.exists() and dest.read_bytes()!=file.read_bytes():raise ValueError('Existing skill has edits '+str(dest))
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            with dest.open('xb')as fp:fp.write(file.read_bytes())
    print(KEY,'project-local',target,local)
if __name__=='__main__':install()
