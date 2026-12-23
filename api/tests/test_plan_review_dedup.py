"""方案评审去重与取消：同需求同版本同模式同时只允许一条进行中评审，可取消后重发。"""

from __future__ import annotations

import asyncio
import uuid

import httpx
import pytest
from conftest import login_as
from sqlalchemy import select

from vega.db import sessionmaker
from vega.models import PlanReview, PlanVersion, Requirement, RunnerTask


@pytest.fixture
async def review_cleanup(db):
    req_ids: list[int] = []
    yield req_ids
    if not req_ids:
        return
    for rt in (
        await db.scalars(select(RunnerTask).where(RunnerTask.requirement_id.in_(req_ids)))
    ).all():
        rt.status = "done"
    await db.commit()


async def _login(client, db, seeded) -> str:
    token, _ = await login_as(client, db, seeded["person"].gitlab_username)
    client.headers["Authorization"] = f"Bearer {token}"
    return token


async def _mk_req(client, db, seeded, cleanup, *, with_doc: bool = True) -> int:
    r = await client.post(
        "/api/requirements",
        json={"system_id": seeded["project"].id, "title": f"评审去重-{uuid.uuid4().hex[:6]}"},
    )
    assert r.status_code == 200, r.text
    req_id = r.json()["id"]
    cleanup.append(req_id)
    assert (await client.post(f"/api/requirements/{req_id}/claim")).status_code == 200
    if with_doc:
        r = await client.post(f"/api/requirements/{req_id}/docs/from-ai", json={"content": "# 需求\n"})
        assert r.status_code == 200, r.text
        assert (
            await client.post(f"/api/requirements/{req_id}/docs/{r.json()['id']}/finalize")
        ).status_code == 200
    return req_id


async def _mk_version(client, db, req_id: int, content: str = "# 方案\n") -> int:
    r = await client.post(f"/api/requirements/{req_id}/plan-versions", json={"content": content})
    assert r.status_code == 200, r.text
    await db.commit()
    return r.json()["id"]


async def _reviews_and_tasks(db, req_id: int) -> tuple[list[PlanReview], list[RunnerTask]]:
    await db.commit()
    reviews = list(
        await db.scalars(
            select(PlanReview)
            .where(PlanReview.requirement_id == req_id)
            .order_by(PlanReview.id)
        )
    )
    tasks = list(
        await db.scalars(
            select(RunnerTask)
            .where(RunnerTask.requirement_id == req_id, RunnerTask.type == "egm_review")
            .order_by(RunnerTask.id)
        )
    )
    return reviews, tasks


def _post_review(client, req_id: int, vid: int, mode: str = "light"):
    return client.post(
        f"/api/requirements/{req_id}/plan/review",
        json={"plan_version_id": vid, "mode": mode},
    )


async def test_duplicate_manual_review_returns_existing(client, db, seeded, review_cleanup):
    await _login(client, db, seeded)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    vid = await _mk_version(client, db, req_id)

    r1 = await _post_review(client, req_id, vid)
    assert r1.status_code == 200, r1.text
    rev = r1.json()
    assert rev["status"] == "running"

    r2 = await _post_review(client, req_id, vid)
    assert r2.status_code == 200, r2.text
    assert r2.json()["id"] == rev["id"]

    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert [x.id for x in reviews] == [rev["id"]]
    assert len(tasks) == 1 and tasks[0].status == "queued"
    assert tasks[0].payload["trigger"] == "manual"

    # 同版本不同模式互不阻塞
    r3 = await _post_review(client, req_id, vid, mode="egm")
    assert r3.status_code == 200, r3.text
    assert r3.json()["id"] != rev["id"]
    r4 = await _post_review(client, req_id, vid, mode="egm")
    assert r4.status_code == 200 and r4.json()["id"] == r3.json()["id"]

    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert len(reviews) == 2 and len(tasks) == 2


async def test_auto_adopt_then_manual_review_reuses_running(client, db, seeded, monkeypatch, review_cleanup):
    from vega.config import get_settings

    await _login(client, db, seeded)
    monkeypatch.setattr(get_settings(), "egm_auto_review", True)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    r = await client.post(f"/api/requirements/{req_id}/plan-versions", json={"content": "# 方案A\n"})
    assert r.status_code == 200, r.text
    vid = r.json()["id"]
    await db.commit()

    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert len(reviews) == 1 and reviews[0].status == "running" and reviews[0].plan_version_id == vid
    assert len(tasks) == 1 and tasks[0].status == "queued"
    assert tasks[0].payload["trigger"] == "auto"

    # 自动评审排队中，用户再点「发起评审」：返回同一条评审，不新增任务
    r = await _post_review(client, req_id, vid)
    assert r.status_code == 200, r.text
    assert r.json()["id"] == reviews[0].id
    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert len(reviews) == 1 and len(tasks) == 1


async def test_concurrent_manual_requests_create_single_review(client, db, seeded, review_cleanup):
    await _login(client, db, seeded)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    vid = await _mk_version(client, db, req_id)

    async def post_once():
        async with httpx.AsyncClient(
            transport=client._transport,
            base_url="http://api.test",
            headers=dict(client.headers),
        ) as c:
            return await _post_review(c, req_id, vid)

    res = await asyncio.gather(post_once(), post_once())
    assert [r.status_code for r in res] == [200, 200], [r.text for r in res]
    assert res[0].json()["id"] == res[1].json()["id"]

    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert len(reviews) == 1 and len(tasks) == 1


