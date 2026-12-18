"""Exercise the local dashboard without making vendor model calls."""
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


def main():
    with tempfile.TemporaryDirectory() as temp:
        root = pathlib.Path(temp)
        state = root / 'state'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}'
        process = subprocess.Popen([sys.executable, 'agentmesh.py', '--home', str(state), 'dashboard', '--port', str(port)],
                                   cwd=pathlib.Path(__file__).resolve().parents[1], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            for _ in range(50):
                try:
                    page = urllib.request.urlopen(url + '/new-ticket', timeout=1).read().decode()
                    break
                except urllib.error.URLError:
                    time.sleep(0.1)
            else:
                raise RuntimeError('Dashboard did not start: ' + process.stderr.read())
            token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)

            def post(action, task='', **fields):
                data = urllib.parse.urlencode({'csrf': token, 'action': action, 'id': task, **fields}).encode()
                return urllib.request.urlopen(urllib.request.Request(url + '/action', data=data), timeout=10).read().decode()

            try:
                urllib.request.urlopen(urllib.request.Request(url + '/action', data=b'action=new'), timeout=3)
                raise AssertionError('Missing form token was accepted')
            except urllib.error.HTTPError as error:
                assert error.code == 403, error.code
            def get(path):
                return urllib.request.urlopen(url + path, timeout=3).read().decode()

            page = post('new', title='Dashboard tracking', source='Muse', project='Research',
                        notes='First observation', state='tracking_todo')
            ticket = re.search(r'單號 ([a-f0-9]+)', page).group(1)
            assert 'First observation' in page
            assert 'Dashboard tracking' in page
            assert 'data-project="Research"' in get('/')
            assert 'data-lane="todo"' in get('/')
            page = post('tracking_status', ticket, return_ticket=ticket, panel='1',
                        state='tracking_waiting', notes='Awaiting an email')
            assert 'Awaiting an email' in page and 'ticket-embedded' in page
            assert 'data-lane="progress"' in get('/')
            post('complete_ticket', ticket)
            assert 'Dashboard tracking' in get('/?view=done')
            post('delete_ticket', ticket, confirmed='1')
            assert 'Dashboard tracking' in get('/?view=trash')
            post('restore_ticket', ticket)
            assert 'Dashboard tracking' in get('/?view=done')
            for operation in (lambda: get('/tools'), lambda: post('run', ticket),
                              lambda: post('reassign', ticket)):
                try:
                    operation()
                    raise AssertionError('Retired dashboard endpoint was accepted')
                except urllib.error.HTTPError as error:
                    assert error.code == 404, error.code
            print('PASS: tracking ticket created, updated, completed, deleted, and restored')
            print('PASS: missing form token returned HTTP 403 and retired dispatch routes returned HTTP 404')
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == '__main__':
    main()
