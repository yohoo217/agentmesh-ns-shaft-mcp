const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const root = path.resolve(__dirname, '..');
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'agentmesh-ui-test-'));
function run(pageName) {
  const fixture = pathToFileURL(path.join(__dirname, 'fixtures', pageName)).href;
  const profile = path.join(temp, pageName.replace('.html', ''));
  const result = spawnSync('node', [path.join(root, 'ui_worker.js'), 'run', 'muse_ui', profile, fixture], {
    cwd: root, input: JSON.stringify({ prompt: 'TEST', task_id: 'fixture' }), encoding: 'utf8', timeout: 45000
  });
  if (result.error || result.status !== 0) throw Error(String(result.error || result.stderr));
  return JSON.parse(result.stdout);
}
try {
  const ready = run('chat.html');
  if (ready.status !== 'ok' || ready.response !== 'FIXTURE_REPLY_FOR_TEST') throw Error(JSON.stringify(ready));
  const login = run('login.html');
  if (login.status !== 'login_required') throw Error(JSON.stringify(login));
  console.log('PASS: browser worker captured a reply and detected a login screen');
} finally {
  fs.rmSync(temp, { recursive: true, force: true });
}
