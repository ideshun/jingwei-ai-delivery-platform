# 工作台与对话页方案评审可见性验证（2026-12-22）

范围：本目录的验证使用 Playwright + 本地构建产物 + 路由 mock（不连接线上数据），覆盖：

- 工作台 `/workbench`：方案评审列「无评审 / 评审中 / 评审通过 / 有 N 个阻塞项」状态、模式与版本号、返工卡片评审标注；点击方案评审节点跳转 `/reqs/{id}`。
- 需求页 `/reqs/20`：
  - 有阻塞：结论卡片展示状态、阻塞数、轻量评审 badge、前 3 条阻塞项标题；定稿按钮禁用并提示。
  - 评审中：展示运行中与耗时；定稿按钮禁用。
  - 无评审：点击定稿发起 `POST /plan/review`（`mode=light`），toast 提示，不调用 finalize。
  - 评审通过：点击定稿调用 finalize；后端 409 时 toast 展示错误文案。
  - 评审抽屉与 EGM 菜单：轻量评审 / EGM 完整评审命名及列表模式 badge。

最近一次运行仅有的 console error 是故意 mock 的 finalize 409（用于验证后端硬门禁错误 toast）；其余截图与断言均通过。

`check_plan_review.cjs` 为可复跑脚本（需本机 Playwright 与 Chromium 路径；默认 `E2E_BASE=http://localhost:4174`），`results.json` 为最近一次运行结果，PNG 为对应截图。
