"""Read account quotas through the official local CLIs."""
import datetime
import json
import os
import select
import subprocess
import time


def codex_quota(env):
    with subprocess.Popen(
        ['codex', 'app-server', '--listen', 'stdio://'],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        env=env,
    ) as process:
        deadline = time.monotonic() + 15
        buffer = b''

        def send(message):
            process.stdin.write(json.dumps(message).encode() + b'\n')
            process.stdin.flush()

        def receive(request_id):
            nonlocal buffer
            while True:
                if b'\n' in buffer:
                    line, buffer = buffer.split(b'\n', 1)
                    message = json.loads(line)
                    if message.get('id') == request_id and 'method' not in message:
                        if 'error' in message:
                            raise ValueError('Codex 未回傳帳號額度')
                        return message.get('result', {})
                    continue
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                    raise ValueError('Codex 額度查詢逾時')
                chunk = os.read(process.stdout.fileno(), 8192)
                if not chunk:
                    raise ValueError('Codex 額度查詢未完成')
                buffer += chunk

        try:
            send({'id': 1, 'method': 'initialize',
                  'params': {'clientInfo': {'name': 'agentmesh', 'version': '0.1.0'}}})
            receive(1)
            send({'method': 'initialized'})
            send({'id': 2, 'method': 'account/rateLimits/read'})
            limits = receive(2).get('rateLimits') or {}
        finally:
            if process.poll() is None:
                process.kill()

    rows = []
    for key, label in (('primary', '主要額度'), ('secondary', '次要額度')):
        window = limits.get(key) or {}
        used = window.get('usedPercent')
        if type(used) not in (int, float) or not 0 <= used <= 100:
            continue
        minutes = window.get('windowDurationMins')
        reset = window.get('resetsAt')
        duration = f'{minutes} 分鐘' if type(minutes) is int and minutes > 0 else label
        line = f'{duration}額度剩餘 {100 - used:g}%'
        if type(reset) is int and 0 < reset < 253402214400:
            local_time = datetime.datetime.fromtimestamp(reset).astimezone()
            line += f'，{local_time:%m/%d %H:%M %Z} 重置'
        rows.append(line)
    if not rows:
        raise ValueError('Codex 未提供可顯示的帳號額度')
    return '\n'.join(rows)


def read_quota(provider):
    env = {key: value for key, value in os.environ.items()
           if not any(part in key.upper() for part in ('API_KEY', 'TOKEN', 'SECRET', 'PASSWORD'))}
    for key in ('OPENAI_BASE_URL', 'OPENAI_API_BASE'):
        env.pop(key, None)
    if provider == 'codex':
        return codex_quota(env)
    if provider == 'agy':
        result = subprocess.run(
            ['agy', 'usage'], env=env, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=20,
        )
        if result.returncode or not result.stdout.strip():
            raise ValueError('Antigravity 未回傳帳號額度')
        return result.stdout.strip()[:8000]
    raise ValueError('此工具沒有可讀取的帳號額度')
