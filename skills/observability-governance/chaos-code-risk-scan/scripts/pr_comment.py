#!/usr/bin/env python3
"""Post or update the CI scan summary as one pull request comment.

GitHub, GitLab, Bitbucket Cloud, and Harness Code use the same comment body
and marker. The agent image replaces Git tokens with an hbroker- placeholder.
GitHub and GitLab send that placeholder to the in-container broker. Bitbucket
sends it for BITBUCKET_TOKEN, and Harness Code sends it for HARNESS_CODE_TOKEN.
A rejected request is printed and exits 0. The scan is already stored.

Usage:
  pr_comment.py --repo REPO --pr N --scan scan.json --findings findings.json --rules rules.json --coverage coverage.json --score 42
"""

import argparse
import base64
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
    repo_url = source.get("repoURL") or ""
    normalized = normalize_repo_url(repo_url) or ""
    host, _, path = normalized.partition("/")
    hint = re.sub(r"[^a-z]", "", (os.environ.get("DRONE_REPO_SCM") or "").lower())
    url = ""
    if host == "github.com" and path:
        url = "https://github.com/{}/commit/{}".format(path, full)
    elif (host == "gitlab.com" or hint == "gitlab") and host and path:
        url = "https://{}/{}/-/commit/{}".format(host, path, full)
    elif host == "bitbucket.org" and path:
        url = "https://bitbucket.org/{}/commits/{}".format(path, full)
    if url and full:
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


class CommentSkip(Exception):
    """A non-fatal reason not to publish a comment."""


def _env(*names) -> str:
    for name in names:
        value = (os.environ.get(name) or "").strip()
        if value and value.lower() != "null":
            return value
    return ""


def github_token() -> str:
    return _env("GITHUB_TOKEN", "GH_TOKEN", "DRONE_NETRC_PASSWORD")


def _with_query(url: str, **updates) -> str:
    parsed = urllib.parse.urlparse(url)
    query = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
    query.update({key: str(value) for key, value in updates.items()})
    return urllib.parse.urlunparse(parsed._replace(query=urllib.parse.urlencode(query)))


def _append_path(url: str, value: str) -> str:
    head, query = url.split("?", 1) if "?" in url else (url, "")
    result = head.rstrip("/") + "/" + urllib.parse.quote(str(value), safe="")
    return result + ("?" + query if query else "")


class Provider:
    name = ""
    update_method = ""
    token_names = ()

    def __init__(self, repo_url: str, pr: str):
        normalized = normalize_repo_url(repo_url) or ""
        self.host, _, self.path = normalized.partition("/")
        self.pr = pr
        self.label = self.path
        self.list_url = ""
        self.create_url = ""

    def token(self) -> str:
        return _env(*self.token_names)

    def token_env(self) -> str:
        for name in self.token_names:
            if _env(name):
                return name
        return ""

    def uses_broker(self, *envs) -> bool:
        """True when the selected token is a placeholder the broker swaps for this provider."""
        token = self.token()
        return bool(token.startswith(_BROKER_TOKEN_PREFIX) and self.token_env() in envs)

    def required_token(self, allow_broker=False) -> str:
        token = self.token()
        if not token:
            raise CommentSkip("comment not posted: no {} token".format(self.name))
        if token.startswith(_BROKER_TOKEN_PREFIX) and not allow_broker:
            raise CommentSkip(
                "comment not posted: {} requires an API token; only GitHub and GitLab support the git broker placeholder".format(
                    self.name
                )
            )
        return token

    def headers(self) -> dict:
        raise NotImplementedError

    def payload(self, body: str) -> dict:
        return {"body": body}

    def update_url(self, comment_id: str) -> str:
        return _append_path(self.create_url, comment_id)

    def parse_page(self, data, headers: dict, current_url: str):
        raise NotImplementedError


