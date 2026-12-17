const { chromium } = require('/Users/han/.npm/_npx/31e32ef8478fbf80/node_modules/playwright');
const fs = require('fs');
const path = require('path');
const env = {};
for (const line of fs.readFileSync('/Users/han/github/vega/.env', 'utf8').split('\n')) {
  const m = line.match(/^([A-Z0-9_]+)=(.*)$/); if (m) env[m[1]] = m[2].replace(/^['"]|['"]$/g, '');
}
const tok = (() => { let t = fs.readFileSync('/tmp/vega_tok','utf8').trim(); if (t.startsWith('{')) t = JSON.parse(t).token || JSON.parse(t).access_token; return t; })();
const BASE = 'http://127.0.0.1:8180';
const OUT = '/Users/han/github/vega/e2e-evidence/ui-after-2026-12-17';
const EXE = '/Users/han/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell';
const authInit = `(() => { try { if (location.origin === '${BASE}') { localStorage.setItem('vega_token', ${JSON.stringify(tok)}); localStorage.setItem('vega_admin','1'); localStorage.setItem('vega_me','1'); localStorage.setItem('vega_user','admin'); } } catch(e) {} })();`;
const out = {};

async function newPage(browser, opts = {}) {
  const ctx = await browser.newContext({ viewport: opts.viewport || { width: 1440, height: 900 }, locale: opts.locale || 'zh-CN' });
  if (opts.lang) await ctx.addInitScript(`try{localStorage.setItem('vega_lang', ${JSON.stringify(opts.lang)});}catch(e){}`);
  if (!opts.noAuth) await ctx.addInitScript(authInit);
  const page = await ctx.newPage();
  const reqs = [], errs = [], failed = [];
  page.on('request', r => { if (r.url().includes('/api/')) reqs.push(r.method() + ' ' + r.url().replace(BASE, '').replace('http://localhost:8100', ':8100')); });
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 160)); });
  page.on('pageerror', e => errs.push('PAGEERR ' + String(e).slice(0, 160)));
  page.on('response', r => { if (r.status() >= 400) failed.push(r.status() + ' ' + r.url().replace(BASE, '').slice(0, 100)); });
  return { ctx, page, reqs, errs, failed };
}

