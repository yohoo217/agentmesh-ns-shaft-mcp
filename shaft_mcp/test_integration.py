import asyncio
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from langchain_mcp_adapters.client import MultiServerMCPClient

ROOT = Path(__file__).resolve().parents[1]


class IntegrationTest(unittest.IsolatedAsyncioTestCase):
    async def test_mcp_discovery_and_reproducibility(self):
        client = MultiServerMCPClient({'shaft': {'transport': 'stdio', 'command': sys.executable, 'args': [str(ROOT / 'shaft_mcp' / 'server.py')]}})
        tools = {t.name: t for t in await client.get_tools()}
        self.assertEqual(set(tools), {'list_strategies', 'evaluate_strategy'})
        args = {'strategy': 'random', 'episodes': 3, 'seed': 42}
        first = await tools['evaluate_strategy'].ainvoke(args)
        second = await tools['evaluate_strategy'].ainvoke(args)
        self.assertEqual(json.loads(first[0]['text']), json.loads(second[0]['text']))
        invalid = await tools['evaluate_strategy'].ainvoke({'strategy': 'random', 'episodes': 101, 'seed': 0})
        self.assertIn('validation error', invalid[0]['text'])

    async def test_demo_records_ticket(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, AGENTMESH_HOME=home)
            p = subprocess.run([sys.executable, str(ROOT / 'shaft_mcp' / 'demo.py')], env=env, capture_output=True, text=True, timeout=60, check=True)
            output = json.loads(p.stdout)
            self.assertEqual(output['model'], 'scripted test double')
            self.assertEqual(len(output['tool_results']), 2)
            import sqlite3
            with sqlite3.connect(Path(home) / 'mesh.db') as db:
                self.assertEqual(db.execute('select status from ticket_notes where ticket_id=?', (output['ticket_id'],)).fetchone()[0], 'tracking_check')


class LiveEventTest(unittest.TestCase):
    def test_requires_both_successful_evaluations_and_answer(self):
        sys.path.insert(0, str(ROOT / 'shaft_mcp'))
        from live import analyze_events

        def call(strategy, status='completed', episodes=3):
            return {'type': 'item.completed', 'item': {'type': 'mcp_tool_call', 'server': 'shaft', 'tool': 'evaluate_strategy', 'status': status, 'error': None, 'arguments': {'strategy': strategy, 'episodes': episodes, 'seed': 42}, 'result': {'content': [{'type': 'text', 'text': json.dumps({'strategy': strategy, 'episodes': episodes, 'seed': 42, 'runs': [{}] * episodes})}]}}}
        answer = {'type': 'item.completed', 'item': {'type': 'agent_message', 'phase': 'final_answer', 'text': 'Done'}}
        encode = lambda events: '\n'.join(map(json.dumps, events))
        valid = [call('random'), call('rule'), answer]
        self.assertEqual(analyze_events(encode(valid))[0], 'Done')
        for invalid in ([valid[0], answer], [call('random'), call('rule', 'failed'), answer], [call('random'), call('rule', episodes=4), answer], valid[:2]):
            with self.assertRaises(ValueError):
                analyze_events(encode(invalid))


class WorkerReservationTest(unittest.TestCase):
    def test_limit_and_running_worker_block_without_invoking_codex(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / 'shaft_mcp'))
        from live import run_codex
        from agentmesh import Mesh, day
        with tempfile.TemporaryDirectory() as home:
            mesh = Mesh(home)
            ticket = mesh.create_tracking_ticket('test', 'codex', 'test', 'tracking_progress', '')
            context = {'home': Path(home), 'ticket': ticket, 'episodes': 3, 'seed': 42, 'output_path': Path(home) / 'out'}
            cap = mesh.config['daily_calls']['codex']
            for _ in range(cap):
                mesh.db.execute("INSERT INTO runs(task,provider,day,status,mode) VALUES(?,?,?,?,?)", (ticket, 'codex', day(), 'review', 'live'))
            mesh.db.commit()
            with patch('live.subprocess.run') as invoke:
                with self.assertRaisesRegex(ValueError, 'limit'):
                    run_codex(context)
                invoke.assert_not_called()
            mesh.db.execute('DELETE FROM runs')
            mesh.db.execute("UPDATE tasks SET state='running' WHERE id=?", (ticket,))
            mesh.db.commit()
            with patch('live.subprocess.run') as invoke:
                with self.assertRaisesRegex(ValueError, 'running'):
                    run_codex(context)
                invoke.assert_not_called()
            mesh.db.close()
