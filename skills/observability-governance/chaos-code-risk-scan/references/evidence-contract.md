# Evidence contract

This document describes the payloads the skill sends and the checks applied
to them on each side.

## 1. Create the scan

MCP: `harness_create` with `resource_type: chaos_risk_scan`.

```json
{
  "identity": "code-scan-<repo>-<short-sha>-<yyyymmddhhmm>",
  "name": "Code scan <repo>@<short-sha>",
  "tags": ["code-scan"],
  "scanType": "CodeRepository",
  "detectionMethod": "External",
  "source": {
    "codeRepository": {
      "repoURL": "github.com/acme/payments",
      "branch": "main",
      "commitSHA": "<40-char sha>",
      "provider": "github",
      "linkedServices": [
        { "module": "services/api", "chaosServiceIdentity": "payments-api" }
      ]
    }
  }
}
```

- `repoURL` is normalised to `host/org/repo`, with no scheme, no credentials,
  no `.git` suffix, and no `127.0.0.1:<port>/proxy/` broker prefix.
- A pull request scan uses `scanType` `CIRiskScan` and sets `scope`
  `pullRequest`, `pullRequestNumber`, `targetBranch`, and `baseSHA` (the
  merge-base of the target branch and `HEAD`). A scan with no pull request
  number stays `CodeRepository` and omits those four fields.
- `build_payload.py` writes this body from `preflight.json`. Do not add or
  remove fields by hand. A pull request body without `baseSHA` is rejected
  when findings are submitted.
- When `preflight.scanIdentity` is set, the file is only
  `{"status": "ANALYSING", "source": {...}}` for `harness_update`. It has no
  name and no scan type.

```json
{
  "identity": "ci-scan-<repo>-pr-<number>-<yyyymmddhhmm>",
  "name": "CI scan <repo> PR <number>@<short-sha>",
  "tags": ["ci-scan"],
  "scanType": "CIRiskScan",
  "detectionMethod": "External",
  "source": {
    "codeRepository": {
      "repoURL": "github.com/acme/payments",
      "branch": "feature",
      "commitSHA": "<40-char sha>",
      "provider": "github",
      "scope": "pullRequest",
      "pullRequestNumber": "3",
      "targetBranch": "main",
      "baseSHA": "<merge-base sha>",
      "linkedServices": [
        { "module": ".", "chaosServiceIdentity": "payments" }
      ]
    }
  }
}
```
- `linkedServices` is optional. Each entry links a module path to an existing
  Harness chaos service. A module with no link is matched to the
  CodeRepository chaos service whose `repoURL` and `module` match. A module
  with neither is rejected per finding and not stored.

## 2. Submit the findings

MCP: `harness_execute` with `resource_type: chaos_risk_scan`,
`action: submit_findings` and the scan identity.

```json
{
  "findings": [
    {
      "riskRuleId": "code-outbound-call-without-timeout",
      "riskName": "Payment provider client has no timeout",
      "description": "The charge handler calls the provider through http.DefaultClient.",
      "impact": "A slow provider blocks every charge request goroutine.",
      "module": "services/api",
      "evidence": ["http.DefaultClient.Do(req) in the charge handler, with no context deadline"],
      "remediation": ["Use a client with Timeout: 5s, or set a context deadline per call"],
      "resilienceTestingRec": ["Inject pod-network-latency of 3s on the provider egress and check that charge p99 stays under 5s"],
      "codeLocations": [
        { "file": "services/api/charge.go", "startLine": 41, "endLine": 43, "snippet": "resp, err := http.DefaultClient.Do(req)" }
      ],
      "callSiteCount": 7,
      "tags": ["ciRange:pullRequest"]
    }
  ],
  "commitSHA": "<40-char sha>"
}
```

`tags` is only on a pull request scan, and the only value this skill sends is
`ciRange:pullRequest`. A code scan omits `tags`. `commitSHA` is always on the
submit body. `evidence`, `remediation`, and `resilienceTestingRec` are arrays
of strings. A single string is rejected.

## Field rules

| Field | Local check (`validate_evidence.py`) | Server check |
|---|---|---|
| `riskRuleId` | Exists in the fetched rule list. A custom rule must have `spec.includeInPassiveScan` true; system rules are eligible without the flag | Rule exists in scope (or is a system rule), `spec.dataSource == SourceCode`, and a custom rule has `spec.includeInPassiveScan` true |
| `riskName`, `evidence`, `remediation` | Non-empty | Non-empty |
| `evidence`, `remediation`, `resilienceTestingRec` | Arrays of strings. A string is rejected. `resilienceTestingRec` names at least one fault from the rule | Same. `resilienceTestingRec` names at least one fault from the rule's `spec.faults` |
| `codeLocations` | 1 to 5 entries; file inside the repo and not excluded by scope; snippet appears verbatim within the line range at `commitSHA` | 1 to 5 entries; relative path with no `..`; `1 <= startLine <= endLine`; snippet at most 2000 characters |
| `module` | Path inside the repo, or `.` for the root | Relative path with no `..` |
| `severity`, `category`, `riskRuleName` | Not sent | Taken from the rule; any sent value is overwritten |
| Count | One finding per (rule, module) | At most 100 findings per request |

`validationType` is always `Passive` for code findings. A finding becomes
`Confirmed` only when a chaos experiment's probe with
`ruleDetails.ruleIdentity` set to the rule fails.

## Deduplication

The server fingerprints each finding by its chaos service and `riskRuleId`, so
the same (rule, module) reported by a later scan updates the existing risk.
Re-detection keeps the `Ignored` status and reopens `Resolved` risks.

## Suppression

An inline comment on the line, or the line above it, suppresses a code
location locally:

```
// harness-chaos-ignore: code-outbound-call-without-timeout provider SDK sets its own deadline
```

The comment needs both a rule identity and a reason. A finding whose code
locations are all suppressed is dropped.
