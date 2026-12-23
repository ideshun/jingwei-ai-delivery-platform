"""Pipeline Hook 识别成功的 Deploy 阶段 job 作为部署信号。

共享 CI 模板的 Deploy job 未声明 environment，GitLab 不发 Deployment Hook；
这里验证从 pipeline payload.builds 识别部署、环境名回退、分支校验与幂等。
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from vega.models import DeployEvent
from vega.routers.webhooks import _pipeline_deploy_signal

SHA = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"


@pytest.fixture
def deploy_calls(monkeypatch):
    """拦掉后台处理，只记录触发了哪些 DeployEvent。"""
    calls: list[int] = []

    async def fake_handle(db, event_id):
        calls.append(event_id)
        return {}

    monkeypatch.setattr("vega.deploy.handle_deploy_event", fake_handle)
    return calls


def _pipeline_payload(
    project,
    *,
    status: str = "success",
    ref: str = "refs/heads/nightly",
    sha: str = SHA,
    builds: list[dict] | None = None,
    environment: str | None = None,
) -> dict:
    payload = {
        "object_kind": "pipeline",
        "object_attributes": {"id": 357845, "status": status, "ref": ref, "sha": sha},
        "project": {"id": project.gitlab_project_id, "path_with_namespace": project.path},
        "builds": builds if builds is not None else [],
    }
    if environment is not None:
        payload["environment"] = environment
    return payload


async def _post_pipeline(client, group, payload) -> None:
    r = await client.post(
        "/webhooks/gitlab",
        json=payload,
        headers={"X-Gitlab-Event": "Pipeline Hook", "X-Gitlab-Token": group.webhook_secret},
    )
    assert r.status_code == 200, r.text


async def _deploy_events(db, project) -> list[DeployEvent]:
    return list(
        (await db.scalars(select(DeployEvent).where(DeployEvent.system_id == project.id))).all()
    )


async def test_pipeline_deploy_success_creates_event_and_triggers_handler(
    client, db, seeded, deploy_calls
):
    project = seeded["project"]
    project.deploy_refs = ["nightly"]
    await db.commit()
    payload = _pipeline_payload(
        project,
        builds=[
            {"id": 1, "name": "Unit-Test", "stage": "test", "status": "success"},
            {
                "id": 2,
                "name": "Deploy-Wukuan_Platform_Base",
                "stage": "Deploy",
                "status": "success",
                "web_url": "https://gitlab.test/jobs/2",
            },
        ],
    )

    await _post_pipeline(client, seeded["group"], payload)

    events = await _deploy_events(db, project)
    assert len(events) == 1
    ev = events[0]
    assert ev.environment == "nightly"  # Deploy job 无 environment → 回退 ref
    assert ev.ref == "nightly"
    assert ev.sha == SHA
    assert ev.status == "success"
    assert ev.payload["source"] == "pipeline_hook"
    assert ev.payload["pipeline"]["id"] == 357845
    assert ev.payload["build"]["name"] == "Deploy-Wukuan_Platform_Base"
    assert deploy_calls == [ev.id]

    # 同一 pipeline/sha 重复 hook：既有去重挡住，不重复落库也不重复触发
    await _post_pipeline(client, seeded["group"], payload)
    assert len(await _deploy_events(db, project)) == 1
    assert deploy_calls == [ev.id]


@pytest.mark.parametrize("job_status", ["failed", "running", "canceled"])
async def test_pipeline_deploy_job_not_success_is_ignored(
    client, db, seeded, deploy_calls, job_status
):
    project = seeded["project"]
    project.deploy_refs = ["nightly"]
    await db.commit()
    payload = _pipeline_payload(
        project,
        builds=[
            {"id": 2, "name": "Deploy-Wukuan", "stage": "Deploy", "status": job_status},
        ],
    )

    await _post_pipeline(client, seeded["group"], payload)

    assert await _deploy_events(db, project) == []
    assert deploy_calls == []


async def test_pipeline_failed_does_not_create_deploy_event(
    client, db, seeded, deploy_calls, monkeypatch
):
    """pipeline 整体不是 success，即使 build 里出现 Deploy success 也不落部署事件。"""
    async def fake_ci(*_a, **_k):
        return None

    monkeypatch.setattr("vega.routers.webhooks.ci_failure_analysis", fake_ci)
    project = seeded["project"]
    project.deploy_refs = ["nightly"]
    await db.commit()
    payload = _pipeline_payload(
        project,
        status="failed",
        builds=[{"id": 2, "name": "Deploy-Wukuan", "stage": "Deploy", "status": "success"}],
    )

    await _post_pipeline(client, seeded["group"], payload)

    assert await _deploy_events(db, project) == []
    assert deploy_calls == []


async def test_pipeline_non_deploy_job_success_is_ignored(client, db, seeded, deploy_calls):
    project = seeded["project"]
    project.deploy_refs = ["nightly"]
    await db.commit()
    payload = _pipeline_payload(
        project,
        builds=[
            {"id": 1, "name": "Package", "stage": "Package", "status": "success"},
            {"id": 2, "name": "Notify", "stage": "Notify", "status": "success"},
        ],
    )

    await _post_pipeline(client, seeded["group"], payload)

    assert await _deploy_events(db, project) == []
    assert deploy_calls == []


async def test_pipeline_deploy_ref_not_in_deploy_refs_is_ignored(
    client, db, seeded, deploy_calls
):
    project = seeded["project"]
    project.deploy_refs = ["master"]
    await db.commit()
    payload = _pipeline_payload(
        project,
        ref="refs/heads/nightly",
        builds=[{"id": 2, "name": "Deploy-Wukuan", "stage": "Deploy", "status": "success"}],
    )

    await _post_pipeline(client, seeded["group"], payload)

    assert await _deploy_events(db, project) == []
    assert deploy_calls == []


async def test_empty_deploy_refs_falls_back_to_mr_target_branch(
    client, db, seeded, deploy_calls
):
    """deploy_refs 为空（[] 或 null）时回退 mr_target_branch，nightly 仍可通过。"""
    project = seeded["project"]
    project.deploy_refs = []
    project.mr_target_branch = "nightly"
    await db.commit()
    payload = _pipeline_payload(
        project,
        ref="refs/heads/nightly",
        builds=[{"id": 2, "name": "Deploy-Wukuan", "stage": "Deploy", "status": "success"}],
    )

    await _post_pipeline(client, seeded["group"], payload)

    events = await _deploy_events(db, project)
    assert len(events) == 1
    assert events[0].environment == "nightly"
    assert deploy_calls == [events[0].id]


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        ("prod", "prod"),
        ({"name": "staging"}, "staging"),
    ],
)
async def test_deploy_job_environment_takes_priority_over_ref(
    client, db, seeded, deploy_calls, environment, expected
):
    project = seeded["project"]
    project.deploy_refs = ["nightly"]
    await db.commit()
    payload = _pipeline_payload(
        project,
        ref="refs/heads/nightly",
        builds=[
            {
                "id": 2,
                "name": "Deploy-Wukuan",
                "stage": "Deploy",
                "status": "success",
                "environment": environment,
            }
        ],
    )

    await _post_pipeline(client, seeded["group"], payload)

    events = await _deploy_events(db, project)
    assert len(events) == 1
    assert events[0].environment == expected
    assert events[0].ref == "nightly"


async def test_payload_environment_used_when_job_has_none(client, db, seeded, deploy_calls):
    project = seeded["project"]
    project.deploy_refs = ["nightly"]
    await db.commit()
    payload = _pipeline_payload(
        project,
        ref="refs/heads/nightly",
        environment={"name": "qa-top"},
        builds=[{"id": 2, "name": "Deploy-Wukuan", "stage": "Deploy", "status": "success"}],
    )

    await _post_pipeline(client, seeded["group"], payload)

    events = await _deploy_events(db, project)
    assert len(events) == 1
    assert events[0].environment == "qa-top"


def test_pipeline_deploy_signal_stage_case_insensitive_and_lowercase():
    payload = {
        "object_attributes": {
            "status": "success",
            "ref": "refs/heads/nightly",
            "sha": SHA,
        },
        "builds": [
            {"name": "Deploy-Fe", "stage": " deploy ", "status": "success"},
        ],
    }
    signal = _pipeline_deploy_signal(payload)
    assert signal is not None
    environment, ref, sha, build = signal
    assert (environment, ref, sha) == ("nightly", "nightly", SHA)
    assert build["name"] == "Deploy-Fe"


def test_pipeline_deploy_signal_missing_sha_or_ref_returns_none():
    base = {
        "object_attributes": {"status": "success", "ref": "refs/heads/nightly", "sha": SHA},
        "builds": [{"name": "Deploy-Fe", "stage": "Deploy", "status": "success"}],
    }
    no_sha = {**base, "object_attributes": {**base["object_attributes"], "sha": ""}}
    no_ref = {**base, "object_attributes": {**base["object_attributes"], "ref": ""}}
    assert _pipeline_deploy_signal(no_sha) is None
    assert _pipeline_deploy_signal(no_ref) is None
