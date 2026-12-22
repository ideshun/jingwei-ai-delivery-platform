# 工作台 /workbench 两个 tab 渲染异常修复（2026-12-22）

## 复现与根因

- 线上 `246:8180` 在 09:13 UTC 部署的 web 构建为 `ae45aba10490`（含 PR #99 工作台方案评审），nginx/API 日志里 `/api/workbench`、`/api/code-stats` 均返回 200，无 5xx；但 `/workbench` 的「需求流程」「代码统计」两个 tab 都直接依赖接口 JSON 字段的完整性：
  - `Workbench.tsx` 直接对 `requirements[].tasks` 做 `filter/reduce`（`tasks` 为 `null/undefined` 即抛 `TypeError: Cannot read properties of null (reading 'filter')`）；
  - `WorkbenchFlow.tsx` 直接访问 `owners.length/join`、`sys.deploy.sha.slice`、`task.mr.gate.slice`、`tasks.length` 等；
  - `CodeStats.tsx` 直接对响应做 `daily.map`（`fillDays`）、`data.totals.commits`、`data.systems.length`、`people.map`，任一字段缺失/null/类型不符都会在渲染/`useMemo` 中抛错；
  - `ErrorBoundary` 捕获后整页显示「该页面渲染异常，可重试或返回工作台」，两个 tab 都不可见。
- 用线上同版本构建 `ae45aba` 对 `/api/workbench` / `/api/code-stats` 注入字段缺失/null/类型不符的 200 响应，即可稳定复现 ErrorBoundary（截图与栈见 `before-results.json`、`before-malformed-*-flow.png`）。

## 改动

- `web/src/pages/workbenchFlowModel.ts`：新增 `normalizeReq` / `normalizeTask` / `normalizeSys` / `normalizePlanReview` 等归一化函数，统一兜底字段缺失、`null`、类型不符、未知枚举值、空数组；所有模型函数对缺失 `tasks/systems/owners`、坏 `gate` 值与非对象 entry 防御。
- `web/src/pages/codeStatsModel.ts`：新增强类型纯函数模块（`range`、`fillDays`、`normalizeStats`），对统计响应缺失/null/坏行/非数值做归一化。
- `web/src/pages/Workbench.tsx`：接口响应统一 `normalizeReq`，并对 `/api/systems`、`/api/code-stats` 之外的相关接口（AM agents、QA summaries）做数组校验。
- `web/src/pages/WorkbenchFlow.tsx`：组件入口再次归一化 props；对 `owners`、`deploy.sha`、`mr.gate`、`lanes`、`tasks` 等渲染访问全部加兜底。
- `web/src/pages/CodeStats.tsx`：响应走 `normalizeStats`；`TrendChart`/`RankBars`/表格/人员下拉对空数组与非数值做兜底。
- 单测：`web/tests/workbenchFlowModel.test.ts`、`web/tests/codeStatsModel.test.ts` 覆盖上述 null/undefined/未知枚举/空数组/坏行场景。

## 验证

- `cd web && pnpm test` → 26 passed
- `cd web && pnpm build` → 通过
- 真实浏览器（Playwright Chromium 131，真实账号登录，真实本地构建 + 线上同源 API 数据）：
  - `real-flow.png`、`real-stats.png`：`/workbench` 两个 tab 正常渲染，无 ErrorBoundary / 无 pageerror；
  - `malformed-flow.png`、`malformed-stats.png`：对 `/api/workbench` 与 `/api/code-stats` 注入缺失/null/坏类型响应后，两个 tab 仍正常渲染，无 ErrorBoundary / 无 pageerror（`results.json` 中 `initialAlert/statsAlert/backAlert` 均为空）；
  - 修复前同版本构建对相同注入响应均触发 ErrorBoundary（`before-results.json`），证明兜底生效。
