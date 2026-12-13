# runner/scripts/lib — 报告 v2 构建库

## Overview

midscene 原始报告到平台统一报告格式的转换核心。平台约定 `report.json` 的 `version` 为 `2`，`kind` 为 `run` 或 `batch`；后端只有看到 `version == 2` 才按结构化报告返回。

## Interface

- `report-v2.mjs:buildReport(htmlPath, options={kind, sources, markdownDir})` — 解析 HTML，合并来源，返回 v2 报告对象。
- `report-v2.mjs:writeReportJson(dir, data)` — 把报告写到 `<dir>/report.json`。
- `report-v2.mjs:sanitize(value)` — 递归清洗：截断超长字符串、剔除 base64 图片、限制深度与环引用。
- `report-v2.mjs:parseTestRunDump(htmlPath)` — 从 HTML 中提取 test-run dump。
- `report-v2.mjs` 导出 `TASK_LABELS`、`NODE_LABELS`、`screenshotFileMap`。
- 复用 `@midscene/core` 的 `collectDedupedExecutions`、`deriveTaskStatus`。

## Invariants

- `version` 必须为 `2`，`kind` 只能是 `run|batch` [report-v2.mjs:buildReport]。
- 状态映射固定：`success→passed`、`failed|timedOut→failed`、`skipped|not-run|notRun→not-run`，步骤级相同 [report-v2.mjs:398]。
- 只展开每个用例的最后一次尝试，避免重试过程污染报告 [report-v2.mjs:398]。
- 统计优先使用 `testRun.summary` 的 `passed/failed/notRun`，缺失时按用例计数 [report-v2.mjs:buildReport]。
- `sanitize` 对超过 6000 字符的字符串截断、剔除 `data:image`/base64、深度 >10 标记 `[层级过深]`、环引用标记 `[循环引用]` [report-v2.mjs:sanitize]。
- 截图通过文件名中的 UUID 与用例关联，仅在 `screenshots/` 两类目录中查找 [report-v2.mjs:screenshotFileMap]。
- 无 run dump 或所有项目用例数为 0 时回退到 legacy 项目结构 [report-v2.mjs:buildReport]。

## Side Effects

- 同步读取 HTML 报告与截图目录。
- 同步写入 `report.json` 与截图文件。
- 纯转换过程不访问网络、不访问数据库。

## Verification

- Run: `cd qa/runner && npm test`（该库无独立单元测试，由报告脚本与 qa worker 集成验证）