class GitHubProvider(Provider):
    name = "GitHub"
    update_method = "PATCH"
    token_names = ("GITHUB_TOKEN", "GH_TOKEN", "DRONE_NETRC_PASSWORD")

    def __init__(self, repo_url: str, pr: str):
        super().__init__(repo_url, pr)
        path = "/repos/{}/issues/{}/comments".format(urllib.parse.quote(self.path, safe="/"), pr)
        token = self.token()
        self.create_url = broker_comment_url(path) if token.startswith(_BROKER_TOKEN_PREFIX) else "https://api.github.com" + path
        self.list_url = self.create_url + "?per_page=100"

    def headers(self) -> dict:
        return {
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer {}".format(self.required_token(allow_broker=True)),
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def update_url(self, comment_id: str) -> str:
        marker = "/issues/"
        head, sep, _tail = self.create_url.partition(marker)
        if not sep:
            raise ValueError("not an issue comments URL: {}".format(self.create_url))
        return head + "/issues/comments/" + comment_id

    def parse_page(self, data, headers: dict, current_url: str):
        if not isinstance(data, list):
            raise ValueError("GitHub comments response is not a list")
        return data, next_page(current_url, _header(headers, "Link"))


class GitLabProvider(Provider):
    name = "GitLab"
    update_method = "PUT"
    token_names = ("GITLAB_TOKEN", "GL_TOKEN", "DRONE_NETRC_PASSWORD")

    def __init__(self, repo_url: str, pr: str):
        super().__init__(repo_url, pr)
        project = urllib.parse.quote(self.path, safe="")
        path = "/api/v4/projects/{}/merge_requests/{}/notes".format(project, pr)
        token = self.token()
        base = broker_api_url(self.host, path) if token.startswith(_BROKER_TOKEN_PREFIX) else "https://" + self.host + path
        self.list_url = base + "?" + urllib.parse.urlencode({"activity_filter": "only_comments", "per_page": 100})
        self.create_url = base

    def headers(self) -> dict:
        token = self.required_token(allow_broker=True)
        if token.startswith(_BROKER_TOKEN_PREFIX):
            return {"Authorization": "Bearer {}".format(token)}
        return {"PRIVATE-TOKEN": token}

    def parse_page(self, data, headers: dict, current_url: str):
        if not isinstance(data, list):
            raise ValueError("GitLab notes response is not a list")
        following = next_page(current_url, _header(headers, "Link"))
        if not following and _header(headers, "X-Next-Page"):
            following = _with_query(current_url, page=_header(headers, "X-Next-Page"))
        return data, following


class BitbucketProvider(Provider):
    name = "Bitbucket"
    update_method = "PUT"
    token_names = ("BITBUCKET_TOKEN", "DRONE_NETRC_PASSWORD")

    def __init__(self, repo_url: str, pr: str):
        super().__init__(repo_url, pr)
        workspace, separator, repository = self.path.partition("/")
        if not workspace or not separator or not repository or "/" in repository:
            raise ValueError("Bitbucket repo URL must be bitbucket.org/workspace/repo")
        path = "/2.0/repositories/{}/{}/pullrequests/{}/comments".format(
            urllib.parse.quote(workspace, safe=""), urllib.parse.quote(repository, safe=""), pr
        )
        if self.uses_broker("BITBUCKET_TOKEN"):
            base = broker_api_url("api.bitbucket.org", path)
        else:
            base = "https://api.bitbucket.org" + path
        self.create_url = base
        self.list_url = base + "?pagelen=100"

    def headers(self) -> dict:
        token = self.required_token(allow_broker=self.uses_broker("BITBUCKET_TOKEN"))
        username = _env("BITBUCKET_USERNAME", "DRONE_NETRC_USERNAME")
        if username:
            raw = "{}:{}".format(username, token).encode("utf-8")
            authorization = "Basic {}".format(base64.b64encode(raw).decode("ascii"))
        else:
            authorization = "Bearer {}".format(token)
        return {"Authorization": authorization}

    def payload(self, body: str) -> dict:
        return {"content": {"raw": body}}

    def parse_page(self, data, headers: dict, current_url: str):
        if not isinstance(data, dict) or not isinstance(data.get("values"), list):
            raise ValueError("Bitbucket comments response has no values list")
        rows = [
            {"id": row.get("id"), "body": (row.get("content") or {}).get("raw") or ""}
            for row in data["values"] if isinstance(row, dict)
        ]
        following = data.get("next") or ""
        if following and _PROXY_ORIGIN.match(current_url):
            following = next_page(current_url, "<{}>; rel=\"next\"".format(following))
        return rows, following


class HarnessProvider(Provider):
    name = "Harness Code"
    update_method = "PATCH"
    token_names = ("HARNESS_CODE_TOKEN", "HARNESS_API_KEY", "DRONE_NETRC_PASSWORD")

    def __init__(self, repo_url: str, pr: str):
        super().__init__(repo_url, pr)
        execution = _env("HARNESS_EXECUTION_URL")
        account = _env("HARNESS_ACCOUNT_ID")
        matched = re.search(r"/ng/account/([^/]+)/", execution)
        if matched:
            account = account or matched.group(1)
        org = _env("HARNESS_ORG_ID", "HARNESS_ORG")
        project = _env("HARNESS_PROJECT_ID", "HARNESS_PROJECT")
        configured = _env("HARNESS_API_URL", "HARNESS_BASE_URL", "HARNESS_UI_URL", "HARNESS_EXECUTION_URL")
        api_origin = _ui_origin(configured)
        repository = self.path.rsplit("/", 1)[-1]
        missing = []
        if not repository:
            missing.append("repository identifier")
        if not account:
            missing.append("account identifier")
        if not api_origin:
            missing.append("API URL")
        if missing:
            raise CommentSkip("comment skipped: Harness Code is missing {}".format(", ".join(missing)))
        scope = {"accountIdentifier": account}
        if org:
            scope["orgIdentifier"] = org
        if project:
            scope["projectIdentifier"] = project
        self.scope_query = urllib.parse.urlencode(scope)
        suffix = "/gateway/code/api/v1/repos/{}/pullreq/{}".format(urllib.parse.quote(repository, safe=""), pr)
        if self.uses_broker("HARNESS_CODE_TOKEN"):
            parsed = urllib.parse.urlparse(api_origin)
            host = parsed.hostname or ""
            if parsed.port:
                host = "{}:{}".format(parsed.hostname, parsed.port)
            base = broker_api_url(host, suffix)
        else:
            base = api_origin.rstrip("/") + suffix
        self.create_url = base + "/comments?" + self.scope_query
        self.list_url = base + "/activities?" + self.scope_query + "&kind=comment&limit=100"
        self.label = repository

    def headers(self) -> dict:
        token = self.required_token(allow_broker=self.uses_broker("HARNESS_CODE_TOKEN"))
        return {"Authorization": "Bearer {}".format(token), "x-api-key": token}

    def payload(self, body: str) -> dict:
        return {"text": body}

    def parse_page(self, data, headers: dict, current_url: str):
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            rows = unwrap_list(data, "items", "data", "activities", "content")
        else:
            raise ValueError("Harness Code activities response is not a list")
        comments = [
            {"id": row.get("id"), "body": row.get("text") or ""}
            for row in rows if isinstance(row, dict)
        ]
        following = ""
        if len(rows) >= 100:
            created = []
            for row in rows:
                try:
                    created.append(int(row.get("created")))
                except (TypeError, ValueError):
                    continue
            if created:
                following = _with_query(current_url, after=max(created))
        return comments, following


def detect_provider(repo_url: str, pr: str):
    normalized = normalize_repo_url(repo_url) or ""
    host, _, path = normalized.partition("/")
    if not host or not path:
        return None
    hint = re.sub(r"[^a-z]", "", (os.environ.get("DRONE_REPO_SCM") or "").lower())
    if host == "github.com":
        return GitHubProvider(repo_url, pr)
    if host == "bitbucket.org":
        return BitbucketProvider(repo_url, pr)
    if host == "gitlab.com" or hint == "gitlab":
        return GitLabProvider(repo_url, pr)
    if re.match(r"^git\d*\.harness\.io$", host) or hint in ("harness", "harnesscode", "code"):
        return HarnessProvider(repo_url, pr)
    return None


def broker_api_url(host: str, path: str) -> str:
    """Local broker URL for a provider API host and path."""
    marker = "/proxy/" + host
    if host == "api.github.com":
        configured = (os.environ.get("GITHUB_API_URL") or "").strip().rstrip("/")
        if marker in configured and configured.startswith("http://"):
            base = configured.split(marker, 1)[0].rstrip("/")
            return base + marker + path
    broker = (os.environ.get("HARNESS_BROKER_URL") or _DEFAULT_BROKER).strip().rstrip("/")
    return broker + marker + path


def broker_comment_url(path: str) -> str:
    """Local broker URL for a GitHub API path."""
    return broker_api_url("api.github.com", path)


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
    proxied = _PROXY_ORIGIN.match(current_url)
    if proxied:
        host = proxied.group(1)
        parsed = urllib.parse.urlparse(nxt)
        path = parsed.path
        proxy = "/proxy/" + host
        if proxy in path:
            path = path.split(proxy, 1)[1]
        query = ("?" + parsed.query) if parsed.query else ""
        return broker_api_url(host, path) + query
    return nxt


def provider_request(provider: Provider, url: str, method: str, body: str = None):
    data = None
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "harness-ci-risk-scan",
    }
    headers.update(provider.headers())
    if body is not None:
        data = json.dumps(provider.payload(body)).encode("utf-8")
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


