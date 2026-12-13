# app/runner — 执行服务层

## Overview

worker 调用的执行器服务层：把一次 run 暂存成 midscene 可执行目录，启动子进程，解析产物并幂等写回数据库投影。它不认领队列，也不处理 HTTP，只负责“给定一个已在执行的 run，把它跑完并落账”。

## Interface

- `staging.py:stage` — 为 run 建私有工作目录，写 `<case_uuid>.yaml`、`cases/`、`result/`、`midscene_run/` 与 `midscene.config.run.ts`，返回 `StagedRun`。
- `staging.py:render_config` / `env_fingerprint` / `load_runner_env` / `case_id_from_source_path` — 渲染运行配置、计算环境指纹（缓存键）、读取 `runner/.env`、从暂存路径还原 case id。
- `staging.py:runner_relative_run_dir`、`StagedRun.stats_log/report_dir/shared_cache_dir`、`purge_run_artifacts`、`relocate_report` — 路径约定、共享缓存、产物清理与报告归位。
- `execute.py:execute` — 启动 `node_modules/.bin/midscene-test`，stdout/stderr 落文件，`start_new_session=True`，超时按进程组 `SIGTERM→SIGKILL`；退出码只用于诊断。
- `execute.py:new_run_id` — 生成 run 目录 id。
- `parsers.py:parse_summary` / `parse_plan_case_count` / `parse_stats_log` / `read_progress` / `find_summary` — 解析 midscene `summary.json`、plan、`ai-profile-stats.log`、`operations.jsonl`。
- `parsers.py:run_outcome` / `read_case_evidence` / `read_step_results` / `read_tail` / `classify_failure` — 判定最终状态、读取失败证据与步骤结果、输出尾日志、区分基础设施失败。
- `persist.py:apply_summary` / `apply_stats` / `clear_run_projection` / `refresh_stability` — 幂等写 CaseResult/AiCall/Run 汇总，重建前清空投影，刷新 14 天稳定性。
- `__init__.py:__all__` — 对外导出 `AiCall`、`CaseOutcome`、`StagedRun`、`SummaryData` 及上述函数。

## Invariants

- 暂存文件名只用 UUID，不接受外部路径片段，避免路径穿越 [staging.py:stage]。
- 运行配置（`midscene.config.run.ts`）不含任何密钥；密钥只经子进程环境注入 [staging.py:CONFIG_TEMPLATE]。
- 清理只允许删除 `runner_root/.runs` 内部路径与报告根目录，且 midscene run id 必须匹配安全正则 [staging.py:purge_run_artifacts]。
- 解析出的 collection-error 文件路径必须仍在 summary 目录内 [parsers.py:_read_collection_error]。
- 成功与否不看 exit code：失败用例也会让退出码非 0；以 summary/collection errors/用例结果为准 [parsers.py:run_outcome]。
- `CaseResult` 以 `(run_id, midscene_document_id, case_index)` 幂等 upsert；`reparse` 必须先 `clear_run_projection` [persist.py:apply_summary]。
- 稳定性窗口固定 14 天，flaky 定义为窗口内既有通过又有失败 [persist.py:refresh_stability]。
- 超时与取消会映射为 `timed_out` / `cancelled`，不能混入普通失败 [parsers.py:run_outcome]。

## Side Effects

- 子进程执行浏览器用例，注入模型与运行目录环境变量，不经过 shell。
- 磁盘写工作目录/报告，读 `summary.json`、`plan.json`、`operations.jsonl`、`ai-profile-stats.log`、stdout 尾部。
- 数据库写 `qa_case_results`、`qa_ai_calls`、`qa_case_stability`，更新 run 的汇总/统计字段。

## Verification

- Run: `cd qa && uv run pytest -q`
- Lint: `cd qa && uv run ruff check app`
