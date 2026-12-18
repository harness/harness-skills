#!/usr/bin/env python3
"""Tests for the chaos code risk scan scripts.

Usage: python3 -m unittest tests/test_chaos_code_risk_scan.py [-v]
Run from the repo root.
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "skills/observability-governance/chaos-code-risk-scan/scripts"))

import build_payload  # noqa: E402
import pr_comment  # noqa: E402
import preflight  # noqa: E402

INVENTORY = {
    "repo": {
        "repoURL": "github.com/acme/payments",
        "commitSHA": "abcdef1234567890",
        "branch": "feature",
    },
    "modules": [{"path": "api"}],
}


class FakeResponse:
    def __init__(self, payload, headers=None):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def scan_body(repo_url):
    return {"identity": "scan-ci", "status": "COMPLETED", "source": {"codeRepository": {
        "commitSHA": "abcdef1234567890", "repoURL": repo_url,
    }}}


class ClassifyTest(unittest.TestCase):
    def test_cursor_code_scan_has_no_identity(self):
        chosen = preflight.classify("", "", "")
        self.assertEqual(chosen["scanType"], "CodeRepository")
        self.assertEqual(chosen["scanIdentity"], "")
        self.assertEqual(chosen["pullRequestNumber"], "")
        self.assertEqual(chosen["baseSHA"], "")

    def test_ui_code_scan_keeps_the_precreated_scan(self):
        chosen = preflight.classify("null", "", "scan-code")
        self.assertEqual(chosen["scanType"], "CodeRepository")
        self.assertEqual(chosen["scanIdentity"], "scan-code")
        self.assertEqual(chosen["pullRequestNumber"], "")

    def test_ci_scan_has_no_precreated_scan(self):
        chosen = preflight.classify("41", "main", "scan-ci")
        self.assertEqual(chosen, {
            "scanType": "CIRiskScan",
            "pullRequestNumber": "41",
            "targetBranch": "main",
            "baseSHA": "",
            "scanIdentity": "",
        })

    def test_missing_target_is_still_a_ci_scan(self):
        chosen = preflight.classify("41", "null", "scan-ci")
        self.assertEqual(chosen["scanType"], "CIRiskScan")
        self.assertEqual(chosen["targetBranch"], "")
        self.assertEqual(chosen["scanIdentity"], "")


class FetchTargetTest(unittest.TestCase):
    def test_existing_target_ref_does_not_fetch_again(self):
        with mock.patch.object(preflight, "git_or_none", return_value="abc123") as ref, \
                mock.patch.object(preflight, "git") as git_call:
            preflight.fetch_target("/repo", "main")
        ref.assert_called_once_with("/repo", "rev-parse", "--verify", "refs/remotes/origin/main")
        git_call.assert_not_called()

    def test_missing_target_ref_is_fetched(self):
        with mock.patch.object(preflight, "git_or_none", return_value=None), \
                mock.patch.object(preflight, "git") as git_call:
            preflight.fetch_target("/repo", "main")
        git_call.assert_called_once_with("/repo", "fetch", "--depth=1", "origin", "main")


class BuildScanTest(unittest.TestCase):
    def test_cursor_code_scan_creates_a_repository_scan(self):
        body = build_payload.build_scan(INVENTORY, [], "", "", "")
        self.assertEqual(body["scanType"], "CodeRepository")
        self.assertTrue(body["identity"].startswith("code-scan-"))
        source = body["source"]["codeRepository"]
        self.assertEqual(source["repoURL"], "github.com/acme/payments")
        self.assertNotIn("pullRequestNumber", source)
        self.assertNotIn("description", body)

    def test_ui_code_scan_updates_the_existing_scan(self):
        body = build_payload.build_scan(INVENTORY, [], "", "", "", "scan-code")
        self.assertEqual(set(body), {"status", "source"})
        self.assertEqual(body["status"], "ANALYSING")
        source = body["source"]["codeRepository"]
        self.assertEqual(source["repoURL"], "github.com/acme/payments")
        self.assertNotIn("pullRequestNumber", source)

    def test_ci_scan_requires_base_sha(self):
        with self.assertRaises(SystemExit) as caught:
            build_payload.build_scan(INVENTORY, [], "41", "main", "")
        self.assertIn("baseSHA", str(caught.exception.code))

    def test_ci_scan_creates_even_when_an_identity_is_passed(self):
        body = build_payload.build_scan(INVENTORY, ["api=payments-api"], "41", "main", "abc123", "scan-ci")
        self.assertEqual(body["scanType"], "CIRiskScan")
        self.assertTrue(body["identity"].startswith("ci-scan-"))
        self.assertNotIn("status", body)
        source = body["source"]["codeRepository"]
        self.assertEqual(source["pullRequestNumber"], "41")
        self.assertEqual(source["targetBranch"], "main")
        self.assertEqual(source["baseSHA"], "abc123")
        self.assertEqual(source["scope"], "pullRequest")
        self.assertEqual(source["linkedServices"], [{"module": "api", "chaosServiceIdentity": "payments-api"}])

    def test_context_alone_chooses_code_or_ci(self):
        number, target, base, identity = build_payload.scan_request({
            "scanType": "CodeRepository",
            "scanIdentity": "scan-code",
            "pullRequestNumber": "41",
        })
        self.assertEqual((number, target, base, identity), ("", "", "", "scan-code"))
        self.assertFalse(build_payload.is_pull_request({"scanType": "CodeRepository"}))
        number, target, base, identity = build_payload.scan_request({
            "scanType": "CIRiskScan",
            "scanIdentity": "scan-ci",
            "pullRequestNumber": "41",
            "targetBranch": "main",
            "baseSHA": "abc123",
        })
        self.assertEqual((number, target, base, identity), ("41", "main", "abc123", ""))
        self.assertTrue(build_payload.is_pull_request({"scanType": "CIRiskScan"}))

    def test_context_without_a_scan_type_is_rejected(self):
        with self.assertRaises(SystemExit) as caught:
            build_payload.scan_request({})
        self.assertIn("--context", str(caught.exception.code))

    def test_new_ci_scan_is_a_create_body(self):
        body = build_payload.build_scan(INVENTORY, [], "41", "main", "abc123")
        self.assertEqual(body["scanType"], "CIRiskScan")
        self.assertTrue(body["identity"].startswith("ci-scan-"))
        self.assertEqual(body["source"]["codeRepository"]["baseSHA"], "abc123")


class CommentBodyTest(unittest.TestCase):
    def body(self, coverage, repo_url="github.com/acme/payments"):
        scan = scan_body(repo_url)
        findings = {"findings": [{
            "riskName": "Timeout",
            "description": "No timeout on clientTimeout.",
            "severity": "High",
            "codeLocations": [{"file": "api/client.go", "startLine": 10}],
        }]}
        return pr_comment.comment_body(scan, findings, coverage=coverage)

    def test_full_coverage_claims_all_facts_and_carries_the_marker(self):
        text = self.body({"summary": {"actionable": 4, "uncovered": 0}})
        self.assertIn("covering all **4** actionable facts", text)
        self.assertIn("No timeout on clientTimeout", text)
        self.assertNotIn("`clientTimeout`", text)
        self.assertIn(pr_comment._COMMENT_MARKER, text)
        self.assertIn("`api/client.go`", text)

    def test_partial_coverage_does_not_claim_every_fact(self):
        text = self.body({"summary": {"actionable": 4, "uncovered": 2}})
        self.assertIn("**4** actionable facts reviewed", text)
        self.assertNotIn("covering all", text)

    def test_missing_uncovered_count_does_not_claim_every_fact(self):
        text = self.body({"summary": {"actionable": 4}})
        self.assertIn("**4** actionable facts reviewed", text)
        self.assertNotIn("covering all", text)

    def test_provider_commit_links_keep_the_same_comment_structure(self):
        github = self.body({}, "github.com/acme/payments")
        gitlab = self.body({}, "gitlab.com/acme/backend/payments")
        bitbucket = self.body({}, "bitbucket.org/acme/payments")
        harness = self.body({}, "git.harness.io/account/org/project/payments")
        self.assertIn("https://github.com/acme/payments/commit/abcdef1234567890", github)
        self.assertIn("https://gitlab.com/acme/backend/payments/-/commit/abcdef1234567890", gitlab)
        self.assertIn("https://bitbucket.org/acme/payments/commits/abcdef1234567890", bitbucket)
        self.assertIn("**Commit:** `abcdef123456`\n", harness)
        for text in (github, gitlab, bitbucket, harness):
            self.assertIn("# Harness CI Risk Scan", text)
            self.assertIn("Found **1** resilience risk", text)
            self.assertIn(pr_comment._COMMENT_MARKER, text)


class CommentPublishTest(unittest.TestCase):
    def test_marker_wins_over_an_older_heading(self):
        chosen = pr_comment.choose_comment([
            {"id": 4, "body": "# Harness CI Risk Scan\nfirst"},
            {"id": 9, "body": "note\n<!-- harness-ci-risk-scan -->"},
            {"id": 2, "body": "unrelated"},
        ])
        self.assertEqual(chosen, "9")

    def test_legacy_heading_is_updated_when_no_marker_exists(self):
        chosen = pr_comment.choose_comment([
            {"id": 4, "body": "# Harness CI Risk Scan\nfirst"},
            {"id": 7, "body": "# Harness CI Risk Scan\nlater"},
            {"id": 8, "body": "someone else"},
        ])
        self.assertEqual(chosen, "7")

    def test_unrelated_comments_are_left_alone(self):
        self.assertEqual(pr_comment.choose_comment([{"id": 1, "body": "lgtm"}]), "")

    def test_github_publish_patches_the_marked_comment(self):
        calls = []

        def fake(provider, url, method, body=None):
            calls.append((method, url, body))
            if method == "GET":
                return json.dumps([
                    {"id": 3, "body": "hello"},
                    {"id": 8, "body": "old\n<!-- harness-ci-risk-scan -->"},
                ]).encode(), {}
            return b"", {}

        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "token"}, clear=True):
            provider = pr_comment.detect_provider("github.com/acme/payments", "41")
            with mock.patch.object(pr_comment, "provider_request", fake):
                action = pr_comment.publish(provider, "next")
        self.assertEqual(action, "updated")
        self.assertEqual(calls[0][0], "GET")
        self.assertIn("per_page=100", calls[0][1])
        self.assertEqual(calls[1][:2], ("PATCH", "https://api.github.com/repos/acme/payments/issues/comments/8"))
        self.assertIn("next", calls[1][2])

    def test_github_broker_publish_posts_without_leaving_the_broker(self):
        calls = []

        def fake(provider, url, method, body=None):
            calls.append((method, url))
            return (b"[]" if method == "GET" else b""), {}

        with mock.patch.dict(os.environ, {
            "GITHUB_TOKEN": "hbroker-placeholder", "GITHUB_API_URL": "", "HARNESS_BROKER_URL": "",
        }, clear=True):
            provider = pr_comment.detect_provider("github.com/acme/payments", "41")
            with mock.patch.object(pr_comment, "provider_request", fake):
                action = pr_comment.publish(provider, "first")
        self.assertEqual(action, "posted")
        self.assertEqual([call[0] for call in calls], ["GET", "POST"])
        for _method, url in calls:
            self.assertTrue(url.startswith("http://127.0.0.1:8443/proxy/api.github.com/"))

    def test_broker_next_page_does_not_call_api_github_directly(self):
        current = "http://127.0.0.1:8443/proxy/api.github.com/repos/acme/payments/issues/41/comments"
        link = '<https://api.github.com/repos/acme/payments/issues/41/comments?page=2>; rel="next"'
        with mock.patch.dict(os.environ, {"GITHUB_API_URL": "", "HARNESS_BROKER_URL": ""}):
            nxt = pr_comment.next_page(current, link)
        self.assertTrue(nxt.startswith("http://127.0.0.1:8443/proxy/api.github.com/"))
        self.assertIn("page=2", nxt)
        self.assertNotIn("https://api.github.com", nxt)

    def test_non_pull_request_does_not_comment(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = pr_comment.main(["--repo", "/tmp", "--pr", "0", "--scan", "missing", "--findings", "missing"])
        self.assertEqual(code, 0)
        self.assertIn("comment skipped", out.getvalue())


class ProviderPublishTest(unittest.TestCase):
    def test_gitlab_nested_group_updates_a_note_with_private_token(self):
        calls = []

        def fake(provider, url, method, body=None):
            calls.append((method, url, body))
            if method == "GET":
                return json.dumps([{"id": 8, "body": "old\n<!-- harness-ci-risk-scan -->"}]).encode(), {}
            return b"{}", {}

        with mock.patch.dict(os.environ, {"GITLAB_TOKEN": "gitlab-token"}, clear=True):
            provider = pr_comment.detect_provider("https://gitlab.com/acme/backend/payments.git", "41")
            self.assertIn("acme%2Fbackend%2Fpayments", provider.list_url)
            self.assertEqual(provider.headers()["PRIVATE-TOKEN"], "gitlab-token")
            self.assertEqual(provider.payload("next"), {"body": "next"})
            with mock.patch.object(pr_comment, "provider_request", fake):
                action = pr_comment.publish(provider, "next")
        self.assertEqual(action, "updated")
        self.assertEqual(calls[1][0], "PUT")
        self.assertTrue(calls[1][1].endswith("/notes/8"))
        self.assertEqual(calls[1][2], "next")

    def test_gitlab_self_managed_host_uses_drone_provider_hint(self):
        with mock.patch.dict(os.environ, {
            "DRONE_REPO_SCM": "GitLab", "GITLAB_TOKEN": "gitlab-token",
        }, clear=True):
            provider = pr_comment.detect_provider("gitlab.example.com/acme/payments", "41")
            self.assertIsInstance(provider, pr_comment.GitLabProvider)
            self.assertTrue(provider.create_url.startswith("https://gitlab.example.com/api/v4/"))

    def test_gitlab_uses_link_and_x_next_page_pagination(self):
        with mock.patch.dict(os.environ, {"GITLAB_TOKEN": "gitlab-token"}, clear=True):
            provider = pr_comment.detect_provider("gitlab.com/acme/payments", "41")
        link = '<https://gitlab.com/api/v4/projects/acme%2Fpayments/merge_requests/41/notes?page=3>; rel="next"'
        _rows, following = provider.parse_page([], {"Link": link}, provider.list_url)
        self.assertIn("page=3", following)
        _rows, following = provider.parse_page([], {"X-Next-Page": "2"}, provider.list_url)
        self.assertIn("page=2", following)

    def test_gitlab_broker_posts_through_the_gitlab_proxy_and_paginates(self):
        calls = []

        def fake(provider, url, method, body=None):
            calls.append((method, url, body))
            if method == "GET":
                return json.dumps([{"id": 8, "body": "old\n<!-- harness-ci-risk-scan -->"}]).encode(), {}
            return b"{}", {}

        with mock.patch.dict(os.environ, {
            "DRONE_NETRC_PASSWORD": "hbroker-placeholder", "HARNESS_BROKER_URL": "",
        }, clear=True):
            provider = pr_comment.detect_provider("gitlab.com/acme/backend/payments", "41")
            self.assertTrue(provider.create_url.startswith("http://127.0.0.1:8443/proxy/gitlab.com/api/v4/"))
            self.assertIn("acme%2Fbackend%2Fpayments", provider.create_url)
            self.assertEqual(provider.headers(), {"Authorization": "Bearer hbroker-placeholder"})
            link = '<https://gitlab.com/api/v4/projects/acme%2Fbackend%2Fpayments/merge_requests/41/notes?page=2>; rel="next"'
            _rows, following = provider.parse_page([], {"Link": link}, provider.list_url)
            self.assertTrue(following.startswith("http://127.0.0.1:8443/proxy/gitlab.com/api/v4/"))
            self.assertIn("page=2", following)
            with mock.patch.object(pr_comment, "provider_request", fake):
                action = pr_comment.publish(provider, "next")
        self.assertEqual(action, "updated")
        self.assertEqual([call[0] for call in calls], ["GET", "PUT"])
        for _method, url, _body in calls:
            self.assertTrue(url.startswith("http://127.0.0.1:8443/proxy/gitlab.com/"))
        self.assertTrue(calls[1][1].endswith("/notes/8"))

    def test_bitbucket_paginates_normalizes_and_updates_raw_content(self):
        calls = []

        def fake(provider, url, method, body=None):
            calls.append((method, url, body))
            if method == "GET" and len(calls) == 1:
                return json.dumps({"values": [], "next": provider.create_url + "?pagelen=100&page=2"}).encode(), {}
            if method == "GET":
                return json.dumps({"values": [
                    {"id": 9, "content": {"raw": "old\n<!-- harness-ci-risk-scan -->"}},
                ]}).encode(), {}
            return b"{}", {}

        with mock.patch.dict(os.environ, {"BITBUCKET_TOKEN": "bitbucket-token"}, clear=True):
            provider = pr_comment.detect_provider("bitbucket.org/acme/payments", "41")
            self.assertEqual(provider.headers()["Authorization"], "Bearer bitbucket-token")
            self.assertEqual(provider.payload("next"), {"content": {"raw": "next"}})
            with mock.patch.object(pr_comment, "provider_request", fake):
                action = pr_comment.publish(provider, "next")
        self.assertEqual(action, "updated")
        self.assertEqual([call[0] for call in calls], ["GET", "GET", "PUT"])
        self.assertIn("page=2", calls[1][1])
        self.assertTrue(calls[2][1].endswith("/comments/9"))

    def test_bitbucket_supports_basic_api_token_authentication(self):
        with mock.patch.dict(os.environ, {
            "DRONE_NETRC_USERNAME": "user@example.com", "DRONE_NETRC_PASSWORD": "api-token",
        }, clear=True):
            provider = pr_comment.detect_provider("bitbucket.org/acme/payments", "41")
            authorization = provider.headers()["Authorization"]
        self.assertTrue(authorization.startswith("Basic "))
        decoded = base64.b64decode(authorization.split(" ", 1)[1]).decode("utf-8")
        self.assertEqual(decoded, "user@example.com:api-token")

    def test_harness_reads_activities_and_patches_a_comment(self):
        calls = []

        def fake(provider, url, method, body=None):
            calls.append((method, url, body))
            if method == "GET":
                return json.dumps([
                    {"id": 7, "text": "unrelated", "created": 1},
                    {"id": 8, "text": "old\n<!-- harness-ci-risk-scan -->", "created": 2},
                ]).encode(), {}
            return b"{}", {}

        env = {
            "HARNESS_API_KEY": "harness-token", "HARNESS_ACCOUNT_ID": "account",
            "HARNESS_ORG_ID": "org", "HARNESS_PROJECT_ID": "project",
            "HARNESS_BASE_URL": "https://app.harness.io",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            provider = pr_comment.detect_provider("git.harness.io/account/org/project/payments", "41")
            self.assertIn("kind=comment", provider.list_url)
            self.assertIn("accountIdentifier=account", provider.list_url)
            self.assertEqual(provider.headers()["x-api-key"], "harness-token")
            self.assertEqual(provider.payload("next"), {"text": "next"})
            with mock.patch.object(pr_comment, "provider_request", fake):
                action = pr_comment.publish(provider, "next")
        self.assertEqual(action, "updated")
        self.assertEqual(calls[1][0], "PATCH")
        self.assertIn("/comments/8?", calls[1][1])
        self.assertIn("orgIdentifier=org", calls[1][1])
        self.assertIn("projectIdentifier=project", calls[1][1])

    def test_harness_activity_pagination_uses_after_and_missing_scope_skips(self):
        env = {"HARNESS_API_KEY": "harness-token", "HARNESS_ACCOUNT_ID": "account",
               "HARNESS_BASE_URL": "https://app.harness.io"}
        with mock.patch.dict(os.environ, env, clear=True):
            provider = pr_comment.detect_provider("git0.harness.io/account/org/project/payments", "41")
        rows = [{"id": i + 1, "text": "note", "created": 100 + i} for i in range(100)]
        _comments, following = provider.parse_page(rows, {}, provider.list_url)
        self.assertIn("after=199", following)
        with mock.patch.dict(os.environ, {"HARNESS_BASE_URL": "https://app.harness.io"}, clear=True):
            with self.assertRaisesRegex(pr_comment.CommentSkip, "account identifier"):
                pr_comment.detect_provider("git.harness.io/account/org/project/payments", "41")

    def test_unsupported_broker_placeholder_is_not_sent_to_provider(self):
        with mock.patch.dict(os.environ, {"DRONE_NETRC_PASSWORD": "hbroker-placeholder"}, clear=True):
            provider = pr_comment.detect_provider("bitbucket.org/acme/payments", "41")
            with self.assertRaisesRegex(pr_comment.CommentSkip, "only GitHub and GitLab support"):
                provider.headers()
        with mock.patch.dict(os.environ, {
            "DRONE_NETRC_PASSWORD": "hbroker-placeholder", "HARNESS_ACCOUNT_ID": "account",
            "HARNESS_BASE_URL": "https://app.harness.io",
        }, clear=True):
            provider = pr_comment.detect_provider("git.harness.io/account/org/project/payments", "41")
            with self.assertRaisesRegex(pr_comment.CommentSkip, "only GitHub and GitLab support"):
                provider.headers()

    def test_bitbucket_broker_placeholder_posts_through_the_local_broker(self):
        with mock.patch.dict(os.environ, {"BITBUCKET_TOKEN": "hbroker-placeholder"}, clear=True):
            provider = pr_comment.detect_provider("bitbucket.org/acme/payments", "41")
            self.assertTrue(provider.create_url.startswith(
                "http://127.0.0.1:8443/proxy/api.bitbucket.org/2.0/repositories/acme/payments/"
            ))
            self.assertEqual(provider.headers()["Authorization"], "Bearer hbroker-placeholder")
            self.assertNotIn("https://api.bitbucket.org", provider.create_url)
            _rows, following = provider.parse_page(
                {"values": [], "next": "https://api.bitbucket.org/2.0/repositories/acme/payments/pullrequests/41/comments?page=2"},
                {},
                provider.list_url,
            )
            self.assertTrue(following.startswith("http://127.0.0.1:8443/proxy/api.bitbucket.org/"))
            self.assertIn("page=2", following)

    def test_harness_code_token_posts_through_the_local_broker(self):
        env = {
            "HARNESS_CODE_TOKEN": "hbroker-placeholder", "HARNESS_ACCOUNT_ID": "account",
            "HARNESS_ORG_ID": "org", "HARNESS_PROJECT_ID": "project",
            "HARNESS_BASE_URL": "https://app.harness.io",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            provider = pr_comment.detect_provider("git.harness.io/account/org/project/payments", "41")
            self.assertTrue(provider.create_url.startswith("http://127.0.0.1:8443/proxy/app.harness.io/gateway/code/"))
            self.assertEqual(provider.headers()["x-api-key"], "hbroker-placeholder")
            self.assertNotIn("https://app.harness.io", provider.create_url)

    def test_unscoped_harness_api_key_placeholder_stays_off_the_broker(self):
        env = {
            "HARNESS_API_KEY": "hbroker-placeholder", "HARNESS_ACCOUNT_ID": "account",
            "HARNESS_BASE_URL": "https://app.harness.io",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            provider = pr_comment.detect_provider("git.harness.io/account/org/project/payments", "41")
            with self.assertRaisesRegex(pr_comment.CommentSkip, "only GitHub and GitLab support"):
                provider.headers()
        self.assertTrue(provider.create_url.startswith("https://app.harness.io/"))


class ProviderMainTest(unittest.TestCase):
    def run_main(self, repo_url, env, list_payload):
        requests = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, payload in (
                ("scan.json", scan_body(repo_url)), ("findings.json", {"findings": []}),
                ("rules.json", {"items": []}), ("coverage.json", {"summary": {"actionable": 0, "uncovered": 0}}),
            ):
                (root / name).write_text(json.dumps(payload), encoding="utf-8")

            def fake(request, timeout):
                requests.append(request)
                if isinstance(list_payload, Exception):
                    raise list_payload
                return FakeResponse(list_payload if request.get_method() == "GET" else {})

            opener = mock.Mock()
            opener.open = fake
            out = io.StringIO()
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(pr_comment.urllib.request, "urlopen", fake), \
                    mock.patch.object(pr_comment.urllib.request, "build_opener", return_value=opener), \
                    contextlib.redirect_stdout(out):
                code = pr_comment.main([
                    "--repo", "/tmp", "--pr", "41", "--scan", str(root / "scan.json"),
                    "--findings", str(root / "findings.json"), "--rules", str(root / "rules.json"),
                    "--coverage", str(root / "coverage.json"), "--score", "42",
                ])
        return code, out.getvalue(), requests

    def test_cli_posts_through_each_supported_provider(self):
        cases = [
            ("github.com/acme/payments", {"GITHUB_TOKEN": "github-token"}, [], "GitHub"),
            ("gitlab.com/acme/backend/payments", {"GITLAB_TOKEN": "gitlab-token"}, [], "GitLab"),
            ("bitbucket.org/acme/payments", {"BITBUCKET_TOKEN": "bitbucket-token"}, {"values": []}, "Bitbucket"),
            ("git.harness.io/account/org/project/payments", {
                "HARNESS_API_KEY": "harness-token", "HARNESS_ACCOUNT_ID": "account",
                "HARNESS_ORG_ID": "org", "HARNESS_PROJECT_ID": "project",
                "HARNESS_BASE_URL": "https://app.harness.io",
            }, [], "Harness Code"),
        ]
        for repo, env, payload, provider_name in cases:
            with self.subTest(provider=provider_name):
                code, output, requests = self.run_main(repo, env, payload)
                self.assertEqual(code, 0)
                self.assertIn("comment posted", output)
                self.assertIn(provider_name, output)
                self.assertEqual([request.get_method() for request in requests], ["GET", "POST"])
                body = json.loads(requests[1].data.decode("utf-8"))
                text = body.get("body") or body.get("text") or body["content"]["raw"]
                self.assertIn("# Harness CI Risk Scan", text)
                self.assertIn("**RR Score:** 42.", text)
                self.assertIn(pr_comment._COMMENT_MARKER, text)

    def test_cli_gitlab_broker_placeholder_posts_through_local_broker(self):
        code, output, requests = self.run_main("gitlab.com/acme/backend/payments", {
            "DRONE_NETRC_PASSWORD": "hbroker-placeholder", "HARNESS_BROKER_URL": "",
        }, [])
        self.assertEqual(code, 0)
        self.assertIn("comment posted", output)
        self.assertEqual([request.get_method() for request in requests], ["GET", "POST"])
        for request in requests:
            self.assertTrue(request.full_url.startswith("http://127.0.0.1:8443/proxy/gitlab.com/api/v4/"))
            self.assertEqual(request.headers["Authorization"], "Bearer hbroker-placeholder")
            self.assertNotIn("Private-token", request.headers)

    def test_cli_network_failure_is_non_fatal(self):
        code, output, requests = self.run_main(
            "gitlab.com/acme/payments", {"GITLAB_TOKEN": "gitlab-token"}, urllib.error.URLError("offline"),
        )
        self.assertEqual(code, 0)
        self.assertIn("comment not posted", output)
        self.assertIn("offline", output)
        self.assertEqual(len(requests), 1)

    def test_cli_missing_harness_token_and_unsupported_provider_are_non_fatal(self):
        code, output, requests = self.run_main("git.harness.io/account/org/project/payments", {
            "HARNESS_ACCOUNT_ID": "account", "HARNESS_BASE_URL": "https://app.harness.io",
        }, [])
        self.assertEqual(code, 0)
        self.assertIn("comment not posted: no Harness Code token", output)
        self.assertEqual(requests, [])
        code, output, requests = self.run_main("example.com/acme/payments", {}, [])
        self.assertEqual(code, 0)
        self.assertIn("comment skipped: unsupported repository provider", output)
        self.assertEqual(requests, [])
