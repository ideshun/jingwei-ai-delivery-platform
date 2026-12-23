# 工作台泳道图空列悬空箭头修复（item 299）

数据来源：仓库内既有 246 取证快照 `e2e-evidence/workbench-stage-cards-2026-12-23/req30-payload.json`（多仓需求：后端仓 MR !69 停在代码评审，前端仓 MR !70 已合并；与需求 34 截图同构：一仓在评审、另一仓已推进到合并，评审仓的 CI/自动合并列无卡且 idle）。

本地 `pnpm build` 后用静态服务托管 `web/dist` 并返回该 `/api/workbench` 快照，Chromium 3200×1700 渲染 `/workbench`：

- `after-req30.png`：后端仓行在代码评审 MR !69 处终止，CI/自动合并两列不再出现从 MR 卡指向空列的悬空箭头；前端仓行的开发→评审→CI→合并卡片连线、方案评审到各仓开发的分叉连线保持正常。
- 对比修复前同数据截图：`e2e-evidence/workbench-stage-cards-2026-12-23/req30-multi-repo.png`（旧布局版本中评审行向右伸入 CI 与自动合并空列的两条箭头）。

单测覆盖见 `web/tests/workbenchFlowModel.test.ts` 的「需求34场景：多仓前端仓停在代码评审，未到达的 CI/自动合并空列不画悬空边」与「目标阶段未到达时不产生悬空边，已到达阶段的列级连线保持不变」。
