"""Offline, scripted tool-calling demonstration; no external model is called."""
import asyncio
import json
import os
import sys
from pathlib import Path

from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh import Mesh


class ScriptedToolModel(FakeMessagesListChatModel):
    """A deterministic test double, not a real model or autonomous planner."""
    def bind_tools(self, tools, **kwargs):
        return self


async def main():
    default_home = ROOT / '.agentmesh'
    if (default_home / 'live-state' / 'mesh.db').exists():
        default_home = default_home / 'live-state'
    mesh = Mesh(Path(os.environ.get('AGENTMESH_HOME', default_home)))
    ticket = mesh.create_tracking_ticket('模擬環境策略比較（腳本示範）', 'other', 'NS-SHAFT MCP', 'tracking_progress', '執行 LangChain 與 MCP 示範。')
    try:
        client = MultiServerMCPClient({'shaft': {'transport': 'stdio', 'command': sys.executable, 'args': [str(ROOT / 'shaft_mcp' / 'server.py')]}})
        tools = await client.get_tools()
        model = ScriptedToolModel(responses=[AIMessage(content='', tool_calls=[
            {'name': 'evaluate_strategy', 'args': {'strategy': 'random', 'episodes': 10, 'seed': 42}, 'id': 'random'},
            {'name': 'evaluate_strategy', 'args': {'strategy': 'rule', 'episodes': 10, 'seed': 42}, 'id': 'rule'},
        ]), AIMessage(content='腳本示範完成；請檢查工具結果。')])
        agent = create_agent(model, tools)
        result = await agent.ainvoke({'messages': [{'role': 'user', 'content': '比較 random 與 rule。'}]})
        observations = [{'tool_call_id': m.tool_call_id, 'content': m.content} for m in result['messages'] if isinstance(m, ToolMessage)]
        if len(observations) != 2 or any(m.status == 'error' for m in result['messages'] if isinstance(m, ToolMessage)):
            raise RuntimeError('Tool calls did not both succeed')
        output = {'ticket_id': ticket, 'model': 'scripted test double', 'tool_results': observations}
        text = json.dumps(output, ensure_ascii=False, indent=2)
        mesh.save_tracking(ticket, 'tracking_check', '腳本模型示範已完成；工具結果（需人工檢查）：\n' + text[:3700])
        print(text)
    except Exception as exc:
        mesh.save_tracking(ticket, 'tracking_attention', f'示範失敗：{exc}')
        raise
    finally:
        mesh.db.close()


if __name__ == '__main__':
    asyncio.run(main())