def list_comments(provider: Provider) -> list:
    page = provider.list_url
    found = []
    seen_pages = set()
    seen_ids = set()
    for _ in range(_MAX_COMMENT_PAGES):
        if not page or page in seen_pages:
            break
        seen_pages.add(page)
        payload, headers = provider_request(provider, page, "GET")
        data = json.loads(payload.decode("utf-8") or "[]")
        rows, page = provider.parse_page(data, headers, page)
        for row in rows:
            if not isinstance(row, dict):
                continue
            comment_id = _comment_id(row)
            if comment_id >= 0:
                if comment_id in seen_ids:
                    continue
                seen_ids.add(comment_id)
            found.append(row)
    return found


def publish(provider: Provider, body: str) -> str:
    """Update the existing scan comment, or post one when this pull request has none."""
    comment_id = choose_comment(list_comments(provider))
    if comment_id:
        provider_request(provider, provider.update_url(comment_id), provider.update_method, body)
        return "updated"
    provider_request(provider, provider.create_url, "POST", body)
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
    repo_url = source.get("repoURL") or ""
    body = comment_body(scan, findings, rules, coverage, args.score)
    try:
        provider = detect_provider(repo_url, pr)
        if provider is None:
            print("comment skipped: unsupported repository provider ({})".format(repo_url))
            return 0
        action = publish(provider, body)
    except CommentSkip as exc:
        print(str(exc))
        return 0
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print("comment not posted: {} ({})".format(repo_url, exc))
        return 0
    print("comment {} on {}:{}#{}".format(action, provider.name, provider.label, pr))
    return 0


if __name__ == "__main__":
    sys.exit(main())
