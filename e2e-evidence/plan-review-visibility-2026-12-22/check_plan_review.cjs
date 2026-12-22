// 本地复跑：PLAYWRIGHT_PATH 指向 playwright 包，CHROME_PATH 指向 Chromium 可执行文件
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const fs = require('fs');

const BASE = process.env.E2E_BASE || 'http://localhost:4174';
const OUT = process.env.E2E_OUT || '/tmp/plan-review-evidence';
const EXE =
  process.env.CHROME_PATH || '/home/ai/.cache/ms-playwright/chromium-1148/chrome-linux/chrome';
fs.mkdirSync(OUT, { recursive: true });

const result = { base: BASE, checks: {}, calls: [], consoleErrors: [], failed: [] };

const systems = [{
  id: 1, group_id: 1, project_id: 1, name: '审计中心', path: 'team/audit-center',
  code_prefix: 'AUD', am_team_id: 't1', am_agent_id: 'agent-a',
  audit_prefixes: ['*'], auto_approve_prefixes: ['*'], deploy_env_map: { test: 't' },
}];

const makeTask = (id, over = {}) => ({
  id, code: `TASK-20-${id}`, title: `开发任务 ${id}`, scope: null, status: 'running',
  branch: null, runner_name: 'runner-1', mr_iid: null, mr_url: null, error: null,
  outcome: null, created_at: '2026-12-22T06:00:00Z', updated_at: '2026-12-22T07:00:00Z',
  agents: null, mr: null, can_open: true, rework_round: 0, system_id: 1, system_name: '审计中心',
  ...over,
});

const makeReq = (id, over = {}) => ({
  id, code: `REQ-AUD-${id}`, title: `审计需求 ${id}`, req_type: 'requirement', status: 'confirmed',
  parent_requirement_id: null, bug_round: 0, iteration_branches: {}, can_open: true,
  claimant_name: '张三', created_at: '2026-12-22T05:00:00Z', system_id: 1, system_name: '审计中心',
  systems: [{ id: 1, name: '审计中心', path: 'team/audit-center', role: 'primary', review_on: true, merge_on: true, deploy_on: true, owners: ['李四'], deploy: null }],
  group_id: 1, doc_final: true, plan_final: true,
  doc: { version: 1, filename: '需求.md', time: '2026-12-22T05:30:00Z' },
  plan: { version: 3, time: '2026-12-22T06:30:00Z' }, plan_egm: false,
  plan_reviews: [], review_on: true, merge_on: true, owners: ['李四'],
  doc_agent: null, plan_agent: null, deploy_on: true, deploy: null, rework: null,
  tasks: [makeTask(id * 10 + 1)], ...over,
});

const workbenchReqs = [
  makeReq(1, {
    plan_reviews: [{ id: 12, plan_version_id: 25, version: 3, status: 'done', blockers: 2, mode: 'light', created_at: '2026-12-22T07:10:00Z' }],
    rework: { round: 1, state: 'reviewing' },
    tasks: [makeTask(11, { rework_round: 0 }), makeTask(12, { rework_round: 1, status: 'running' })],
  }),
  makeReq(2, {
    plan_reviews: [{ id: 13, plan_version_id: 26, version: 2, status: 'done', blockers: 0, mode: 'egm', created_at: '2026-12-22T07:20:00Z' }],
  }),
  makeReq(3, {
    plan_reviews: [{ id: 14, plan_version_id: 27, version: 1, status: 'running', blockers: 0, mode: 'light', created_at: '2026-12-22T07:25:00Z' }],
  }),
  makeReq(4, { plan_reviews: [] }),
];

const reqChatBase = {
  id: 20, code: 'REQ-AUD-020', title: '审计中心报表管理功能', req_type: 'requirement',
  status: 'claimed', claimant_id: 1, proposer_id: 1, system_id: 1, system_name: '审计中心',
  description: '报表管理', can_claim: false, plan_coverage: { 1: true },
  systems: [{ id: 1, name: '审计中心', role: 'main' }], created_at: '2026-12-22T05:00:00Z',
};
const planContent = '## 背景\n\n方案正文内容。\n\n## 校验\n\n- 权限校验\n';
const docs = [{ id: 1, filename: '需求.md', version: 1, is_final: true, created_at: '2026-12-22T05:30:00Z' }];
const planVers = [{ id: 25, version: 3, content: planContent, is_final: false, created_at: '2026-12-22T06:30:00Z' }];
const blockerReview = {
  id: 12, requirement_id: 20, plan_version_id: 25, status: 'done', blockers: 2, mode: 'light',
  created_at: '2026-12-22T07:00:00Z',
  findings: [
    { severity: 'Blocker', title: '导出接口缺少租户隔离校验', description: '...' },
    { severity: 'Blocker', title: '大报表导出未分页', description: '...' },
    { severity: 'Major', title: '文案不统一', description: '...' },
  ],
  report_md: '## 阻塞项\n\n1. 导出接口缺少租户隔离校验\n2. 大报表导出未分页\n',
};
const oldEgmReview = {
  id: 8, requirement_id: 20, plan_version_id: 24, status: 'done', blockers: 0, mode: 'egm',
  created_at: '2026-12-21T07:00:00Z', findings: [], report_md: '通过',
};

