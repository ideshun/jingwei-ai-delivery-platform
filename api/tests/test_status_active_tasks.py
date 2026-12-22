"""GET /api/status 增加 active_tasks 概览，原有字段保持兼容。"""

from __future__ import annotations

import uuid

from conftest import login_as

from vega.models import DevTask, Requirement, RunnerTask


async def test_status_active_tasks_fields(client, db, seeded):
    token, _ = await login_as(client, db, seeded["person"].gitlab_username)
    client.headers["Authorization"] = f"Bearer {token}"
    suffix = uuid.uuid4().hex[:8]
    req = Requirement(
        system_id=seeded["project"].id,
        code=f"REQ-STA-{suffix}",
        title="状态活跃任务测试",
        status="confirmed",
    )
    db.add(req)
    await db.flush()
    running_dev = DevTask(
        requirement_id=req.id,
        system_id=seeded["project"].id,
        code=f"TASK-REQ-STA-{suffix}",
        title="运行中的任务",
        status="running",
        creator_id=seeded["person"].id,
    )
    db.add(running_dev)
    await db.flush()
    rt_running = RunnerTask(
        type="dev_task",
        payload={"dev_task_id": running_dev.id},
        status="running",
        dev_task_id=running_dev.id,
        requirement_id=req.id,
    )
    rt_claimed = RunnerTask(
        type="plan_turn",
        payload={},
        status="claimed",
        requirement_id=req.id,
    )
    db.add_all([rt_running, rt_claimed])
    await db.commit()

    r = await client.get("/api/status")
    assert r.status_code == 200, r.text
    body = r.json()
    # 原有字段保持不变
    assert {"runners", "queue", "am"} <= set(body)
    active = body["active_tasks"]
    assert active["count"] >= 2
    active_ids = {t["id"] for t in active["runner_tasks"]}
    assert {rt_running.id, rt_claimed.id} <= active_ids
    by_id = {t["id"]: t for t in active["runner_tasks"]}
    assert by_id[rt_running.id]["type"] == "dev_task"
    assert by_id[rt_running.id]["status"] == "running"
    assert by_id[rt_running.id]["dev_task_id"] == running_dev.id
    assert by_id[rt_claimed.id]["status"] == "claimed"
    assert running_dev.code in active["dev_task_codes"]
    assert any(d["code"] == running_dev.code for d in active["dev_tasks"])