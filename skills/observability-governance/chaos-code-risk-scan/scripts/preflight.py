#!/usr/bin/env python3
"""Resolve the repository and which scan this run is.

A positive DRONE_PULL_REQUEST is a CIRiskScan. That run has no scan yet, so
scanIdentity stays empty. The script
fetches the target branch and records the merge-base as baseSHA. Any other
value is a CodeRepository scan and does not fetch. A code scan keeps
CHAOS_RISK_SCAN_ID only when the UI already created the scan.

Usage: preflight.py [--repo PATH] --out FILE

On failure the script still writes --out when that path is a file. The object
has scanIdentity and error. scanIdentity is set only for a UI code scan. A CI
failure and a code scan with no UI scan leave it empty, and the caller does
not mark a scan ERRORED.
"""

import argparse
import os
import subprocess
import sys
from typing import Optional

from _common import (
    existing_scan_identity, git, git_or_none, normalize_repo_url, pull_request_number, write_json,
)


def has_origin(path: str) -> bool:
    if git_or_none(path, "rev-parse", "--is-inside-work-tree") != "true":
        return False
    return bool(git_or_none(path, "remote", "get-url", "origin"))


def resolve_repo(named: str) -> str:
    """Use the named path, else the workspace git root, else its child checkout."""
    if named:
        path = os.path.abspath(named)
        if not has_origin(path):
            raise SystemExit("error: {} has no origin remote".format(path))
        return path
    workspace = os.path.abspath(os.environ.get("HARNESS_WORKSPACE") or "/harness")
    if has_origin(workspace):
        return workspace
    if os.path.isdir(workspace):
        for name in sorted(os.listdir(workspace)):
            if name.startswith("."):
                continue
            child = os.path.join(workspace, name)
            if os.path.isdir(child) and has_origin(child):
                return os.path.abspath(child)
    raise SystemExit("error: no git checkout with an origin remote")


def env_text(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def classify(pr_raw: str, target_raw: str, scan_id_raw: str) -> dict:
    """Decide the scan type. baseSHA is filled later, and only for a pull request.

    A pull request has no scan yet, so its scanIdentity is empty. A code scan
    keeps scan_id_raw when the UI created that scan.
    """
    number = pull_request_number(pr_raw)
    if not number:
        return {
            "scanType": "CodeRepository",
            "pullRequestNumber": "",
            "targetBranch": "",
            "baseSHA": "",
            "scanIdentity": existing_scan_identity(False, scan_id_raw),
        }
    target = target_raw.strip()
    if not target or target.lower() == "null":
        target = ""
    return {
        "scanType": "CIRiskScan",
        "pullRequestNumber": number,
        "targetBranch": target,
        "baseSHA": "",
        "scanIdentity": existing_scan_identity(True, scan_id_raw),
    }


def broker_rejected_v2(detail: str) -> bool:
    """The in-cluster git broker answers protocol v2 with HTTP 400."""
    text = (detail or "").lower()
    return "400" in text or "acknowledgment" in text


def fetch_target(repo: str, target: str) -> None:
    """Use an existing target ref, or fetch it once with a protocol-v0 retry."""
    if git_or_none(repo, "rev-parse", "--verify", "refs/remotes/origin/{}".format(target)):
        return
    try:
        git(repo, "fetch", "--depth=1", "origin", target)
        return
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip() or "git fetch failed"
        if not broker_rejected_v2(detail):
            raise SystemExit("error: could not fetch origin/{}: {}".format(target, detail))
    try:
        git(repo, "-c", "protocol.version=0", "fetch", "--depth=1", "origin", target)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip() or "git fetch failed"
        raise SystemExit("error: could not fetch origin/{}: {}".format(target, detail))


def merge_base(repo: str, target: str) -> str:
    if not target:
        raise SystemExit("error: DRONE_TARGET_BRANCH is required for a pull request scan")
    fetch_target(repo, target)
    ref = "origin/{}".format(target)
    try:
        return git(repo, "merge-base", "HEAD", ref).strip()
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip() or "git merge-base failed"
        raise SystemExit("error: could not resolve merge-base of HEAD and {}: {}".format(ref, detail))


def build_preflight(repo: str, pr_raw: str, target_raw: str, scan_id_raw: str) -> dict:
    if git_or_none(repo, "rev-parse", "--is-inside-work-tree") != "true":
        raise SystemExit("error: {} is not a git work tree".format(repo))
    origin = git_or_none(repo, "remote", "get-url", "origin")
    if not origin:
        raise SystemExit("error: {} has no origin remote".format(repo))
    branch = git_or_none(repo, "rev-parse", "--abbrev-ref", "HEAD") or ""
    if branch == "HEAD":
        branch = ""
    commit = git(repo, "rev-parse", "HEAD").strip()
    dirty = bool(git_or_none(repo, "status", "--porcelain"))
    chosen = classify(pr_raw, target_raw, scan_id_raw)
    if chosen["scanType"] == "CIRiskScan":
        chosen["baseSHA"] = merge_base(repo, chosen["targetBranch"])
    return {
        "repo": repo,
        "originURL": origin,
        "repoURL": normalize_repo_url(origin),
        "branch": branch,
        "commitSHA": commit,
        "dirty": dirty,
        "org": env_text("HARNESS_ORG_ID"),
        "project": env_text("HARNESS_PROJECT_ID"),
        **chosen,
    }


def failure_message(exc: SystemExit) -> str:
    code = exc.code
    if isinstance(code, str) and code.strip():
        return code.strip()
    return "error: preflight failed"


def record_failure(out: str, exc: SystemExit, scan_id_raw: str, pr_raw: str = "") -> None:
    """Write the error. A pull request has no scan to mark ERRORED."""
    if not out or out == "-":
        return
    identity = existing_scan_identity(bool(pull_request_number(pr_raw)), scan_id_raw)
    try:
        write_json(out, {"scanIdentity": identity, "error": failure_message(exc)})
    except OSError:
        return


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default="", help="repository path; otherwise the workspace checkout")
    parser.add_argument("--out", default="-")
    args = parser.parse_args(argv)
    scan_id_raw = env_text("CHAOS_RISK_SCAN_ID")
    try:
        repo = resolve_repo(args.repo)
        body = build_preflight(
            repo,
            env_text("DRONE_PULL_REQUEST"),
            env_text("DRONE_TARGET_BRANCH"),
            scan_id_raw,
        )
    except SystemExit as exc:
        record_failure(args.out, exc, scan_id_raw, env_text("DRONE_PULL_REQUEST"))
        raise
    write_json(args.out, body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
