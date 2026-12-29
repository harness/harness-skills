"""Helpers shared by the chaos-code-risk-scan scripts. Standard library only."""

import json
import os
import re
import subprocess
import sys
from typing import Dict, Iterable, List, Optional

# Mirrors the server's chaos fault allowlist; the server rejects anything else.
KNOWN_CHAOS_FAULTS = [
    "pod-delete", "pod-cpu-hog", "pod-memory-hog",
    "pod-network-latency", "pod-network-loss", "pod-network-corruption", "pod-network-duplication",
    "pod-dns-error", "pod-dns-spoof",
    "pod-http-latency", "pod-http-status-code", "pod-http-modify-body", "pod-http-modify-header",
    "pod-http-reset-peer",
    "pod-io-stress", "pod-autoscaler",
    "node-drain", "node-cpu-hog", "node-memory-hog", "node-io-stress", "node-restart", "node-taint",
    "container-kill", "disk-fill",
    "jvm-cpu-hog", "jvm-memory-hog", "jvm-method-latency",
]
_FAULTS_BY_LENGTH = sorted(KNOWN_CHAOS_FAULTS, key=len, reverse=True)

# Server-side limits on submitted findings.
MAX_FINDINGS = 100
MAX_CODE_LOCATIONS = 5
MAX_SNIPPET = 2000
MAX_NAME = 200
MAX_TEXT = 2000
MAX_BULLETS = 10
MAX_BULLET = 1000
MAX_PATH = 512
SEVERITY_ORDER = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}

SUPPRESSION_RE = re.compile(r"harness-chaos-ignore:\s*([a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)\s+\S")

_EXCLUDED_DIR_PARTS = {
    "test", "tests", "__tests__", "testdata", "testing", "e2e", "it",
    "vendor", "node_modules", "third_party",
    "example", "examples", "sample", "samples", "demo", "docs",
    "mock", "mocks", "fixtures", "generated",
    "dist", "build", "target", ".git", ".venv", "venv", "site-packages",
    "scripts", "hack", "benchmark", "benchmarks",
}
_EXCLUDED_FILE_RE = re.compile(
    r"(_test\.go|\.pb\.go|_pb2(_grpc)?\.py|\.gen\.go|_generated\.\w+|"
    r"\.(test|spec)\.(js|jsx|ts|tsx|mjs|cjs)|Test\.java|Tests\.java|IT\.java|"
    r"^test_.*\.py|.*_test\.py|conftest\.py|\.min\.js|\.d\.ts)$"
)


def is_excluded(path: str) -> bool:
    """Test, example, vendor, generated, build and tooling code never yields findings."""
    parts = path.split("/")
    if any(p.lower() in _EXCLUDED_DIR_PARTS for p in parts[:-1]):
        return True
    return bool(_EXCLUDED_FILE_RE.search(parts[-1]))


def is_safe_relative_path(p: str) -> bool:
    if not p or len(p) > MAX_PATH:
        return False
    if p.startswith("/") or "\\" in p or ":" in p:
        return False
    return all(seg not in ("", "..") for seg in p.split("/"))


def pull_request_number(pr: Optional[str]) -> str:
    """Return the pull request number, or empty when this is a code scan."""
    text = (pr or "").strip()
    if text.lower() == "null":
        return ""
    if text.isdigit() and int(text) > 0:
        return text
    return ""


def scan_identity(value: Optional[str]) -> str:
    """Return a pre-created scan identity, or empty when the text is unset."""
    text = (value or "").strip()
    if not text or text.lower() == "null":
        return ""
    return text


def existing_scan_identity(is_ci_scan: bool, value: Optional[str]) -> str:
    """Return no identity for a CI scan. A code scan keeps a UI identity."""
    if is_ci_scan:
        return ""
    return scan_identity(value)


def normalize_module(module: Optional[str]) -> str:
    module = (module or "").strip()
    if module.startswith("./"):
        module = module[2:]
    module = module.rstrip("/")
    return module or "."


def parse_fault_names(sentences: Iterable[str]) -> List[str]:
    """Same matching as the server: whole tokens, longest fault name first."""
    seen = set()
    out = []
    for sentence in sentences:
        for fault in _faults_in_sentence(sentence.lower()):
            if fault not in seen:
                seen.add(fault)
                out.append(fault)
    return out


def _is_boundary(s: str, i: int) -> bool:
    if i < 0 or i >= len(s):
        return True
    c = s[i]
    return not (c.isascii() and (c.isalnum() or c in "-_"))


