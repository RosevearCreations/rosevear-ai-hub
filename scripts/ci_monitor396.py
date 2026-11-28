"""Build 396: bounded CI observation and one exact failed-job retry.

No merge, cancel, skip, workflow edit, host restart or deployment authority.
Read-only by default; an explicitly reviewed timed-out main run may be retried.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

REPO = "RosevearCreations/rosevear-ai-hub"
API = "https://api.github.com/repos/" + REPO
WORKFLOW = ".github/workflows/foundation.yml"
NAME = "Foundation, Backend, Web and Desktop Checks"
GATES = ("docs-foundation", "backend", "web", "backup-windows", "desktop-windows", "ci-budget")
SHA = re.compile(r"^[0-9a-f]{40}$")
ACTIVE = {"queued", "in_progress", "waiting", "pending", "requested"}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def elapsed(value, now):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        age = (now - stamp).total_seconds()
        return int(age) if age >= 0 else None
    except (ValueError, TypeError, AttributeError):
        return None


def assess(run, jobs, expected_sha, now, *, current_main=False):
    require(bool(SHA.fullmatch(expected_sha)), "EXACT_SHA_REQUIRED")
    require(
        run.get("head_sha") == expected_sha
        and run.get("name") == NAME
        and run.get("path") == WORKFLOW
        and run.get("repository", {}).get("full_name") == REPO,
        "RUN_IDENTITY_MISMATCH",
    )
    require(
        run.get("event") == "pull_request"
        or (run.get("event") == "push" and run.get("head_branch") == "main"),
        "RUN_SCOPE_MISMATCH",
    )
    rows = []
    valid = True
    timed_out = []
    other_failure = []
    for name in GATES:
        matches = [job for job in jobs if job.get("name") == name]
        if len(matches) != 1:
            valid = False
            rows.append({"gate": name, "state": "missing_or_duplicate"})
            continue
        job = matches[0]
        status = job.get("status")
        conclusion = job.get("conclusion")
        age = elapsed(job.get("started_at"), now)
        queue_age = elapsed(job.get("created_at") or run.get("created_at"), now)
        if status == "completed":
            state = "passed" if conclusion == "success" else "not_passed"
            if conclusion == "timed_out" and name != "ci-budget":
                timed_out.append(name)
            elif conclusion != "success":
                other_failure.append((name, conclusion))
        elif status == "in_progress":
            state = (
                "suspected_slow"
                if age is not None and age >= 2700
                else "running"
                if age is not None
                else "timing_unknown"
            )
        elif status in ACTIVE:
            state = (
                "queue_delayed"
                if queue_age is not None and queue_age >= 900
                else "queued"
                if queue_age is not None
                else "timing_unknown"
            )
        else:
            state = "unknown"
        rows.append({"gate": name, "state": state, "runningAgeSeconds": (
            age if status == "in_progress" else None
        )})
    green = (
        valid and run.get("status") == "completed" and run.get("conclusion") == "success"
        and all(row["state"] == "passed" for row in rows)
    )
    # A failed downstream budget gate can be a consequence of a timed-out
    # prerequisite; ordinary test failures, cancellations and missing jobs
    # never qualify. Only attempt one may receive a single retry.
    retry = (
        current_main and run.get("event") == "push" and run.get("head_branch") == "main"
        and run.get("status") == "completed" and run.get("conclusion") in {"failure", "timed_out"}
        and type(run.get("run_attempt")) is int and run["run_attempt"] == 1
        and valid and all(row["state"] in {"passed", "not_passed"} for row in rows)
        and bool(timed_out)
        and all(name == "ci-budget" and result in {"failure", "skipped"}
                for name, result in other_failure)
    )
    return {
        "runId": run.get("id"), "headSha": expected_sha, "attempt": run.get("run_attempt"),
        "observedAt": now.isoformat(), "gates": rows, "allSixPassed": green,
        "independentMainGreen": green and current_main and run.get("event") == "push",
        "retryEligible": retry, "stallConfirmed": False,
        "nextAction": (
            "NO_RETRY_GREEN" if green else "ONE_REVIEWED_FAILED_JOB_RETRY" if retry
            else "INSPECT_SLOW_RUNNER_NO_CANCEL" if any(
                row["state"] in {"suspected_slow", "queue_delayed"} for row in rows
            ) else "WAIT_FOR_EVIDENCE" if run.get("status") in ACTIVE
            else "REVIEW_FAILURE_OR_MISSING_EVIDENCE"
        ),
        "physicalRuntimeVerified": False,
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("REDIRECT_REFUSED")


def github(path, token="", *, post=False):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Rosevear-CI-396"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(
        API + path, headers=headers, method="POST" if post else "GET",
        data=b"" if post else None,
    )
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=15) as response:
        if post:
            require(response.status == 201, "RETRY_NOT_ACCEPTED")
            return None
        raw = response.read(2_000_001)
        require(len(raw) <= 2_000_000, "RESPONSE_TOO_LARGE")
        return json.loads(raw)


def observe(run_id, sha, token="", *, client=github):
    run = client(f"/actions/runs/{run_id}", token)
    require(run.get("id") == run_id, "RUN_ID_MISMATCH")
    page = client(f"/actions/runs/{run_id}/jobs?per_page=100", token)
    jobs = page.get("jobs")
    require(
        isinstance(jobs, list) and type(page.get("total_count")) is int
        and page["total_count"] == len(jobs) <= 100,
        "JOB_EVIDENCE_INCOMPLETE",
    )
    main = client("/branches/main", token)["commit"]["sha"]
    return assess(run, jobs, sha, datetime.now(UTC), current_main=(main == sha))


def retry_once(run_id, sha, token, ledger, *, client=github):
    require(bool(token), "EXPLICIT_ACTIONS_WRITE_TOKEN_REQUIRED")
    report = observe(run_id, sha, token, client=client)
    require(report["retryEligible"], "RETRY_NOT_ELIGIBLE")
    # Reserve before POST. An ambiguous network failure must not be retried
    # blindly. Use an existing private directory, no overwrite or deletion.
    require(ledger.is_dir() and not ledger.is_symlink(), "PRIVATE_LEDGER_REQUIRED")
    reservation = ledger / f"ci396-{run_id}-attempt1.json"
    with reservation.open("x", encoding="utf-8") as stream:
        json.dump({"runId": run_id, "sha": sha, "state": "reserved"}, stream)
        stream.flush()
        os.fsync(stream.fileno())
    # Re-read exact run/branch immediately before the only mutating request.
    current = observe(run_id, sha, token, client=client)
    require(current["retryEligible"], "RETRY_EVIDENCE_CHANGED")
    client(f"/actions/runs/{run_id}/rerun-failed-jobs", token, post=True)
    return {"runId": run_id, "headSha": sha, "retryRequested": True,
            "independentMainGreen": False, "physicalRuntimeVerified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--retry-reviewed-timeout", action="store_true")
    parser.add_argument("--private-ledger", type=Path)
    args = parser.parse_args()
    require(args.run_id > 0 and bool(SHA.fullmatch(args.expected_sha)), "INVALID_EXACT_ID")
    token = os.environ.get("GH_TOKEN", "")
    if args.retry_reviewed_timeout:
        require(args.private_ledger is not None, "PRIVATE_LEDGER_REQUIRED")
        report = retry_once(args.run_id, args.expected_sha, token, args.private_ledger)
    else:
        report = observe(args.run_id, args.expected_sha, token)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as error:
        rate = error.code == 429 or (
            error.code == 403 and error.headers.get("X-RateLimit-Remaining") == "0"
        )
        print(json.dumps({"state": "RATE_LIMIT_HOLD" if rate else "HTTP_HOLD",
                          "httpStatus": error.code, "independentMainGreen": False}))
        sys.exit(1)
    except Exception as error:
        # No raw remote response, token, local path or job output is logged.
        print(json.dumps({"state": "OBSERVATION_OR_RETRY_HOLD",
                          "errorClass": type(error).__name__, "independentMainGreen": False}))
        sys.exit(1)
