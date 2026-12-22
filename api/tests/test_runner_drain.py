"""runner 优雅退出：draining 标志停止认领、等待执行中任务到超时。"""

from __future__ import annotations

import asyncio

from vega.runner import RUNNER_DRAIN_SECONDS_DEFAULT, Runner, _runner_drain_seconds


class _BlockingClient:
    def __init__(self) -> None:
        self.calls = 0
        self.started = asyncio.Event()

    async def get(self, url, params=None):
        self.calls += 1
        self.started.set()
        await asyncio.sleep(30)


async def test_request_drain_stops_worker_loop_claiming(tmp_path):
    runner = Runner(workdir=tmp_path)
    runner.client = _BlockingClient()
    loop = asyncio.create_task(runner.worker_loop())
    await asyncio.wait_for(runner.client.started.wait(), timeout=1)

    runner.request_drain()
    assert runner.draining is True
    await asyncio.wait_for(loop, timeout=1)
    # 排空后长轮询被中断且不再发起新的认领请求
    assert runner.client.calls == 1


async def test_drain_waits_for_running_tasks(tmp_path):
    runner = Runner(workdir=tmp_path)
    finished = asyncio.Event()

    async def short_task():
        await asyncio.sleep(0.02)
        finished.set()

    t = asyncio.create_task(short_task())
    runner._running.add(t)
    t.add_done_callback(runner._task_done)
    await runner.drain(timeout=1)
    assert finished.is_set()
    assert runner.draining is True
    assert runner._running == set()


async def test_drain_timeout_cancels_stuck_tasks(tmp_path):
    runner = Runner(workdir=tmp_path)
    started = asyncio.Event()

    async def stuck_task():
        started.set()
        await asyncio.sleep(30)

    t = asyncio.create_task(stuck_task())
    runner._running.add(t)
    t.add_done_callback(runner._task_done)
    await started.wait()
    await runner.drain(timeout=0.05)
    assert t.cancelled()
    assert runner._running == set()


def test_drain_seconds_env_override(monkeypatch):
    monkeypatch.delenv("RUNNER_DRAIN_SECONDS", raising=False)
    assert _runner_drain_seconds() == float(RUNNER_DRAIN_SECONDS_DEFAULT)
    monkeypatch.setenv("RUNNER_DRAIN_SECONDS", "12")
    assert _runner_drain_seconds() == 12.0
    monkeypatch.setenv("RUNNER_DRAIN_SECONDS", "not-a-number")
    assert _runner_drain_seconds() == float(RUNNER_DRAIN_SECONDS_DEFAULT)
    monkeypatch.setenv("RUNNER_DRAIN_SECONDS", "-1")
    assert _runner_drain_seconds() == float(RUNNER_DRAIN_SECONDS_DEFAULT)