async def test_concurrent_auto_and_manual_create_single_review(
    client, db, seeded, monkeypatch, review_cleanup, caplog
):
    from vega.routers import requirements as req_mod

    await _login(client, db, seeded)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    vid = await _mk_version(client, db, req_id)

    async def run_auto():
        async with sessionmaker()() as s:
            req = await s.get(Requirement, req_id)
            version = await s.get(PlanVersion, vid)
            await req_mod._auto_review_on_adopt(s, req, version)

    r = await asyncio.gather(run_auto(), _post_review(client, req_id, vid))
    assert r[1].status_code == 200, r[1].text
    assert not any("自动评审投递失败" in rec.getMessage() for rec in caplog.records)

    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert len(reviews) == 1 and len(tasks) == 1
    # 任务与评审在同一次提交里落库，runner_task_id 不留悬空窗口
    assert reviews[0].runner_task_id == tasks[0].id


@pytest.mark.parametrize(
    ("review_status", "task_status"),
    [
        ("failed", "failed"),
        ("incomplete", "done"),
        ("cancelled", "cancelled"),
        ("running", "failed"),
    ],
)
async def test_finished_review_is_not_active(
    client, db, seeded, review_cleanup, review_status, task_status
):
    await _login(client, db, seeded)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    vid = await _mk_version(client, db, req_id)
    r = await _post_review(client, req_id, vid)
    assert r.status_code == 200, r.text
    first_id = r.json()["id"]
    await db.commit()
    review = await db.get(PlanReview, first_id)
    task = await db.get(RunnerTask, review.runner_task_id)
    review.status = review_status
    task.status = task_status
    await db.commit()

    r = await _post_review(client, req_id, vid)
    assert r.status_code == 200, r.text
    assert r.json()["id"] != first_id
    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert len(reviews) == 2 and len(tasks) == 2


async def test_cancel_permissions_idempotent_and_restart(
    client, admin_client, db, seeded, review_cleanup
):
    claimant_token = await _login(client, db, seeded)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    vid = await _mk_version(client, db, req_id)
    r = await _post_review(client, req_id, vid)
    assert r.status_code == 200, r.text
    review_id = r.json()["id"]
    url = f"/api/requirements/{req_id}/plan/reviews/{review_id}/cancel"

    # 非认领人不能取消
    other = f"other-{uuid.uuid4().hex[:6]}"
    token, _ = await login_as(client, db, other)
    client.headers["Authorization"] = f"Bearer {token}"
    r = await client.post(url)
    assert r.status_code == 403, r.text

    # 认领人取消：评审与任务同置 cancelled
    client.headers["Authorization"] = f"Bearer {claimant_token}"
    r = await client.post(url)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "cancelled"
    await db.commit()
    review = await db.get(PlanReview, review_id)
    assert review.status == "cancelled"
    task = await db.get(RunnerTask, review.runner_task_id)
    assert task.status == "cancelled" and task.error == "用户取消评审" and task.finished_at is not None
    finished_at = task.finished_at

    # 幂等：重复取消成功且不改动终态
    r = await client.post(url)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "cancelled"
    await db.commit()
    await db.refresh(task)
    assert task.status == "cancelled" and task.finished_at == finished_at

    # 取消后允许重新发起同版本同模式评审
    r = await _post_review(client, req_id, vid)
    assert r.status_code == 200, r.text
    second_id = r.json()["id"]
    assert second_id != review_id
    reviews, tasks = await _reviews_and_tasks(db, req_id)
    assert len(reviews) == 2 and len(tasks) == 2
    assert tasks[-1].status == "queued"

    # 管理员也可取消（claimant 之外）
    r = await admin_client.post(
        f"/api/requirements/{req_id}/plan/reviews/{second_id}/cancel"
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "cancelled"

    # 不存在的评审 / 不属于该需求的评审 → 404
    r = await client.post(f"/api/requirements/{req_id}/plan/reviews/999999/cancel")
    assert r.status_code == 404
    other_req_id = await _mk_req(client, db, seeded, review_cleanup)
    r = await client.post(
        f"/api/requirements/{other_req_id}/plan/reviews/{second_id}/cancel"
    )
    assert r.status_code == 404


async def test_cancel_only_running_review(client, db, seeded, review_cleanup):
    await _login(client, db, seeded)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    vid = await _mk_version(client, db, req_id)
    r = await _post_review(client, req_id, vid)
    assert r.status_code == 200, r.text
    review_id = r.json()["id"]
    url = f"/api/requirements/{req_id}/plan/reviews/{review_id}/cancel"

    for status in ("done", "failed", "incomplete"):
        await db.execute(
            PlanReview.__table__.update().where(PlanReview.id == review_id).values(status=status)
        )
        await db.commit()
        r = await client.post(url)
        assert r.status_code == 400, (status, r.text)
    # 终态未被误改
    await db.commit()
    row = await db.get(PlanReview, review_id)
    await db.refresh(row)
    assert row.status == "incomplete"


async def test_cancel_running_task_sets_cancelled(client, db, seeded, review_cleanup):
    await _login(client, db, seeded)
    req_id = await _mk_req(client, db, seeded, review_cleanup)
    vid = await _mk_version(client, db, req_id)
    r = await _post_review(client, req_id, vid)
    assert r.status_code == 200, r.text
    review_id = r.json()["id"]
    await db.commit()
    review = await db.get(PlanReview, review_id)
    task = await db.get(RunnerTask, review.runner_task_id)
    task.status = "running"
    await db.commit()

    r = await client.post(f"/api/requirements/{req_id}/plan/reviews/{review_id}/cancel")
    assert r.status_code == 200, r.text
    await db.commit()
    await db.refresh(task)
    assert task.status == "cancelled"
