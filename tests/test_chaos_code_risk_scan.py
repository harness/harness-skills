#!/usr/bin/env python3
"""Tests for the chaos code risk scan scripts.

Usage: python3 -m unittest tests/test_chaos_code_risk_scan.py [-v]
Run from the repo root.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import unittest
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


class ClassifyTest(unittest.TestCase):
    def test_cursor_code_scan_has_no_identity(self):
        chosen = preflight.classify("", "", "")
        self.assertEqual(chosen["scanType"], "CodeRepository")
        self.assertEqual(chosen["scanIdentity"], "")
        self.assertEqual(chosen["pullRequestNumber"], "")
        self.assertEqual(chosen["baseSHA"], "")

    def test_worker_code_scan_keeps_the_precreated_scan(self):
        chosen = preflight.classify("null", "", "scan-code")
        self.assertEqual(chosen["scanType"], "CodeRepository")
        self.assertEqual(chosen["scanIdentity"], "scan-code")
        self.assertEqual(chosen["pullRequestNumber"], "")

    def test_worker_ci_scan(self):
        chosen = preflight.classify("41", "main", "scan-ci")
        self.assertEqual(chosen, {
            "scanType": "CIRiskScan",
            "pullRequestNumber": "41",
            "targetBranch": "main",
            "baseSHA": "",
            "scanIdentity": "scan-ci",
        })

    def test_missing_target_is_still_a_ci_scan(self):
        chosen = preflight.classify("41", "null", "scan-ci")
        self.assertEqual(chosen["scanType"], "CIRiskScan")
        self.assertEqual(chosen["targetBranch"], "")
        self.assertEqual(chosen["scanIdentity"], "scan-ci")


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

    def test_worker_code_scan_updates_the_existing_scan(self):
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

    def test_worker_ci_scan_updates_with_pull_request_source(self):
        body = build_payload.build_scan(INVENTORY, ["api=payments-api"], "41", "main", "abc123", "scan-ci")
        self.assertEqual(set(body), {"status", "source"})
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
        self.assertEqual((number, target, base, identity), ("41", "main", "abc123", "scan-ci"))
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
    def body(self, coverage):
        scan = {"identity": "scan-ci", "status": "COMPLETED", "source": {"codeRepository": {
            "commitSHA": "abcdef1234567890", "repoURL": "github.com/acme/payments",
        }}}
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

    def test_publish_patches_the_marked_comment(self):
        calls = []

        def fake(url, token, method, body=None):
            calls.append((method, url, body))
            if method == "GET":
                payload = json.dumps([
                    {"id": 3, "body": "hello"},
                    {"id": 8, "body": "old\n<!-- harness-ci-risk-scan -->"},
                ]).encode()
                return payload, {}
            return b"", {}

        with mock.patch.object(pr_comment, "github_request", fake):
            action = pr_comment.publish(
                "https://api.github.com/repos/acme/payments/issues/41/comments",
                "next",
                "token",
            )
        self.assertEqual(action, "updated")
        self.assertEqual(calls[0][0], "GET")
        self.assertEqual(calls[1][:2], ("PATCH", "https://api.github.com/repos/acme/payments/issues/comments/8"))
        self.assertIn("next", calls[1][2])

    def test_publish_posts_when_the_pull_request_has_no_scan_comment(self):
        calls = []

        def fake(url, token, method, body=None):
            calls.append(method)
            return (b"[]" if method == "GET" else b""), {}

        list_url = "http://127.0.0.1:8443/proxy/api.github.com/repos/acme/payments/issues/41/comments"
        with mock.patch.object(pr_comment, "github_request", fake):
            action = pr_comment.publish(list_url, "first", "hbroker-placeholder")
        self.assertEqual(action, "posted")
        self.assertEqual(calls, ["GET", "POST"])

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
