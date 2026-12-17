#!/usr/bin/env python3
"""Post or update the CI scan summary as one GitHub pull request comment.

The agent image replaces GITHUB_TOKEN with an hbroker- placeholder. This
script sends that placeholder to the in-container broker, which puts the
real token on the request to api.github.com. A rejected request is printed
and exits 0. The scan is already stored.

Usage:
  pr_comment.py --repo REPO --pr N --scan scan.json --findings findings.json --rules rules.json --coverage coverage.json --score 42
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from _common import normalize_repo_url, unwrap_list

_SEVERITY_ORDER = ("Critical", "High", "Medium", "Low")
_TOP_SEVERITIES = ("Critical", "High")
_RISK_LIMIT = 5
_PROXY_ORIGIN = re.compile(r"https?://[^/]+/proxy/([^/]+)")
_BROKER_TOKEN_PREFIX = "hbroker-"
_DEFAULT_BROKER = "http://127.0.0.1:8443"
_COMMENT_MARKER = "<!-- harness-ci-risk-scan -->"
_LEGACY_HEADING = "# Harness CI Risk Scan"
_MAX_COMMENT_PAGES = 20


def _rule_severity(rules: dict) -> dict:
    found = {}
    rows = unwrap_list(rules, "items", "data", "rules", "content")
    for rule in rows:
        if not isinstance(rule, dict):
            continue
        identity = rule.get("identity") or rule.get("riskRuleId") or ""
        severity = rule.get("severity") or (rule.get("spec") or {}).get("severity") or ""
        if identity and severity:
            found[identity] = str(severity)
    return found


def _severity(finding: dict, by_rule: dict) -> str:
    raw = finding.get("severity") or by_rule.get(finding.get("riskRuleId") or "") or ""
    titled = raw.strip().title()
    if titled in _SEVERITY_ORDER:
        return titled
    return ""


def _first_sentence(text: str) -> str:
    text = " ".join((text or "").split())
    if not text:
        return ""
    end = text.find(". ")
    if end == -1:
        return text if text.endswith(".") else text + "."
    return text[: end + 1]


def _lines(finding: dict) -> str:
    seen = []
    for loc in finding.get("codeLocations") or []:
        start = loc.get("startLine")
        if start and start not in seen:
            seen.append(start)
    if not seen:
        return ""
    return " (lines {})".format(", ".join(str(line) for line in seen))


def _md_code(value: str) -> str:
    return "`{}`".format(value.replace("`", "'"))


def _file_paths(rows: list) -> list:
    seen = []
    for finding in rows:
        for loc in finding.get("codeLocations") or []:
            path = loc.get("file") or ""
            if path and path not in seen:
                seen.append(path)
    return seen


def _files(rows: list) -> str:
    seen = [_md_code(path) for path in _file_paths(rows)]
    if not seen:
        return ""
    if len(seen) == 1:
        return seen[0]
    if len(seen) == 2:
        return "{} and {}".format(seen[0], seen[1])
    return "{}, and {}".format(", ".join(seen[:-1]), seen[-1])


def _risk_line(severity: str, finding: dict) -> str:
    name = (finding.get("riskName") or finding.get("riskRuleId") or "Risk").strip().rstrip(".")
    sentence = _first_sentence(finding.get("description") or "").rstrip(".")
    loc = _lines(finding)
    detail = sentence
    if loc and "(lines " not in detail:
        detail = "{}{}".format(detail, loc) if detail else loc.strip()
    head = "**{}** {}".format(severity, name) if severity else name
    if detail:
        return "{}: {}.".format(head, detail)
    return head + "."


def _ui_origin(url: str) -> str:
    """Public Harness host for a UI URL.

    A delegate rewrites the execution URL to http://127.0.0.1:<port>/proxy/<host>/...
    The comment link has to be the host after that prefix.
    """
    url = (url or "").strip()
    proxied = _PROXY_ORIGIN.match(url)
    if proxied:
        return "https://{}".format(proxied.group(1))
    matched = re.match(r"https?://[^/]+", url)
    return matched.group(0).rstrip("/") if matched else ""


def _scans_link() -> str:
    account = (os.environ.get("HARNESS_ACCOUNT_ID") or "").strip()
    org = (os.environ.get("HARNESS_ORG_ID") or os.environ.get("HARNESS_ORG") or "").strip()
    project = (os.environ.get("HARNESS_PROJECT_ID") or os.environ.get("HARNESS_PROJECT") or "").strip()
    execution = (os.environ.get("HARNESS_EXECUTION_URL") or "").strip()
    configured = (os.environ.get("HARNESS_BASE_URL") or os.environ.get("HARNESS_UI_URL") or "").strip()
    base = _ui_origin(configured) or _ui_origin(execution)
    matched = re.search(r"/ng/account/([^/]+)/", execution)
    if matched:
        account = account or matched.group(1)
    if not (account and org and project and base):
        return ""
    url = "{}/ng/account/{}/module/chaos/orgs/{}/projects/{}/scans/ci-risk".format(base, account, org, project)
    return "[All CI Risk Scans]({})".format(url)


def _commit_line(source: dict) -> str:
    full = (source.get("commitSHA") or "").strip()
    shown = full[:12]
    repo = github_repo(source.get("repoURL") or "")
    if repo and full:
        owner, name = repo
        url = "https://github.com/{}/{}/commit/{}".format(owner, name, full)
        return "**Commit:** [{}]({})".format(_md_code(shown), url)
    return "**Commit:** {}".format(_md_code(shown))


def comment_body(scan: dict, findings: dict, rules=None, coverage=None, score=None) -> str:
    source = (scan.get("source") or {}).get("codeRepository") or {}
    rows = findings.get("findings") or []
    by_rule = _rule_severity(rules or {})
    grouped = {level: [] for level in _SEVERITY_ORDER}
    for finding in rows:
        level = _severity(finding, by_rule)
        if level:
            grouped[level].append(finding)
    counts = {level: len(grouped[level]) for level in _SEVERITY_ORDER if grouped[level]}
    count_text = ", ".join("{} {}".format(counts[level], level.lower()) for level in _SEVERITY_ORDER if level in counts)
    noun = "resilience risk" if len(rows) == 1 else "resilience risks"
    summary = "Found **{}** {} in this pull request".format(len(rows), noun)
    if count_text:
        bold_counts = ", ".join(
            "**{}** {}".format(counts[level], level.lower()) for level in _SEVERITY_ORDER if level in counts
        )
        summary += " ({})".format(bold_counts)
    files = _files(rows)
    if files:
        summary += " in {}".format(files)
    actionable = None
    uncovered = None
    if isinstance(coverage, dict):
        cov = coverage.get("summary") or {}
        if isinstance(cov, dict):
            actionable = cov.get("actionable")
            uncovered = cov.get("uncovered")
    if actionable is not None and uncovered == 0:
        summary += ", covering all **{}** actionable facts".format(actionable)
    elif actionable is not None:
        summary += ", **{}** actionable facts reviewed".format(actionable)
    summary += "."
    if score in (None, ""):
        score_line = "**RR Score:** not available."
    else:
        score_line = "**RR Score:** {}.".format(score)
    lines = ["# Harness CI Risk Scan", "", "---", "", summary, "", score_line, ""]
    highlighted = []
    for level in _TOP_SEVERITIES:
        for finding in grouped[level]:
            if len(highlighted) == _RISK_LIMIT:
                break
            highlighted.append(_risk_line(level, finding))
        if len(highlighted) == _RISK_LIMIT:
            break
    if highlighted:
        lines.extend(["## Top risks", ""])
        lines.extend(["- {}".format(item) for item in highlighted])
        lines.append("")
    link = _scans_link()
    if link:
        lines.extend([link, ""])
    identity = scan.get("identity") or ""
    status = str(scan.get("status") or "").strip()
    if identity:
        scan_line = "**Scan:** {}".format(_md_code(identity))
        if status:
            scan_line += " ({})".format(status)
    else:
        scan_line = "**Scan:** not created."
    lines.extend([scan_line, "", _commit_line(source), "", _COMMENT_MARKER])
    return "\n".join(lines)


def github_token() -> str:
    for name in ("GITHUB_TOKEN", "GH_TOKEN", "DRONE_NETRC_PASSWORD"):
        value = (os.environ.get(name) or "").strip()
        if value and value.lower() != "null":
            return value
    return ""


def github_repo(repo_url: str):
    normalized = normalize_repo_url(repo_url) or ""
    host, _, path = normalized.partition("/")
    if host != "github.com" or "/" not in path:
        return None
    owner, _, name = path.partition("/")
    if not owner or not name:
        return None
    return owner, name


def broker_comment_url(path: str) -> str:
    """Local broker URL for a GitHub API path.

    GITHUB_API_URL is rewritten to http://127.0.0.1:8443/proxy/api.github.com
    when the agent step sets it. That also allowlists api.github.com.
    """
    configured = (os.environ.get("GITHUB_API_URL") or "").strip().rstrip("/")
    marker = "/proxy/api.github.com"
    if marker in configured and configured.startswith("http://"):
        base = configured.split(marker, 1)[0].rstrip("/")
        return base + marker + path
    broker = (os.environ.get("HARNESS_BROKER_URL") or _DEFAULT_BROKER).strip().rstrip("/")
    return broker + marker + path


def _comment_id(comment: dict) -> int:
    try:
        return int(comment.get("id"))
    except (TypeError, ValueError):
        return -1


def choose_comment(comments) -> str:
    """Return the id of the newest scan comment, or empty when there is none.

    A body that contains the hidden marker wins. Otherwise the newest comment
    that starts with the scan heading is updated, so a comment posted before
    the marker existed is not duplicated.
    """
    rows = [comment for comment in comments or [] if isinstance(comment, dict)]
    marked = [comment for comment in rows if _COMMENT_MARKER in (comment.get("body") or "")]
    pool = marked or [comment for comment in rows if (comment.get("body") or "").startswith(_LEGACY_HEADING)]
    chosen = max(pool, key=_comment_id, default=None)
    if chosen is None or _comment_id(chosen) < 0:
        return ""
    return str(_comment_id(chosen))


def update_url(list_url: str, comment_id: str) -> str:
    """Return the PATCH URL for an issue-comment list URL."""
    marker = "/issues/"
    head, sep, _tail = list_url.partition(marker)
    if not sep:
        raise ValueError("not an issue comments URL: {}".format(list_url))
    return head + "/issues/comments/" + comment_id


def _header(headers, name: str) -> str:
    if headers is None:
        return ""
    value = headers.get(name)
    if value:
        return value
    return headers.get(name.lower()) or ""


def next_page(current_url: str, link_header: str) -> str:
    """Return the next comments page, still on the broker when the list was."""
    nxt = ""
    for part in (link_header or "").split(","):
        bits = [bit.strip() for bit in part.split(";")]
        if not bits or not bits[0].startswith("<") or not bits[0].endswith(">"):
            continue
        if any(bit == 'rel="next"' for bit in bits[1:]):
            nxt = bits[0][1:-1]
            break
    if not nxt:
        return ""
    if current_url.startswith("http://127.0.0.1") or current_url.startswith("http://localhost"):
        parsed = urllib.parse.urlparse(nxt)
        path = parsed.path
        proxy = "/proxy/api.github.com"
        if proxy in path:
            path = path.split(proxy, 1)[1]
        query = ("?" + parsed.query) if parsed.query else ""
        return broker_comment_url(path) + query
    return nxt


def github_request(url: str, token: str, method: str, body: str = None):
    data = None
    headers = {
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "harness-ci-risk-scan",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = "Bearer {}".format(token)
    if body is not None:
        data = json.dumps({"body": body}).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    if url.startswith("http://127.0.0.1") or url.startswith("http://localhost"):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        response = opener.open(request, timeout=30)
    else:
        response = urllib.request.urlopen(request, timeout=30)
    with response:
        payload = response.read()
        response_headers = response.headers
    return payload, response_headers


def list_comments(list_url: str, token: str) -> list:
    page = list_url + "?per_page=100"
    found = []
    for _ in range(_MAX_COMMENT_PAGES):
        payload, headers = github_request(page, token, "GET")
        rows = json.loads(payload.decode("utf-8") or "[]")
        if not isinstance(rows, list):
            break
        found.extend(rows)
        page = next_page(list_url, _header(headers, "Link"))
        if not page:
            break
    return found


def publish(list_url: str, body: str, token: str) -> str:
    """Update the existing scan comment, or post one when this pull request has none."""
    comment_id = choose_comment(list_comments(list_url, token))
    if comment_id:
        github_request(update_url(list_url, comment_id), token, "PATCH", body)
        return "updated"
    github_request(list_url, token, "POST", body)
    return "posted"


def _load(path: str):
    """Read a JSON file. An empty path is an empty object."""
    if not path:
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", required=True)
    parser.add_argument("--scan", required=True)
    parser.add_argument("--findings", required=True)
    parser.add_argument("--rules", default="", help="Rule catalog JSON. Supplies severity for each riskRuleId.")
    parser.add_argument("--coverage", default="", help="coverage.py JSON. Supplies the actionable fact count.")
    parser.add_argument("--score", default="", help="riskSummary.score from the stored scan. Empty prints not available.")
    args = parser.parse_args(argv)

    pr = args.pr.strip()
    if not pr.isdigit() or int(pr) <= 0:
        print("comment skipped: not a pull request scan")
        return 0
    scan = _load(args.scan)
    findings = _load(args.findings)
    rules = _load(args.rules)
    coverage = _load(args.coverage)
    source = (scan.get("source") or {}).get("codeRepository") or {}
    repo = github_repo(source.get("repoURL") or "")
    if repo is None:
        print("comment skipped: repo URL is not github.com/org/repo ({})".format(source.get("repoURL")))
        return 0
    owner, name = repo
    path = "/repos/{}/{}/issues/{}/comments".format(owner, name, pr)
    body = comment_body(scan, findings, rules, coverage, args.score)
    token = github_token()
    if not token:
        print("comment not posted: no GitHub token")
        return 0
    if token.startswith(_BROKER_TOKEN_PREFIX):
        url = broker_comment_url(path)
    else:
        url = "https://api.github.com" + path
    try:
        action = publish(url, body, token)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print("comment not posted: {} ({})".format(url, exc))
        return 0
    print("comment {} on {}/{}#{}".format(action, owner, name, pr))
    return 0


if __name__ == "__main__":
    sys.exit(main())