def _faults_in_sentence(sentence: str) -> List[str]:
    claimed = [False] * len(sentence)
    matches = []
    for fault in _FAULTS_BY_LENGTH:
        offset = 0
        while True:
            idx = sentence.find(fault, offset)
            if idx < 0:
                break
            end = idx + len(fault)
            offset = idx + 1
            if not _is_boundary(sentence, idx - 1) or not _is_boundary(sentence, end):
                continue
            if any(claimed[idx:end]):
                continue
            for i in range(idx, end):
                claimed[i] = True
            matches.append((idx, fault))
    return [f for _, f in sorted(matches)]


def git(repo: str, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", repo] + list(args),
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
    )
    return result.stdout


def git_or_none(repo: str, *args: str) -> Optional[str]:
    try:
        return git(repo, *args).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def show_spec(repo: str, commit: str, path: str) -> str:
    """Return the git show object for path at commit.

    git ls-files inside a subdirectory omits the prefix that git show requires.
    """
    prefix = git_or_none(repo, "rev-parse", "--show-prefix") or ""
    if prefix and path and not path.startswith(prefix):
        path = prefix + path
    return "{}:{}".format(commit, path)


_PROXY_PREFIX = re.compile(
    r"^(?:[a-z][a-z0-9+.-]*://)?(?:127\.0\.0\.1|localhost)(?::\d+)?/proxy/(.+)$",
    re.IGNORECASE,
)


def unwrap_git_proxy(url: str) -> str:
    """Drop a local git-broker prefix so the real host/org/repo remains.

    The agent rewrites origin to http://127.0.0.1:<port>/proxy/github.com/org/repo.git.
    That prefix is not part of the repository.
    """
    match = _PROXY_PREFIX.match(url.strip())
    if not match:
        return url
    return match.group(1)


def slug(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]", "-", value.lower())).strip("-")


def service_label(repo_url: str, module: str, monorepo: bool):
    """Return (identity, name) for a code-repository service.

    A repository with a single module keeps the repository name. A root suffix
    is only added when the repository has more than one module.
    """
    repo = (repo_url or "").rsplit("/", 1)[-1]
    repo_slug = slug(repo)
    mod = normalize_module(module)
    if not monorepo:
        return repo_slug, repo
    if mod in ("", "."):
        return repo_slug + "-root", repo + " root"
    mod_slug = slug(mod.replace("/", "-"))
    return "{}-{}".format(repo_slug, mod_slug), "{} {}".format(repo, mod)


def normalize_repo_url(url: Optional[str]) -> Optional[str]:
    """Return host/org/repo with no scheme, credentials, proxy prefix or .git suffix."""
    if not url:
        return None
    url = unwrap_git_proxy(url.strip())
    m = re.match(r"^[\w.-]+@([^:]+):(.+)$", url)
    if m:
        host, path = m.group(1), m.group(2)
    else:
        url = re.sub(r"^[a-z][a-z0-9+.-]*://", "", url)
        url = url.split("@", 1)[-1]
        host, _, path = url.partition("/")
        host = host.split(":", 1)[0]
    path = path.strip("/")
    if path.endswith(".git"):
        path = path[:-4]
    return "{}/{}".format(host.lower(), path) if path else host.lower()


def load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str, data) -> None:
    if path == "-":
        json.dump(data, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def unwrap_list(data, *keys: str) -> list:
    """Accept a bare list or an object wrapping it under one of keys."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                nested = unwrap_list(value, *keys)
                if nested:
                    return nested
    return []


def rules_by_identity(raw) -> Dict[str, dict]:
    rules = {}
    for rule in unwrap_list(raw, "data", "items", "riskRules", "rules", "content"):
        if isinstance(rule, dict) and rule.get("identity"):
            rules[rule["identity"]] = rule
    return rules


def rule_data_sources(rule: dict) -> List[str]:
    """Return spec.dataSource. A trimmed rules file omits it and is still SourceCode."""
    ds = (rule.get("spec") or {}).get("dataSource")
    if not ds:
        return ["SourceCode"]
    return [ds] if isinstance(ds, str) else list(ds)


def rule_faults(rule: dict) -> List[str]:
    return list((rule.get("spec") or {}).get("faults") or [])


def rule_in_passive_scan(rule: dict) -> bool:
    """System rules are always eligible, independent of includeInPassiveScan.

    List and get put both fields inside spec. Read spec.isSystem and
    spec.includeInPassiveScan only. A top-level isSystem is not this API
    body and does not count. The flag applies only when spec.isSystem is
    not true: a custom rule is in the scan only when it is true.
    """
    spec = rule.get("spec") or {}
    if spec.get("isSystem") is True:
        return True
    return spec.get("includeInPassiveScan") is True
