#!/usr/bin/env python3
"""Build the MCP payloads for a code scan or a CI pull-request scan.

  scan      body for harness_create, or for harness_update when a scan already exists
  findings  body for harness_execute(resource_type=chaos_risk_scan, action=submit_findings)

The scan type, pull request number, target branch, base SHA, and an existing
scan identity come from preflight.json (--context). A pull request scan without
baseSHA exits 1. A code scan omits the pull request fields.

Usage:
  build_payload.py scan --inventory INVENTORY.json --context PREFLIGHT.json [--link MODULE=SERVICE ...] --out FILE
  build_payload.py findings --findings VALID.json --context PREFLIGHT.json --out FILE
"""

import argparse
import sys
import time
from typing import List, Optional, Tuple

from _common import (
    MAX_FINDINGS, load_json, normalize_module, pull_request_number, scan_identity, slug, unwrap_list, write_json,
)

FINDING_FIELDS = (
    "riskRuleId", "riskName", "description", "impact", "module",
    "evidence", "remediation", "resilienceTestingRec", "codeLocations", "callSiteCount",
)
CI_FINDING_TAG = "ciRange:pullRequest"
PROVIDERS = {"github.com": "github", "gitlab.com": "gitlab", "bitbucket.org": "bitbucket"}


def provider_for(repo_url: str) -> str:
    host = repo_url.split("/", 1)[0]
    if host in PROVIDERS:
        return PROVIDERS[host]
    if "harness" in host:
        return "harness"
    return "git"


def parse_links(links: List[str]) -> List[dict]:
    out, seen = [], set()
    for link in links:
        module, sep, service = link.partition("=")
        module, service = normalize_module(module), service.strip()
        if not sep or not service:
            raise SystemExit("error: --link must be MODULE=SERVICE_IDENTITY, got {!r}".format(link))
        if module in seen:
            raise SystemExit("error: module {} is linked more than once".format(module))
        seen.add(module)
        out.append({"module": module, "chaosServiceIdentity": service})
    return out


def scan_request(context: Optional[dict], pr: str, target: str, base: str) -> Tuple[str, str, str, str]:
    """Return pull request number, target branch, base SHA, and an existing scan identity."""
    if context and context.get("scanType") in ("CIRiskScan", "CodeRepository"):
        identity = scan_identity(context.get("scanIdentity"))
        if context.get("scanType") == "CodeRepository":
            return "", "", "", identity
        number = pull_request_number(str(context.get("pullRequestNumber") or ""))
        target_branch = (context.get("targetBranch") or "").strip()
        base_sha = (context.get("baseSHA") or "").strip()
        return number, target_branch, base_sha, identity
    return pull_request_number(pr), (target or "").strip(), (base or "").strip(), ""


def is_pull_request(context: Optional[dict], pr: str) -> bool:
    if context and context.get("scanType") == "CIRiskScan":
        return True
    if context and context.get("scanType") == "CodeRepository":
        return False
    return bool(pull_request_number(pr))


def build_scan(inventory: dict, links: List[str], pr: str, target_branch: str, base_sha: str,
               existing_identity: str = "") -> dict:
    repo = inventory["repo"]
    repo_url, commit = repo.get("repoURL"), repo.get("commitSHA")
    if not repo_url:
        raise SystemExit("error: the repository has no origin remote; set one so risks can be keyed to it")
    repo_name = repo_url.rsplit("/", 1)[-1]
    short = (commit or "")[:8]
    pr_number = pull_request_number(pr)

    modules = {m["path"] for m in inventory.get("modules", [])}
    linked = parse_links(links)
    unknown = [item["module"] for item in linked if item["module"] not in modules]
    if unknown:
        print("warning: linked modules not detected by inventory: {}".format(", ".join(unknown)), file=sys.stderr)

    source = {"repoURL": repo_url, "commitSHA": commit, "provider": provider_for(repo_url)}
    if repo.get("branch"):
        source["branch"] = repo["branch"]
    if linked:
        source["linkedServices"] = linked
    if pr_number:
        if not base_sha:
            raise SystemExit("error: baseSHA is required for a pull request scan")
        if not target_branch or target_branch.lower() == "null":
            raise SystemExit("error: target branch is required for a pull request scan")
        name = "CI scan {} PR {}@{}".format(repo_name, pr_number, short)
        tags = ["ci-scan"]
        description = "Pull request {}.".format(pr_number)
        scan_type = "CIRiskScan"
        source["scope"] = "pullRequest"
        source["pullRequestNumber"] = pr_number
        source["targetBranch"] = target_branch
        source["baseSHA"] = base_sha
    else:
        name = "Code scan {}@{}".format(repo_name, short)
        tags = ["code-scan"]
        description = ""
        scan_type = "CodeRepository"
    if existing_identity:
        return {"status": "ANALYSING", "source": {"codeRepository": source}}
    body = {
        "identity": "ci-scan-{}-pr-{}-{}".format(slug(repo_name)[:24], pr_number, time.strftime("%Y%m%d%H%M"))
        if pr_number else "code-scan-{}-{}-{}".format(slug(repo_name)[:30], short, time.strftime("%Y%m%d%H%M")),
        "name": name,
        "tags": tags,
        "scanType": scan_type,
        "detectionMethod": "External",
        "source": {"codeRepository": source},
    }
    if description:
        body["description"] = description
    return body


