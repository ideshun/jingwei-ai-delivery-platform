# runner/scripts — 报告生成 CLI

## Overview

worker 在批次结束后通过 `node` 子进程调用的两个报告脚本，以及共用的 v2 报告构建库。输入是各 run 的 midscene HTML/Markdown 产物，输出是统一的 `report.json`、`batch-report/` 与 `markdown/`。

## Interface

- `merge-reports.mjs` — `node scripts/merge-reports.mjs '<manifestJson>' <outputDir>`：解析 manifest 数组，合并多个 run 报告到 `<outputDir>/batch-report`，并生成 Markdown 到 `<outputDir>/markdown`。
- `report-to-markdown.mjs` — `node scripts/report-to-markdown.mjs <htmlPath> <outputDir>`：把单个 midscene HTML 报告转成 Markdown、截图与 `report.json`。
- `sample-case.yaml` — 探针/示例用例，含 `${BASE_URL}` 与 aiAct 提示。
- lib: [./lib/README.md](./lib/README.md) — v2 报告 schema 与转换实现。

## Invariants

- manifest 必须是 JSON 数组，否则 stderr + exit 2；`htmlPath` 不存在的条目被跳过 [merge-reports.mjs:main]。
- 没有任何有效来源时输出 `{merged:0,reason:'no report html files'}` 并 exit 0，不生成假报告 [merge-reports.mjs:main]。
- 单 run 转换至少产出一个 Markdown 文件，否则 `no markdown generated` + exit 3 [report-to-markdown.mjs:main]。
- 输出路径固定：批次为 `batch-report/index.html`、`batch-report/markdown/{report.md,report.json,screenshots/}` [merge-reports.mjs:main]。
- 项目标签只在 manifest 数量与报告项目数一致时使用，否则留空避免错配 [lib/report-v2.mjs:buildReport]。

## Side Effects

- 读取 HTML 报告与截图目录；写入 `report.json`、合并 HTML、Markdown 与截图文件。
- 成功时向 stdout 打印 JSON 摘要；失败写 stderr 并以非零码退出。

## Verification

- Run: `cd qa/runner && npm test`（该目录无独立单元测试；脚本由 qa worker 的批次收尾流程调用）