// 场景状态
let scenario = 'blockers';
let createdReview = null;
let finalizeResponse = { status: 409, body: { detail: '方案评审有阻塞项，禁止定稿' } };
let reviewCalls = [];
let finalizeCalls = [];

function json(body, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

async function openPlanPreview(page) {
  const file = page.locator('.rc-file', { hasText: '方案快照' }).first();
  await file.waitFor({ timeout: 20000 });
  await file.click();
  await page.getByText('方案评审结论').waitFor({ timeout: 10000 });
  await page.waitForTimeout(300);
}

async function handleRoute(route) {
  const req = route.request();
  const url = new URL(req.url());
  const p = url.pathname;
  if (!p.startsWith('/api/')) return route.continue();
  if (p === '/api/requirements/20/plan/stream') {
    // 保持 SSE 连接挂起，避免前端静态响应后立刻重连刷屏
    return new Promise(() => {});
  }
  result.calls.push(`${req.method()} ${p}${url.search}`);
  if (p === '/api/status') return route.fulfill(json({ runners: { online: 1, total: 1 }, queue: { running: 0, queued: 0 }, am: false }));
  if (p === '/api/am/status') return route.fulfill(json({ enabled: false }));
  if (p === '/api/llm/options') return route.fulfill(json({ default_model: 'm', default_context_window: 200000, context_windows: {} }));
  if (p === '/api/integrations/ai-ball') return route.fulfill(json({ enabled: false }));
  if (p === '/api/code-stats') return route.fulfill(json({ start: '2026-12-22', end: '2026-12-22', totals: { commits: 0, additions: 0, deletions: 0, people: 0, systems: 0 }, people: [], systems: [], hot_files: [], daily: [] }));
  if (p === '/api/people') return route.fulfill(json([{ id: 1, name: '张三', avatar: null }]));
  if (p === '/api/systems') return route.fulfill(json(systems));
  if (p === '/api/projects') return route.fulfill(json([]));
  if (p === '/api/groups') return route.fulfill(json([{ id: 1, name: '研发一组', project_id: null, am_team_id: 't1' }]));
  if (p.startsWith('/api/am/agents')) return route.fulfill(json([{ id: 'agent-a', name: '专家A' }]));
  if (p === '/api/workbench') return route.fulfill(json({ requirements: workbenchReqs, default_group_id: 1 }));
  if (p === '/api/requirements/20') return route.fulfill(json(reqChatBase));
  if (p === '/api/requirements/20/docs') return route.fulfill(json(docs));
  if (p === '/api/requirements/20/plan-versions') return route.fulfill(json(planVers));
  if (p === '/api/requirements/20/plan/reviews') {
    if (scenario === 'blockers') return route.fulfill(json([blockerReview, oldEgmReview]));
    if (scenario === 'running') {
      return route.fulfill(json([{ ...blockerReview, id: 13, status: 'running', blockers: 0, findings: [], report_md: null }]));
    }
    if (scenario === 'none') return route.fulfill(json([]));
    if (scenario === 'pass-409') {
      return route.fulfill(json([{ ...blockerReview, id: 14, status: 'done', blockers: 0, findings: [], report_md: '通过' }]));
    }
    if (scenario === 'after-auto' && createdReview) return route.fulfill(json([createdReview]));
    return route.fulfill(json([]));
  }
  if (p === '/api/requirements/20/plan/review' && req.method() === 'POST') {
    const body = JSON.parse(req.postData() || '{}');
    reviewCalls.push(body);
    createdReview = { ...blockerReview, id: 99, status: 'running', blockers: 0, mode: body.mode || 'light', findings: [], report_md: null, created_at: '2026-12-22T08:00:00Z' };
    scenario = 'after-auto';
    return route.fulfill(json(createdReview, 200));
  }
  if (p === '/api/requirements/20/plan-versions/25/finalize' && req.method() === 'POST') {
    finalizeCalls.push(p);
    return route.fulfill({ status: finalizeResponse.status, contentType: 'application/json', body: JSON.stringify(finalizeResponse.body) });
  }
  if (p === '/api/requirements/20/bug-rounds') return route.fulfill(json([]));
  if (p === '/api/requirements/20/tests') return route.fulfill(json([]));
  if (p === '/api/requirements/20/plan/messages') return route.fulfill(json([]));
  // 其他未知 api 一律 200 空数组，防止噪点
  return route.fulfill(json([]));
}

(async () => {
  const browser = await chromium.launch({ executablePath: EXE, args: ['--no-proxy-server', '--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 }, locale: 'zh-CN' });
  await ctx.addInitScript(() => {
    localStorage.setItem('vega_token', 'mock-token');
    localStorage.setItem('vega_me', '1');
    localStorage.setItem('vega_lang', 'zh');
  });
  const page = await ctx.newPage();
  page.on('console', (m) => {
    if (m.type() === 'error') result.consoleErrors.push(m.text().slice(0, 300));
  });
  page.on('pageerror', (e) => result.consoleErrors.push('PAGEERR ' + String(e).slice(0, 300)));
  page.on('response', (r) => {
    if (r.status() >= 400 && r.url().startsWith(BASE)) result.failed.push(r.status() + ' ' + r.url().replace(BASE, ''));
  });
  await page.route('**/*', handleRoute);

  // ---------- A. 工作台 ----------
  await page.goto(BASE + '/workbench', { waitUntil: 'load' });
  await page.getByText('方案评审', { exact: true }).first().waitFor({ timeout: 20000 });
  await page.waitForTimeout(1500);
  const wbText = await page.locator('.wb-flow').innerText();
  result.checks.workbench = {
    hasLane: wbText.includes('方案评审'),
    blockerText: wbText.includes('有 2 个阻塞项'),
    passText: wbText.includes('评审通过'),
    runningText: wbText.includes('评审中'),
    noneText: wbText.includes('无评审'),
    reworkReviewText: /评审：[^\n]*阻塞项/.test(wbText),
    snippets: wbText.split('\n').filter((l) => /评审|阻塞/.test(l)).slice(0, 20),
  };
  const stepStates = await page.locator('.wb-step').evaluateAll((els) =>
    els.filter((e) => e.textContent.includes('评审') || e.textContent.includes('阻塞')).map((e) => ({
      cls: e.className, text: e.textContent.replace(/\s+/g, ' ').trim().slice(0, 100),
    })),
  );
  result.checks.workbenchNodes = stepStates;
  await page.screenshot({ path: OUT + '/workbench.png', fullPage: true });

  // 点击方案评审节点跳需求页
  const reviewNode = page.locator('.wb-step.clickable').first();
  if (await reviewNode.count()) {
    await reviewNode.click();
    await page.waitForURL(/\/reqs\/\d+/, { timeout: 5000 }).catch(() => {});
    result.checks.workbenchNodeClickUrl = new URL(page.url()).pathname;
  }

  // ---------- B1. 需求页：有阻塞（disabled + 标题列表） ----------
  scenario = 'blockers'; createdReview = null; reviewCalls = []; finalizeCalls = [];
  await page.goto(BASE + '/reqs/20', { waitUntil: 'load' });
  await openPlanPreview(page);
  const bText = await page.locator('.rc-preview').innerText();
  const bBtn = page.getByRole('button', { name: '定稿此版并入任务池' });
  result.checks.blockers = {
    cardTitle: bText.includes('方案评审结论'),
    status: bText.includes('已完成'),
    blockers: bText.includes('阻塞 2'),
    mode: bText.includes('轻量评审'),
    titles: bText.includes('导出接口缺少租户隔离校验') && bText.includes('大报表导出未分页'),
    hint: bText.includes('方案评审有 2 个阻塞项，请先修订方案'),
    finalizeDisabled: await bBtn.isDisabled(),
  };
  await page.screenshot({ path: OUT + '/chat-blockers.png', fullPage: true });

  // 抽屉中的模式 badge
  await page.getByRole('button', { name: /查看完整报告/ }).click();
  await page.waitForTimeout(400);
  const drawerText = await page.locator('[role="dialog"][aria-label="方案评审报告"]').innerText();
  result.checks.blockers.drawer = {
    hasLight: drawerText.includes('轻量评审'),
    hasEgm: drawerText.includes('EGM 完整评审'),
    hasDrawerTitle: drawerText.includes('方案评审报告'),
  };
  await page.keyboard.press('Escape');
  await page.waitForTimeout(300);

  // EGM 菜单命名 + 斜杠命令
  await page.goto(BASE + '/reqs/20', { waitUntil: 'load' });
  await openPlanPreview(page);
  const egmBtn = page.locator('.rc-tool-btn', { hasText: 'EGM' }).first();
  await egmBtn.hover();
  await page.waitForTimeout(600);
  if (!(await page.locator('.rc-egm-menu').count())) {
    await egmBtn.click();
    await page.waitForTimeout(400);
  }
  const menuTexts = await page.locator('.rc-egm-menu').allInnerTexts().catch(() => []);
  const menuText = menuTexts.join('\n') + '\n' + (await page.locator('body').innerText());
  result.checks.naming = {
    menuLight: menuText.includes('发起轻量评审'),
    menuEgm: menuText.includes('发起 EGM 完整评审'),
  };

  // ---------- B2. 需求页：running 禁用 ----------
  scenario = 'running'; createdReview = null;
  await page.goto(BASE + '/reqs/20', { waitUntil: 'load' });
  await openPlanPreview(page);
  const rText = await page.locator('.rc-preview').innerText();
  result.checks.running = {
    badge: rText.includes('运行中'),
    elapsed: rText.includes('已运行 0 分钟') || /已运行 \d+ 分钟/.test(rText),
    hint: rText.includes('方案评审进行中，请稍候'),
    finalizeDisabled: await page.getByRole('button', { name: '定稿此版并入任务池' }).isDisabled(),
  };
  await page.screenshot({ path: OUT + '/chat-running.png', fullPage: true });

  // ---------- B3. 需求页：无评审 → 点击定稿自动发起轻量评审，不调用 finalize ----------
  scenario = 'none'; createdReview = null; reviewCalls = []; finalizeCalls = [];
  await page.goto(BASE + '/reqs/20', { waitUntil: 'load' });
  await openPlanPreview(page);
  const nText = await page.locator('.rc-preview').innerText();
  const nBtn = page.getByRole('button', { name: '定稿此版并入任务池' });
  result.checks.none = {
    cardNone: nText.includes('当前方案版本还没有评审'),
    finalizeEnabled: !(await nBtn.isDisabled()),
  };
  await nBtn.click();
  await page.waitForTimeout(800);
  result.checks.none.reviewCalls = reviewCalls;
  result.checks.none.finalizeCalls = finalizeCalls;
  result.checks.none.toast = (await page.locator('body').innerText()).includes('已发起轻量评审，通过后自动可定稿');
  result.checks.none.afterStatusRunning = (await page.locator('.rc-preview').innerText()).includes('运行中');
  result.checks.none.finalizeDisabledAfter = await nBtn.isDisabled();
  await page.screenshot({ path: OUT + '/chat-auto-review.png', fullPage: true });

  // ---------- B4. 需求页：通过 → 后端 409 toast ----------
  scenario = 'pass-409'; createdReview = null; reviewCalls = []; finalizeCalls = [];
  finalizeResponse = { status: 409, body: { detail: '方案评审有阻塞项，禁止定稿' } };
  await page.goto(BASE + '/reqs/20', { waitUntil: 'load' });
  await openPlanPreview(page);
  const pText = await page.locator('.rc-preview').innerText();
  const pBtn = page.getByRole('button', { name: '定稿此版并入任务池' });
  result.checks.pass409 = {
    passedHint: pText.includes('评审通过，可定稿并进入任务池'),
    finalizeEnabled: !(await pBtn.isDisabled()),
  };
  await pBtn.click();
  await page.waitForTimeout(800);
  result.checks.pass409.finalizeCalls = finalizeCalls;
  result.checks.pass409.toast = (await page.locator('body').innerText()).includes('方案评审有阻塞项，禁止定稿');
  await page.screenshot({ path: OUT + '/chat-pass-409.png', fullPage: true });

  fs.writeFileSync(OUT + '/results.json', JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result, null, 2));
  await browser.close();
})().catch((e) => {
  console.error('VERIFY_FAILED', e);
  fs.writeFileSync(OUT + '/results.json', JSON.stringify({ ...result, error: String(e) }, null, 2));
  process.exit(1);
});
