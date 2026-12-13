# migrations/versions — 迁移链

## Overview

qa 的全部 Alembic revision，按 `down_revision` 组成一条线性链。每个文件只描述一次 schema 演进，新改动只能追加在 `qa0007` 之后。

## Interface

| Revision | 依赖 | 变更 |
|---|---|---|
| `qa0001` baseline | `None` | 用 `Base.metadata.create_all` 建立所有 `qa_*` 表 [qa0001_baseline.py:upgrade] |
| `qa0002` batch_pin | `qa0001` | `qa_run_batches.pinned` NOT NULL，回填后移除 server_default [qa0002_batch_pin.py:upgrade] |
| `qa0003` project_environments | `qa0002` | 环境表由 system 维度改为 project 维度：重命名两表、加 `project_id`、FK/唯一索引/每项目唯一默认环境；含数据搬迁 [qa0003_project_environments.py:upgrade] |
| `qa0004` batch_started_notify | `qa0003` | `qa_run_batches.started_notified_at`（可空，作为开始通知幂等标记） [qa0004_batch_started_notify.py:upgrade] |
| `qa0005` deploy_trigger | `qa0004` | 批次 trigger 增加 `deployment`；`qa_test_tasks.deploy_event_id` + `(deploy_event_id, requirement_id)` 部分唯一索引 [qa0005_deploy_trigger.py:upgrade] |
| `qa0006` debug_run | `qa0005` | `qa_runs.is_debug/debug_yaml/debug_step_limit` [qa0006_debug_run.py:upgrade] |
| `qa0007` debug_cache | `qa0006` | `qa_runs.debug_cache` NOT NULL default true [qa0007_debug_cache.py:upgrade] |

## Invariants

- `qa0001` 是根，`down_revision=None`；其余每个 revision 的 `down_revision` 必须等于上一版 revision id。
- `qa0002` 的 `pinned` 在回填后移除默认值，应用插入时必须显式给值 [qa0002_batch_pin.py:upgrade]。
- `qa0003` 之后 `qa_project_environments.project_id` 为 NOT NULL 且 FK `project.id ON DELETE CASCADE`；`(project_id, name)` 唯一；每个 project 至多一个 `is_default`（部分唯一索引） [qa0003_project_environments.py:upgrade]。
- `qa0005` 的部署幂等只对 `deploy_event_id IS NOT NULL` 生效，手工任务不受唯一索引限制 [qa0005_deploy_trigger.py:upgrade]。
- `is_debug`、`debug_cache` 保持 NOT NULL 且有 server_default，历史行可安全回填 [qa0006_debug_run.py:upgrade] [qa0007_debug_cache.py:upgrade]。

## Side Effects

- 每个 upgrade 对共享库执行 DDL；对应 downgrade 执行反向 DDL。
- `qa0003` 的 downgrade 只能近似重建 system 维度，数据可能丢失，仅用于开发环境回退。

## Verification

- Run: `cd qa && uv run pytest -q`