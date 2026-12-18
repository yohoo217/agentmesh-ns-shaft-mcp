#!/usr/bin/env node
/* Browser adapter for user-initiated text tasks. It never reads browser credentials. */
const fs = require('node:fs');
const { spawn } = require('node:child_process');
const { chromium } = require('playwright');

const [mode, provider, profile, testUrl] = process.argv.slice(2);
const sites = {
  muse_ui: 'https://muse.ai/',
  gemini_ui: 'https://gemini.google.com/app',
  dot_ui: 'https://chatgpt.com/dots'
};
const replySelectors = {
  muse_ui: ['[aria-label^="Assistant message"]', '[data-testid="assistant-message"]'],
  gemini_ui: ['model-response .markdown', '.model-response-text', 'model-response'],
  dot_ui: ['[data-message-author-role="assistant"]', '[data-testid="assistant-message"]']
};
const composerSelectors = [
  '[role="textbox"][contenteditable="true"]',
  'textarea:not([disabled])',
  '[contenteditable="true"][data-lexical-editor]',
  '.ql-editor[contenteditable="true"]'
];

function emit(value) { process.stdout.write(JSON.stringify(value) + '\n'); }
async function input() {
  let data = '';
  for await (const chunk of process.stdin) data += chunk;
  return JSON.parse(data);
}
async function findComposer(page) {
  for (const selector of composerSelectors) {
    const item = page.locator(selector).last();
    if (await item.count() && await item.isVisible()) return item;
  }
  return null;
}
async function waitForComposer(page) {
  const deadline = Date.now() + 12000;
  while (Date.now() < deadline) {
    const composer = await findComposer(page);
    if (composer) return composer;
    await page.waitForTimeout(500);
  }
  return null;
}
async function lastReply(page) {
  for (const selector of replySelectors[provider]) {
    const items = page.locator(selector);
    if (await items.count()) {
      const value = (await items.last().innerText()).trim();
      if (value) return value;
    }
  }
  return '';
}
function officialPage(url) {
  const parsed = new URL(url);
  if (parsed.protocol !== 'https:' || parsed.hostname !== new URL(sites[provider]).hostname) return false;
  return provider !== 'dot_ui' || /^\/dots\/(?!home(?:\/|$))[^/]+/.test(parsed.pathname);
}
function verificationPage(url) {
  const parsed = new URL(url);
  return parsed.searchParams.has('__cf_chl_rt_tk') || parsed.hostname === 'challenges.cloudflare.com';
}
async function main() {
  if (!sites[provider] || !profile || !['connect', 'probe', 'run'].includes(mode)) {
    emit({ status: 'error', message: 'Invalid browser worker arguments' });
    return;
  }
  fs.mkdirSync(profile, { recursive: true, mode: 0o700 });
  let context, submitted = false;
  try {
    if (mode === 'connect') {
      const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
      if (!fs.existsSync(chrome)) throw Error('Google Chrome is not installed at the expected location');
      const browser = spawn(chrome, [
        `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check', sites[provider]
      ], { stdio: 'ignore' });
      await new Promise((resolve, reject) => {
        browser.once('spawn', resolve);
        browser.once('error', reject);
      });
      emit({ status: 'opened', url: sites[provider] });
      await new Promise(resolve => browser.once('exit', resolve));
      return;
    }
    context = await chromium.launchPersistentContext(profile, {
      channel: 'chrome', chromiumSandbox: true, headless: mode !== 'connect', viewport: { width: 1200, height: 850 },
      args: ['--no-first-run', '--no-default-browser-check']
    });
    const page = context.pages()[0] || await context.newPage();
    await page.goto(testUrl || sites[provider], { waitUntil: 'domcontentloaded', timeout: 30000 });
    if (mode === 'probe') {
      if (verificationPage(page.url())) { emit({ status: 'verification_required' }); return; }
      const composer = await waitForComposer(page);
      emit({ status: composer && (testUrl || officialPage(page.url())) ? 'ready' : 'login_required', url: page.url() });
      return;
    }
    const task = await input();
    if (!task.prompt || !task.task_id) throw Error('Missing task prompt or ID');
    if (verificationPage(page.url())) { emit({ status: 'verification_required' }); return; }
    if (!testUrl && !officialPage(page.url())) { emit({ status: 'login_required', url: page.url() }); return; }
    const composer = await waitForComposer(page);
    if (!composer) { emit({ status: 'login_required', url: page.url() }); return; }
    const beforeReply = await lastReply(page);
    await composer.fill(task.prompt);
    const send = page.getByRole('button', { name: /^(Send|Submit|傳送|送出)( message)?$/i }).last();
    if (await send.count() && await send.isVisible() && await send.isEnabled()) await send.click();
    else await composer.press('Enter');
    submitted = true;
    let previous = '', stable = 0;
    const deadline = Date.now() + 120000;
    while (Date.now() < deadline) {
      await page.waitForTimeout(1500);
      const specific = await lastReply(page);
      const current = specific && specific !== beforeReply ? specific : '';
      if (current && current === previous) stable++; else stable = 0;
      previous = current;
      const stop = page.getByRole('button', { name: /^(Stop|Stop response|停止|停止生成)$/i }).last();
      const generating = await stop.count() && await stop.isVisible();
      if (current && stable >= 4 && !generating) {
        emit({ status: 'ok', response: current.slice(0, 50000), url: page.url() });
        return;
      }
    }
    emit({ status: 'uncertain', message: 'No stable response was captured after submission', url: page.url() });
  } catch (error) {
    emit({ status: submitted ? 'uncertain' : 'error', message: String(error).slice(0, 500), url: sites[provider] });
  } finally {
    if (context) await context.close().catch(() => {});
  }
}
main().catch(error => emit({ status: 'error', message: String(error).slice(0, 500) }));
