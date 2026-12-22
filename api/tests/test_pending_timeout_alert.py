"""dev_task pending/queued 超时告警：通知一次、24h 去重、池/归档跳过。"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select

from vega import jobs as jobs_mod
from vega.models import DevTask, NotifyLog, Person, Requirement, SystemOwner, utcnow


def _patch_notify(monkeypatch, calls: list[dict]) -> None:
    async def fake(db, group, content, *, reason, mention=None):
        mention = list(mention or [])
        calls.append(
            {
                "group": group,
                "content": content,
                "reason": reason,
                "mention": mention,
                "mention_ids": {p.id for p in mention},
            }
        )
        db.add(
            NotifyLog(
                group_id=group.id,
                content=content,
                reason=reason,
                ok=False,
            )
        )
        await db.commit()
        return False

    monkeypatch.setattr(jobs_mod, "notify", fake)


async def _seed_task(
    db,
    seeded,
    *,
    status: str = "pending",
    age_minutes: int = 45,
    dispatch_error: str | None = None,
    req_status: str = "confirmed",
    claimant_id: int | None = None,
) -> tuple[DevTask, Requirement]:
    suffix = uuid.uuid4().hex[:8]
    req = Requirement(
        system_id=seeded["project"].id,
        code=f"REQ-PND-{suffix}",
        title=f"待派发测试-{suffix}",
        status=req_status,
        claimant_id=claimant_id,
    )
    db.add(req)
    await db.flush()
    task = DevTask(
        requirement_id=req.id,
        system_id=seeded["project"].id,
        code=f"TASK-REQ-PND-{suffix}",
        title="长时间未派发",
        status=status,
        creator_id=seeded["person"].id,
        dispatch_error=dispatch_error,
        updated_at=utcnow() - timedelta(minutes=age_minutes),
    )
    db.add(task)
    await db.commit()
    return task, req


async def test_pending_timeout_alert_once_and_dedup(db, seeded, monkeypatch):
    calls: list[dict] = []
    _patch_notify(monkeypatch, calls)
    owner = Person(name="项目负责人-超时", octo_uid="uid-owner-timeout")
    claimant = Person(name="需求认领人-超时", octo_uid="uid-claimant-timeout")
    db.add_all([owner, claimant])
    await db.flush()
    db.add(SystemOwner(system_id=seeded["project"].id, person_id=owner.id))
    await db.commit()
    seeded["person"].octo_uid = "uid-creator-timeout"

    pending, pending_req = await _seed_task(
        db,
        seeded,
        status="pending",
        age_minutes=45,
        dispatch_error="该成员未绑定本研发组的 GitLab 账号",
        claimant_id=claimant.id,
    )
    queued, _ = await _seed_task(db, seeded, status="queued", age_minutes=61)
    _fresh, _ = await _seed_task(db, seeded, status="pending", age_minutes=5)
    _pool, _ = await _seed_task(db, seeded, status="pending", age_minutes=90, req_status="pool")
    _archived, _ = await _seed_task(
        db, seeded, status="queued", age_minutes=90, req_status="archived"
    )

    stats = await jobs_mod.dev_pending_timeout_alert(db)
    assert stats["alerted"] == 2
    assert len(calls) == 2
    by_code = {pending.code: calls[0], queued.code: calls[1]}
    pending_call = by_code[pending.code]
    assert pending_call["reason"] == "task_pending_timeout"
    assert f"⏳ 开发任务 {pending.code} 已 45 分钟未派发（状态：pending）" in pending_call["content"]
    assert "该成员未绑定本研发组的 GitLab 账号" in pending_call["content"]
    assert pending_req.code in pending_call["content"]
    assert f"/reqs/{pending_req.id}" in pending_call["content"]
    assert {seeded["person"].id, owner.id, claimant.id} <= pending_call["mention_ids"]
    assert f"⏳ 开发任务 {queued.code} 已 61 分钟未派发（状态：queued）" in by_code[queued.code][
        "content"
    ]

    # 24h 内重复扫描不再重复通知
    again = await jobs_mod.dev_pending_timeout_alert(db)
    assert again["alerted"] == 0
    assert again["skipped"] == 2
    assert len(calls) == 2


async def test_pending_timeout_alert_dedup_expires_after_24h(db, seeded, monkeypatch):
    calls: list[dict] = []
    _patch_notify(monkeypatch, calls)
    task, _ = await _seed_task(db, seeded, status="pending", age_minutes=40)

    assert (await jobs_mod.dev_pending_timeout_alert(db))["alerted"] == 1
    log = await db.scalar(
        select(NotifyLog).where(
            NotifyLog.reason == "task_pending_timeout",
            NotifyLog.content.contains(task.code),
        )
    )
    log.created_at = utcnow() - timedelta(hours=25)
    await db.commit()

    stats = await jobs_mod.dev_pending_timeout_alert(db)
    assert stats["alerted"] == 1
    assert len(calls) == 2
    assert all(task.code in c["content"] for c in calls)


async def test_pending_timeout_alert_env_threshold(db, seeded, monkeypatch):
    calls: list[dict] = []
    _patch_notify(monkeypatch, calls)
    _task, _ = await _seed_task(db, seeded, status="pending", age_minutes=15)

    monkeypatch.setenv("PENDING_ALERT_MINUTES", "30")
    assert (await jobs_mod.dev_pending_timeout_alert(db))["alerted"] == 0

    monkeypatch.setenv("PENDING_ALERT_MINUTES", "10")
    stats = await jobs_mod.dev_pending_timeout_alert(db)
    assert stats["alerted"] == 1
    assert "已 15 分钟未派发" in calls[0]["content"]


def test_pending_alert_minutes_invalid_falls_back(monkeypatch):
    monkeypatch.delenv("PENDING_ALERT_MINUTES", raising=False)
    assert jobs_mod.pending_alert_minutes() == 30
    monkeypatch.setenv("PENDING_ALERT_MINUTES", "abc")
    assert jobs_mod.pending_alert_minutes() == 30
    monkeypatch.setenv("PENDING_ALERT_MINUTES", "0")
    assert jobs_mod.pending_alert_minutes() == 30
    monkeypatch.setenv("PENDING_ALERT_MINUTES", "12")
    assert jobs_mod.pending_alert_minutes() == 12