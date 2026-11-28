"""Build 396: isolated GitHub metadata and retry boundary fixtures."""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "ci_monitor396", Path(__file__).resolve().parents[2] / "scripts/ci_monitor396.py"
)
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)
SHA = "a" * 40
NOW = datetime(2026, 11, 28, 19, 0, tzinfo=UTC)


def fixture():
    run = {
        "id": 42,
        "head_sha": SHA,
        "name": monitor.NAME,
        "path": monitor.WORKFLOW,
        "repository": {"full_name": monitor.REPO},
        "event": "push",
        "head_branch": "main",
        "status": "completed",
        "conclusion": "success",
        "run_attempt": 1,
        "created_at": "2026-11-28T18:00:00Z",
    }
    jobs = [
        {"name": name, "status": "completed", "conclusion": "success"}
        for name in monitor.GATES
    ]
    return run, jobs


def test_six_gates_and_exact_main396():
    run, jobs = fixture()
    assert monitor.assess(run, jobs, SHA, NOW, current_main=True)["independentMainGreen"]
    assert not monitor.assess(run, jobs[:-1], SHA, NOW, current_main=True)["allSixPassed"]
    assert not monitor.assess(run, jobs + [jobs[0]], SHA, NOW)["allSixPassed"]
    assert not monitor.assess(run, jobs, SHA, NOW)["independentMainGreen"]
    with pytest.raises(ValueError, match="IDENTITY"):
        monitor.assess(run, jobs, "b" * 40, NOW)


def test_slow_not_proven_stalled396():
    run, jobs = fixture()
    run.update(status="in_progress", conclusion=None)
    jobs[3].update(
        status="in_progress", conclusion=None, started_at="2026-11-28T18:05:00Z"
    )
    report = monitor.assess(run, jobs, SHA, NOW, current_main=True)
    assert report["nextAction"] == "INSPECT_SLOW_RUNNER_NO_CANCEL"
    assert not report["stallConfirmed"]
    assert not report["retryEligible"]


def test_only_first_completed_timeout_retry396(tmp_path):
    run, jobs = fixture()
    run["conclusion"] = "failure"
    jobs[3]["conclusion"] = "timed_out"
    jobs[-1]["conclusion"] = "failure"
    assert monitor.assess(run, jobs, SHA, NOW, current_main=True)["retryEligible"]
    calls = []

    def client(path, token, *, post=False):
        if post:
            calls.append(path)
            return None
        if path == "/branches/main":
            return {"commit": {"sha": SHA}}
        if "jobs?" in path:
            return {"total_count": len(jobs), "jobs": jobs}
        return run

    report = monitor.retry_once(42, SHA, "fixture", tmp_path, client=client)
    assert report["retryRequested"] and not report["independentMainGreen"]
    with pytest.raises(FileExistsError):
        monitor.retry_once(42, SHA, "fixture", tmp_path, client=client)
    assert calls == ["/actions/runs/42/rerun-failed-jobs"]
    run["run_attempt"] = 2
    assert not monitor.assess(run, jobs, SHA, NOW, current_main=True)["retryEligible"]
    run["run_attempt"] = 1
    jobs[3]["conclusion"] = "failure"
    assert not monitor.assess(run, jobs, SHA, NOW, current_main=True)["retryEligible"]


def test_changed_main_and_incomplete_page_hold396(tmp_path):
    run, jobs = fixture()
    run["conclusion"] = "failure"
    jobs[3]["conclusion"] = "timed_out"

    def client(path, token, *, post=False):
        assert not post
        if path == "/branches/main":
            return {"commit": {"sha": "b" * 40}}
        if "jobs?" in path:
            return {"total_count": len(jobs), "jobs": jobs}
        return run

    with pytest.raises(ValueError, match="NOT_ELIGIBLE"):
        monitor.retry_once(42, SHA, "fixture", tmp_path, client=client)
    assert not list(tmp_path.iterdir())


def test_partial_page_refuses_and_post_is_never_called396():
    run, jobs = fixture()

    def client(path, token, *, post=False):
        assert not post
        if "jobs?" in path:
            return {"total_count": len(jobs) + 1, "jobs": jobs}
        return run

    with pytest.raises(ValueError, match="INCOMPLETE"):
        monitor.observe(42, SHA, client=client)


def test_ambiguous_post_keeps_reservation396(tmp_path):
    run, jobs = fixture()
    run["conclusion"] = "failure"
    jobs[3]["conclusion"] = "timed_out"
    calls = []

    def client(path, token, *, post=False):
        if post:
            calls.append(path)
            raise TimeoutError("ambiguous response")
        if path == "/branches/main":
            return {"commit": {"sha": SHA}}
        if "jobs?" in path:
            return {"total_count": len(jobs), "jobs": jobs}
        return run

    with pytest.raises(TimeoutError):
        monitor.retry_once(42, SHA, "fixture", tmp_path, client=client)
    with pytest.raises(FileExistsError):
        monitor.retry_once(42, SHA, "fixture", tmp_path, client=client)
    assert len(calls) == 1