def commit_of(validated, context: Optional[dict], explicit: str) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    if isinstance(validated, dict) and validated.get("commitSHA"):
        return str(validated["commitSHA"]).strip()
    if context and context.get("commitSHA"):
        return str(context["commitSHA"]).strip()
    raise SystemExit("error: commitSHA is required")


def build_findings(validated, commit: str, ci: bool) -> dict:
    if not commit:
        raise SystemExit("error: commitSHA is required")
    findings = []
    for finding in unwrap_list(validated, "valid", "findings"):
        out = {key: finding[key] for key in FINDING_FIELDS if finding.get(key) not in (None, "", [])}
        out["codeLocations"] = [
            {"file": loc["file"], "startLine": loc["startLine"], "endLine": loc["endLine"], "snippet": loc["snippet"]}
            for loc in finding["codeLocations"]
        ]
        if ci:
            out["tags"] = [CI_FINDING_TAG]
        findings.append(out)
    if len(findings) > MAX_FINDINGS:
        raise SystemExit("error: {} findings; at most {} per scan. Re-run validate_evidence.py with a lower "
                         "--max-per-module.".format(len(findings), MAX_FINDINGS))
    return {"findings": findings, "commitSHA": commit}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    scan = sub.add_parser("scan")
    scan.add_argument("--inventory", required=True)
    scan.add_argument("--context", default="", help="preflight.json. Supplies the scan type, base SHA, and scan identity.")
    scan.add_argument("--link", action="append", default=[], help="MODULE=CHAOS_SERVICE_IDENTITY (repeatable)")
    scan.add_argument("--pr", default="", help="Pull request number. Used when --context is omitted.")
    scan.add_argument("--target-branch", default="", help="Pull request target branch. Used when --context is omitted.")
    scan.add_argument("--base-sha", default="", help="Merge-base of the target branch and HEAD. Required for a pull request.")
    scan.add_argument("--out", default="-")
    findings = sub.add_parser("findings")
    findings.add_argument("--findings", required=True, help="validate_evidence.py output")
    findings.add_argument("--context", default="", help="preflight.json. A CIRiskScan adds ciRange:pullRequest.")
    findings.add_argument("--pr", default="", help="Pull request number. Used when --context is omitted.")
    findings.add_argument("--commit", default="", help="HEAD SHA. Defaults to commitSHA on the findings file or context.")
    findings.add_argument("--out", default="-")
    args = parser.parse_args(argv)

    context = load_json(args.context) if args.context else None
    if args.cmd == "scan":
        number, target, base, existing = scan_request(context, args.pr, args.target_branch, args.base_sha)
        body = build_scan(load_json(args.inventory), args.link, number, target, base, existing)
        write_json(args.out, body)
        print("identity={}".format(existing or body.get("identity") or ""))
    else:
        validated = load_json(args.findings)
        body = build_findings(
            validated, commit_of(validated, context, args.commit), is_pull_request(context, args.pr))
        write_json(args.out, body)
        print("findings={}".format(len(body["findings"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
