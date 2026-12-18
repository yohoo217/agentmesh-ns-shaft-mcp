const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'agentmesh-ui-probe-'));
try {
  for (const provider of ['muse_ui', 'gemini_ui']) {
    const result = spawnSync('node', [path.join(root, 'ui_worker.js'), 'probe', provider, path.join(temp, provider)], {
      cwd: root, encoding: 'utf8', timeout: 45000
    });
    if (result.error || result.status !== 0) throw Error(String(result.error || result.stderr));
    const data = JSON.parse(result.stdout);
    console.log(provider + ' ' + data.status + ' ' + (data.url || ''));
    if (!['ready', 'login_required'].includes(data.status)) throw Error(data.message || 'Probe failed');
  }
} finally {
  fs.rmSync(temp, { recursive: true, force: true });
}