(async () => {
  const browser = await chromium.launch({ executablePath: EXE, args: ['--no-proxy-server'] });

  // 1) Tasks table DOM detail
  {
    const { ctx, page } = await newPage(browser);
    await page.goto(BASE + '/tasks', { waitUntil: 'load' });
    await page.waitForTimeout(2000);
    out.tasksTable = await page.evaluate(() => {
      const tables = [...document.querySelectorAll('table')].map((t, i) => {
        const r = t.getBoundingClientRect();
        const p = t.parentElement; const pr = p.getBoundingClientRect(); const pcs = getComputedStyle(p);
        return { i, tableW: Math.round(r.width), tableSW: t.scrollWidth, parentW: Math.round(pr.width), parentSW: p.scrollWidth, parentOverflowX: pcs.overflowX, rows: t.querySelectorAll('tbody tr').length };
      });
      const ths = [...document.querySelectorAll('table thead th')].map(th => ({ text: th.innerText.trim(), w: Math.round(th.getBoundingClientRect().width), sw: th.scrollWidth }));
      const firstRow = [...document.querySelectorAll('table tbody tr:first-child td')].map(td => ({ text: td.innerText.trim().slice(0, 40), w: Math.round(td.getBoundingClientRect().width), sw: td.scrollWidth }));
      const scrollers = [...document.querySelectorAll('*')].filter(e => ['auto', 'scroll'].includes(getComputedStyle(e).overflowX) && e.scrollWidth > e.clientWidth + 2).map(e => ({ cls: (e.className || '').toString().slice(0, 60), sw: e.scrollWidth, cw: e.clientWidth }));
      return { tables, ths, firstRow, scrollers, docScrollW: document.documentElement.scrollWidth, innerW: window.innerWidth };
    });
    await page.screenshot({ path: path.join(OUT, 'check-tasks-table.png') });
    await ctx.close();
  }

  // 2) Sidebar visible items at 1440x900 + document.title per route
  {
    const { ctx, page } = await newPage(browser);
    await page.goto(BASE + '/workbench', { waitUntil: 'load' });
    await page.waitForTimeout(1800);
    out.sidebar = await page.evaluate(() => {
      const links = [...document.querySelectorAll('aside a, nav a')].map(a => { const r = a.getBoundingClientRect(); return { text: a.innerText.trim().replace(/\s+/g, ' '), top: Math.round(r.top), bottom: Math.round(r.bottom), visible: r.top >= 0 && r.bottom <= window.innerHeight }; });
      const uniq = []; const seen = new Set();
      for (const l of links) { if (!seen.has(l.text) && l.text) { seen.add(l.text); uniq.push(l); } }
      return { count: uniq.length, visibleCount: uniq.filter(l => l.visible).length, items: uniq.map(l => l.text), hidden: uniq.filter(l => !l.visible).map(l => l.text) };
    });
    out.titles = {};
    for (const r of ['/workbench', '/reqs', '/tasks', '/qa', '/systems', '/nonexistent-xyz']) {
      await page.goto(BASE + r, { waitUntil: 'load' });
      await page.waitForTimeout(600);
      out.titles[r] = await page.title();
    }
    out.notFound = { url: page.url(), body: (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 220) };
    await page.screenshot({ path: path.join(OUT, 'check-404.png') });
    await ctx.close();
  }

  // 3) Login deep link: /tasks (no token) -> /login -> submit -> back to /tasks
  {
    const { ctx, page } = await newPage(browser, { noAuth: true });
    await page.goto(BASE + '/tasks', { waitUntil: 'load' });
    await page.waitForTimeout(800);
    const urlBefore = page.url();
    const loginFormShown = await page.locator('form').count();
    await page.fill('input[autocomplete="username"]', env.VEGA_ADMIN_USERNAME || 'admin');
    await page.fill('input[autocomplete="current-password"]', env.VEGA_ADMIN_PASSWORD || '');
    await Promise.all([page.waitForURL('**/tasks', { timeout: 10000 }).catch(() => {}), page.click('button[type="submit"]')]);
    await page.waitForTimeout(1800);
    out.loginDeepLink = { urlBefore, loginFormShown, urlAfter: page.url(), bodyHead: (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 100) };
    await page.screenshot({ path: path.join(OUT, 'check-login-deeplink-after.png') });
    await ctx.close();
  }

  // 4) ErrorState with mocked 500 + retry recovery
  const pages500 = [
    { route: '/workbench', pattern: '**/api/workbench', file: 'check-error-workbench' },
    { route: '/tasks', pattern: '**/api/dev-tasks', file: 'check-error-tasks' },
    { route: '/reqs', pattern: '**/api/requirements', file: 'check-error-reqs' },
    { route: '/systems', pattern: '**/api/systems', file: 'check-error-systems' },
  ];
  out.errors = {};
  for (const item of pages500) {
    const { ctx, page } = await newPage(browser);
    let mocked = true;
    await page.route(item.pattern, route => {
      if (route.request().method() !== 'GET') return route.continue();
      if (mocked) return route.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"服务器内部错误，请稍后重试","request_id":"e2e-test"}' });
      return route.continue();
    });
    await page.goto(BASE + item.route, { waitUntil: 'load' });
    await page.waitForTimeout(2200);
    const txt = (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ');
    const hasLoadFailed = /加载失败|Failed to load/.test(txt);
    const retryBtn = page.locator('button', { hasText: /重试|Retry/ }).first();
    const retryVisible = await retryBtn.isVisible().catch(() => false);
    const hasEmptyDa = /暂无进行中需求|暂无数据|暂无需求/.test(txt);
    await page.screenshot({ path: path.join(OUT, item.file + '.png') });
    mocked = false;
    if (retryVisible) {
      await retryBtn.click();
      await page.waitForTimeout(2000);
    }
    const txt2 = (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ');
    out.errors[item.route] = { hasLoadFailed, retryVisible, hasEmptyStateText: hasEmptyDa, afterRetryStillFailed: /加载失败|Failed to load/.test(txt2), afterRetryHead: txt2.slice(0, 150) };
    await ctx.close();
  }

  // 5) G6 chunk only when workbench has live requirements
  {
    const { ctx, page } = await newPage(browser);
    const g6 = [];
    page.on('request', r => { if (/preset-.*\.js/.test(r.url())) g6.push(r.url().split('/').pop()); });
    await page.goto(BASE + '/workbench', { waitUntil: 'load' });
    await page.waitForTimeout(2500);
    const liveText = (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 120);
    out.g6Live = { presetRequests: g6.length, files: [...new Set(g6)], liveText };
    await page.screenshot({ path: path.join(OUT, 'check-workbench-live.png') });
    await ctx.close();

    const { ctx: c2, page: p2 } = await newPage(browser);
    const g6b = [];
    p2.on('request', r => { if (/preset-.*\.js/.test(r.url())) g6b.push(r.url().split('/').pop()); });
    await p2.route('**/api/workbench', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ default_group_id: null, requirements: [] }) }));
    await p2.goto(BASE + '/workbench', { waitUntil: 'load' });
    await p2.waitForTimeout(2200);
    const emptyText = (await p2.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 160);
    out.g6Empty = { presetRequests: g6b.length, files: [...new Set(g6b)], emptyText };
    await p2.screenshot({ path: path.join(OUT, 'check-workbench-empty.png') });
    await c2.close();
  }

  // 6) /systems QA request count + url
  {
    const { ctx, page, reqs } = await newPage(browser);
    await page.goto(BASE + '/systems', { waitUntil: 'load' });
    await page.waitForTimeout(2500);
    const qaReqs = reqs.filter(r => r.includes(':8100'));
    out.systemsQa = { total: reqs.length, qaRequests: qaReqs, head: (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 140) };
    await ctx.close();
  }

  // 7) /qa/stats default system shows data
  {
    const { ctx, page } = await newPage(browser);
    await page.goto(BASE + '/qa/stats', { waitUntil: 'load' });
    await page.waitForTimeout(2600);
    const data = await page.evaluate(() => ({ text: document.body.innerText.replace(/\s+/g, ' ').slice(0, 500), selects: [...document.querySelectorAll('select')].map(s => ({ value: s.value, label: s.options[s.selectedIndex]?.text })) }));
    out.qaStats = data;
    await page.screenshot({ path: path.join(OUT, 'check-qa-stats.png') });
    await ctx.close();
  }

  // 8) EN mode QA pages: chrome Chinese residual check
  const enPages = ['/qa', '/qa/features', '/qa/tasks', '/qa/executions', '/qa/stats'];
  out.enMode = {};
  for (const route of enPages) {
    const { ctx, page } = await newPage(browser, { lang: 'en', locale: 'en-US' });
    await page.goto(BASE + route, { waitUntil: 'load' });
    await page.waitForTimeout(2400);
    const res = await page.evaluate(() => {
      const take = (sel) => [...document.querySelectorAll(sel)].map(e => e.innerText.trim().replace(/\s+/g, ' ')).filter(Boolean);
      const chrome = [...take('aside a'), ...take('h1'), ...take('h2'), ...take('button'), ...take('table th'), ...take('label')];
      const cjk = chrome.filter(t => /[\u4e00-\u9fff]/.test(t));
      const htmlLang = document.documentElement.lang;
      return { htmlLang, chromeCount: chrome.length, cjkCount: cjk.length, cjk: [...new Set(cjk)].slice(0, 25), head: take('h1').slice(0, 2) };
    });
    out.enMode[route] = res;
    if (route === '/qa/stats' || route === '/qa') await page.screenshot({ path: path.join(OUT, 'check-en' + route.replace(/\//g, '-') + '.png') });
    await ctx.close();
  }

  // 9) Client-side navigation: /api/people called on nav?
  {
    const { ctx, page, reqs } = await newPage(browser);
    await page.goto(BASE + '/workbench', { waitUntil: 'load' });
    await page.waitForTimeout(1800);
    const basePeople = reqs.filter(r => r.includes('/api/people')).length;
    const clickNav = async (label) => {
      await page.locator('aside a, nav a', { hasText: label }).first().click().catch(() => {});
      await page.waitForTimeout(1200);
    };
    await clickNav('需求池'); await clickNav('开发任务'); await clickNav('工作台');
    const allPeople = reqs.filter(r => r.includes('/api/people')).length;
    out.peopleOnNav = { initialLoad: basePeople, after3NavPeopleRequests: allPeople, totalReqs: reqs.length };
    await ctx.close();
  }

  await browser.close();
  fs.writeFileSync('/tmp/after_web_checks.json', JSON.stringify(out, null, 1));
  console.log(JSON.stringify(out, null, 1));
})().catch(e => { console.error('FATAL', e); process.exit(1); });
