# scripts — 运维脚本

## Overview

不参与在线服务的运维/诊断脚本，直接复用 `app/` 与 `app/runner/` 的服务层。默认只读或 dry-run，适合人工在服务器上排障。

## Interface

- `cleanup_runs.py:main` — 清理 midscene 执行产物。参数：`--days`（默认 30）、`--keep-per-task`（默认 5）、`--orphans`、`--apply`。
- `cleanup_runs.py:collect(keep_days, keep_per_task)` — 委托 `app.retention.collect_artifacts` 选出待删目录。
- `cleanup_runs.py:purge_orphans(apply)` — 删除无任务的 `Run` / `RunBatch` 及其 AI 结论、磁盘产物。
- `probe_run.py:main` — 单用例探针：暂存 `runner/scripts/sample-case.yaml`，以 `BASE_URL=http://127.0.0.1:4173/` 执行一次，打印路径与结果。

## Invariants

- 默认 dry-run：不带 `--apply` 只打印待删项；孤儿清理同样只在 `apply=True` 时执行删除 [cleanup_runs.py:main]。
- 孤儿清理只选中 `Run.task_id IS NULL` 与 `RunBatch.task_id IS NULL` 的行，不碰正常任务数据 [cleanup_runs.py:purge_orphans]。
- 删除顺序：run → 对应 `AiCheck(entity_type='batch')` → batch，最后才清磁盘，避免留下悬空 DB 引用 [cleanup_runs.py:purge_orphans]。
- `probe_run.py` 假定 `sample-case.yaml` 存在且本机浏览器环境可用，没有额外防呆检查 [probe_run.py:main]。

## Side Effects

- 读写共享数据库（Run/RunBatch/AiCheck）。
- 删除 `runner/.runs` 下的执行目录与 midscene 产物。
- 探针会真实启动浏览器访问 `127.0.0.1:4173`。

## Verification

- Run: `cd qa && uv run pytest -q`
- 手工清理预览：`cd qa && uv run python scripts/cleanup_runs.py --days 30 --keep-per-task 5`