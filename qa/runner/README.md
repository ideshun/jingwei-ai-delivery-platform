# runner — midscene 执行器

## Overview

Node 20 侧的执行器与报告工具，是 worker 子进程的实际执行目录。平台每次执行在 `.runs/<run_id>/` 生成私有运行目录，不复制 `node_modules`。模型配置故意不放在这里：模型名/接入地址/API Key 由后端按项目从数据库解密后注入子进程环境，没有全局兜底。

## Interface

- `package.json` — `aster-qa-runner`（ESM，private）。依赖 `@midscene/{core,shared,test,web}` 1.17.3、`@playwright/test` / `playwright` 1.64.1；`scripts.test = midscene-test`。
- `package.json:overrides` — 固定 `js-yaml 4.3.2`、`sharp 0.35.5`、`uuid 11.1.1`、`glob 11.1.0`、`basic-ftp 6.2.1`、`@puppeteer/browsers 3.2.5`。
- `.env.example` — 非模型配置：`MIDSCENE_CACHE=1`、`MIDSCENE_PREFERRED_LANGUAGE=Chinese`、`HEADLESS=true`、`MIDSCENE_RUN_DIR=midscene_run`。
- `scripts/merge-reports.mjs`、`scripts/report-to-markdown.mjs` — 批次报告合并与 Markdown 转换 CLI，见 [./scripts/README.md](./scripts/README.md)。

## Invariants

- 平台每次执行会覆盖 `MIDSCENE_RUN_DIR` 为 run 私有目录，执行器不得写共享目录 [.env.example:MIDSCENE_RUN_DIR]。
- 模型配置必须是项目级明确决定：项目没配好模型就不允许执行，禁止静默继承全局配置 [.env.example:1-7]。
- 依赖版本被 overrides 锁定，升级 midscene/playwright 必须整组同步，避免浏览器与驱动版本错配 [package.json:overrides]。
- 运行目录只包含平台生成的 YAML 与配置，不复制 `node_modules` [package.json:description]。

## Side Effects

- 启动 Chromium/Playwright 访问被测环境与模型服务。
- 读写 `.runs/<run_id>/` 下的配置、截图、报告与日志。
- 报告脚本会读写 `batch-report/` 与 `markdown/` 目录。

## Verification

- Run: `cd qa/runner && npm test`（即 `midscene-test`，需要可执行的用例与模型环境；该目录没有独立单元测试）