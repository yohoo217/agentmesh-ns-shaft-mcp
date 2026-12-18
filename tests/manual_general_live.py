"""Explicit live verification of general tasks through the local dashboard."""
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from agentmesh import Mesh

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT / '.agentmesh' / 'live-state'
URL = 'http://127.0.0.1:8766'


def main():
    mesh = Mesh(HOME)
    try:
        for provider in ('codex', 'agy'):
            if mesh.count(provider) >= mesh.config['daily_calls'][provider]:
                print(f'SKIP {provider}: local daily cap reached', flush=True)
                continue
            page = urllib.request.urlopen(URL, timeout=5).read().decode()
            token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)

            def post(action, task='', **fields):
                body = urllib.parse.urlencode({'csrf': token, 'action': action, 'id': task, **fields}).encode()
                return urllib.request.urlopen(urllib.request.Request(URL + '/action', data=body), timeout=15).read().decode()

            marker = 'AGENTMESH_GENERAL_' + provider.upper() + '_READY'
            goal = f'Reply with exactly {marker}. Do not inspect files, use tools, or modify anything.'
            created = post('new', kind='general', provider=provider, goal=goal)
            if '錯誤：' in created:
                raise RuntimeError('Ticket creation failed for ' + provider)
            match = re.search(r'已建立一般任務 ([0-9a-f]{12})', created)
            if not match:
                raise RuntimeError('Ticket ID was not returned for ' + provider)
            task = dict(mesh.get(match.group(1)))
            if task['role'] != 'assistant' or task['provider'] != provider or task['repo']:
                raise AssertionError('General ticket was not created as requested')
            print(f'CREATED {provider} {task["id"]}', flush=True)
            started = post('run', task['id'], live='1')
            if '錯誤：' in started:
                raise RuntimeError('Live run was rejected for ' + provider)
            for _ in range(120):
                state = mesh.get(task['id'])['state']
                if state in ('review', 'failed'):
                    break
                time.sleep(1)
            record = mesh.get(task['id'])
            print(f'RESULT {provider} state={record["state"]} actual={record["actual"]} mode={record["mode"]}', flush=True)
            print('RESPONSE ' + record['result'][:500].replace('\n', ' '), flush=True)
            if record['state'] != 'review' or record['actual'] != provider or record['mode'] != 'live' or marker not in record['result']:
                raise AssertionError('Live general task did not return the expected result')
            print(f'PASS {provider} general task without Git', flush=True)
    finally:
        mesh.db.close()


if __name__ == '__main__':
    main()
