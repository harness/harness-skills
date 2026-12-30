---
name: chaos-code-risk-scan
description: >-
  Scan a source code repository for resilience risks that a Harness chaos
  experiment can prove (outbound calls without timeouts, retries without
  backoff, missing graceful shutdown, health checks that mask dependency
  state, unbounded queues and pools, local state), map each one to a generic
  SourceCode risk rule, and report them to Harness as a CIRiskScan when
  DRONE_PULL_REQUEST is a positive integer, otherwise as a CodeRepository
  risk scan. Use when the user asks to scan a repo or service code for resilience
  or chaos risks, or wants code findings they can verify with chaos
  experiments. Do not use for manifest or pipeline risk scans (those run in
  Harness), to create or run chaos experiments (use chaos-experiment), or for
  security or code quality review. Trigger phrases: scan this repo for
  resilience risks, chaos code scan, find chaos-provable risks, code risk
  scan, resilience review of this service.
metadata:
  author: Harness
  version: 1.2.0
  mcp-server: harness-mcp-v2
  module: CHAOS
  summary: Scan a code repository for chaos-provable resilience risks and report them as a risk scan
license: Apache-2.0
compatibility: >-
  Requires Harness MCP v2 server (harness-mcp-v2) with chaos_risk_rule
  create/update and chaos_risk_scan submit_findings, Python 3.9 or later, and git
---

# Chaos Code Risk Scan

Find resilience risks in a repository that a chaos experiment can turn into a
pass/fail result, and send them to Harness as a `CIRiskScan` for a pull
request or a `CodeRepository` risk scan otherwise.
Harness then scores them, adds them to the scan report and, for modules linked
to a chaos service, recommends experiments.

The work is split so evidence cannot be invented: scripts extract facts and
verify snippets; you only map verified facts to rules and write the
explanation; the server re-validates everything.

## Harness MCP server selection

Before Phase 2, select the Harness MCP server once and use it for every
`harness_*` call in this skill. When a connector-backed Harness MCP server is
available, such as `mcp__account_mcp__*`, use that server and do not call the
built-in `mcp__harness__*` tools. Use the built-in server only when no
connector-backed Harness MCP server is available. Do not switch servers after
an authentication failure.

## Which run this is

Preflight chooses the run. Do not choose it yourself, and do not read
`DRONE_PULL_REQUEST` or `CHAOS_RISK_SCAN_ID` yourself.

| Run | `preflight.json` | Phase 9 |
|---|---|---|
| CI pull request | `scanType` `CIRiskScan`, `scanIdentity` empty | Create the scan, submit, then `pr_comment.py` |
| Code scan, UI | `scanType` `CodeRepository`, `scanIdentity` set | Update that scan and submit. No comment |
| Code scan, Cursor or another external agent | `scanType` `CodeRepository`, `scanIdentity` empty | Create the scan, then submit. No comment |

A CI pull request has no scan yet. Empty `scanIdentity` on `CIRiskScan` is
the normal run. Create it in Phase 9. Do not re-read `CHAOS_RISK_SCAN_ID`,
and do not treat the empty id as a missing scan.

`scanIdentity` is set only for a code scan the UI already created. That is
the scan this run fills. It is not a baseline, and it is not a CI scan. A
set `scanIdentity` never means create a second scan.

One prompt runs the whole flow. Do not ask the user to choose an org, project, module,
service, rule, or to approve a create or a submit. Stop only when there is no git
checkout under the workspace, the checkout has no `origin` remote, preflight exits 1,
or the Harness MCP call fails authentication (`invalid api key` or not authenticated).
When preflight exits 1 and it recorded a `scanIdentity`, that is a UI code
scan: mark it `ERRORED` before stopping. An empty `scanIdentity` is a CI pull
request or a code scan from Cursor or another external agent. No scan exists
yet, so stop with no scan update. An
authentication failure is not retried. Any other tool error is retried once.
A create or update that times out, or that returns no success body, is not a
failure yet: list that resource by identity and reuse it when it exists. Report
a stop at the end. Do not pause the scan to ask how to proceed.

Pass `confirm: true` on every `harness_create` and on the attach update below.
If a write is blocked because no confirmation prompt could be shown, retry that
same call once with `confirm: true`. Do not attach a runtime discovered service
during the scan. After the summary, offer that attachment in one sentence and
stop. Ask for the discovered service and probes only after the user asks to attach.

MANDATORY — Tool Result Verification:
- NEVER claim a tool call succeeded without an explicit success response from the tool.
- NEVER fabricate, assume, or pre-empt tool results. If a call did not return a confirmed result, say so and retry.
- NEVER submit a finding that `validate_evidence.py` dropped, and never edit a snippet to make it pass.
- A confirmation card is not a reason to stop. Retry with `confirm: true`, then continue.

## Instructions

`SKILL_DIR` is the directory containing this file. `TMP` is `/tmp/chaos-scan`.
`REPO` is the `repo` path from preflight. Each shell command is a new process, so
a variable set in an earlier command is empty. In the same command, assign
`SKILL_DIR`, `TMP`, and `REPO` with `;`, then run `mkdir` and `python3`
(`SKILL_DIR=...; TMP=...; REPO=...; mkdir -p "$TMP" && python3 ...`). A prefix
such as `SKILL_DIR=... mkdir` applies to `mkdir` only, so `python3` would see
empty variables. Run that whole block as one command. Do not export them first,
and do not run the `python3` line by itself. Keep the JSON
in `$TMP`, not in the user's repository. Do not pretty-print
`inventory.json`, `scan.json`, or `findings.json`. Open `inventory.json` only
to copy a snippet. Do not open `preflight.py`, `validate_evidence.py`, or
[evidence-contract.md](references/evidence-contract.md).

### Phase 1: Scope and preflight

Run preflight once. It resolves the repository, reads `DRONE_PULL_REQUEST` and
`CHAOS_RISK_SCAN_ID`, and for a pull request fetches the target branch and
records `baseSHA`. Do not run git, change git config, call the git proxy, or print
those variables yourself.
Pass `--repo` only when the user named a path. Inventory walks the git repository that contains `--repo`, and coverage applies to every module in that repository.

```bash
SKILL_DIR="<directory containing this file>"; TMP="/tmp/chaos-scan"; mkdir -p "$TMP" && python3 "$SKILL_DIR/scripts/preflight.py" [--repo PATH] --out "$TMP/preflight.json"
```

If preflight exits 1, read `$TMP/preflight.json` when it exists. That file has
`error` and `scanIdentity`. It is not a repository. Do not inventory, do not
create a scan, and do not post a pull request comment.

- `scanIdentity` non-empty: a code scan the UI already created. `harness_update`
  that scan with `confirm: true`, `status` `ERRORED`, and `errorMessage` set to
  `error`. Do not create a replacement scan. Then stop.
- `scanIdentity` empty, or the file missing: a CI pull request, or a code scan
  from Cursor or another external agent. No scan exists yet. Stop.

When preflight exits 0, read the file once. `$REPO` is `repo`. Use the
table above for `scanType` and `scanIdentity`. Empty `org` and `project` mean
the MCP session scope is already set: say that, and do not ask for them or pass
`org_id` or `project_id` on any call. Do not read `CHAOS_RISK_SCAN_ID` again,
and do not rewrite the file. When `dirty` is true, continue and say in the
summary that uncommitted files were ignored.

### Phase 2: Last scan of this type, then inventory

Phase 1 already chose the scan type. Look up only that type before reading
any source. A `CodeRepository` scan is never the baseline for a `CIRiskScan`,
and a `CIRiskScan` is never the baseline for a `CodeRepository` scan. The same
commit on the other type does not skip this run.

One code-repository custom service covers every branch of a module; reuse it
whether this is a first scan, a diff, or a skip. Do not create another service
because the branch changed.

| `preflight.scanType` | List filter | A previous scan counts when |
|---|---|---|
| `CIRiskScan` | `scan_type: "CIRiskScan"` and `repo_url` | `repoURL` matches and `pullRequestNumber` is this pull request |
| `CodeRepository` | `scan_type: "CodeRepository"` and `repo_url` | `repoURL` matches and `branch` is the current branch |

`repoURL` is host/org/repo with no scheme. A scan of another pull request, or
another branch, is not a baseline.

Ignore the scan whose identity is `preflight.scanIdentity` when choosing this
baseline. It is the UI code scan being filled. A CI run has no such identity.

A `CIRiskScan` uses the empty column below. Empty `scanIdentity` is expected.
Do not re-read `CHAOS_RISK_SCAN_ID`.

| Previous scan of this type | `scanIdentity` empty (CI, or a code scan with no UI scan) | `scanIdentity` set (UI code scan) |
|---|---|---|
| None | Full inventory. Phase 9 creates the scan. | Full inventory. Phase 9 updates that scan. |
| Same `commitSHA` as `HEAD` | Stop. Do not inventory, fetch rules, create services, or create a scan. Say which scan type, branch, pull request, and commit were already scanned. | Do not fetch rules or create services. Run inventory with `--since` set to that commit, expect `scanMode unchanged`, and do not open source files. Phase 9 updates that scan and submits an empty findings list so the UI scan completes. |
| Different `commitSHA` | Diff only. Pass that commit as `--since`. Phase 9 creates the scan when the diff has findings. When it has none, stop. Do not create a scan. The previous scan stays the baseline. | Diff only. Pass that commit as `--since`. Phase 9 updates that scan and submits the findings, including an empty list, so the UI scan completes. Do not create another. |

If that previous commit is not an ancestor of `HEAD` (a rebase, or a commit git
cannot resolve), a diff is not possible. Inventory falls back to a full scan
and Phase 9 still records the scan. Say that in the summary.

1. Use `repoURL`, `branch`, and `commitSHA` from `$TMP/preflight.json`. Do not
   run git to read them again.
2. `harness_list(resource_type="chaos_risk_scan", filters={scan_type: "<preflight scanType>", repo_url: "<preflight repoURL>", sort_field: "lastUpdated", sort_ascending: false})`.
   Take the newest scan that matches the row for this type. If a list item has
   no `source`, `harness_get` that scan. Ignore scans of the other type. A code
   scan with an empty branch matches only when no same-branch code scan exists.
   A scan that is listed but returns 404 on `harness_get` was deleted: treat it
   as no baseline, and say so in the summary. Keep the baseline scan identity;
   Phase 4 uses it for the regression check. Compare its `commitSHA` to `HEAD`
   and follow the table above. Stop here on an equal commit only when
   `scanIdentity` is empty. When it is set, an equal commit still continues to
   the unchanged inventory and Phase 9.
3. Run inventory. Pass `--since <commitSHA>` only for a same-type baseline
   with a different commit. Start at `--max-per-kind 80` so a large module is not scanned twice.

```bash
SKILL_DIR="<directory containing this file>"; TMP="/tmp/chaos-scan"; REPO="<preflight repo>"; mkdir -p "$TMP" && python3 "$SKILL_DIR/scripts/inventory.py" --repo "$REPO" --out "$TMP/inventory.json" --max-per-kind 80 [--since COMMIT]
```

4. The stderr line starts with `scanMode`. Use that. When `scanIdentity` is empty
   and the baseline commit equals `HEAD`, step 2 already stopped. Otherwise:

- `diff` — facts cover only files changed since `repo.baseCommit`. Map and submit
  only those. Open only files cited by facts. When `scanIdentity` is empty and
  validation kept no findings, stop. Do not create a scan. The previous scan
  stays the baseline. Otherwise Phase 9 records the scan.
- `full` — this pull request or branch has no previous scan of this type, or
  its commit cannot bound a diff. Scan the tree as usual. Phase 9 records the scan.
- `unchanged` — `HEAD` is the commit already scanned for this scan type. Do not
  fetch rules, create services, or open source files. When `scanIdentity` is
  empty, stop. When it is set, continue at Phase 9 and submit an empty findings
  list to that scan. A code scan of this commit does not make a CI run unchanged.

5. If that line says `truncated=yes`, re-run inventory once with a higher
   `--max-per-kind` before Phase 3. `truncated=none` means every fact was kept.

Stderr lines that start with `module` give the path and `service=` identity for
`--link`. Lines that start with `actionable` are the read list (`kind`, `file`,
`startLine`, and the deciding attrs). Do not pretty-print `inventory.json`.
Open a cited source file once, decide every fact in it, and write the draft.
Do not print the inventory, and do not repeat the analysis. Open `inventory.json`
only to copy a snippet into a finding. Facts are candidates, not findings.
Test, example, vendor, generated, tooling and frontend-only code is already
excluded. Unchanged files are left as they were on the previous scan; this run
does not re-judge them.

### Phase 3: Fetch rules

`harness_list(resource_type="chaos_risk_rule", filters={data_source: "SourceCode", include_in_passive_scan: true}, compact=false)`, all pages.
That list is every system SourceCode rule plus this account's custom rules that opted into the passive scan. A custom rule with `spec.includeInPassiveScan` false is stored and is not used here. Do not pass an org or project: custom rules are account scoped, and a create that sends them still stores an account rule. A rule stored with an org and project is not in this list. `include_all_scope` is not a filter, so the skill cannot see it.
Write `$TMP/rules.json` as `{"items":[...]}`. Each item keeps `identity`, `name`,
`severity`, and `spec` with `faults`, `isSystem`, `includeInPassiveScan`, and
`dataSource` set to `["SourceCode"]`. Omit `prompt`, `description`, and `tags`.
System rules in that list stay eligible when `spec.includeInPassiveScan`
is false. Call `harness_get(resource_type="chaos_risk_rule", resource_id=<identity>)`
only for a rule whose `spec.faults` is missing. Do not open
[failure-modes.md](references/failure-modes.md) unless Phase 5 is creating a rule.

### Phase 4: Map facts to rules

The inventory is deterministic, so the verdicts must be too: two scans of the same
commit must report the same risks. Every actionable fact ends in exactly one state:
**reported** in a finding, or **cleared** by a cited mitigation. There is no third
state such as "skipped", "low impact" or "not verified".

Actionable facts, per `scripts/coverage.py`:

| Fact | Actionable when |
|---|---|
| `outbound_client` | `timeout` is `none` or `unknown` |
| `retry_construct` | `backoff` is `none` or `constant`, or `attempt_cap` is not `bounded` |
| `health_endpoint`, `serving_entrypoint`, `local_state` | always (open the file and decide) |

Work module by module. Group the actionable facts by file. Read each cited file
once, in one batch, and decide every fact in that file from that read. On a
`diff` scan, do not open a file the inventory did not cite. Do not grep the
repository.

| Fact | Report | Clear |
|---|---|---|
| `health_endpoint`, liveness, `calls_dependency` | finding | |
| `health_endpoint`, readiness, `static_ok` | finding | |
| `health_endpoint`, liveness, `static_ok` | | `health_check_correct` |
| Handler whose mux is never passed to a listener | | `not_serving_path` |
| `serving_entrypoint` | finding, unless `Shutdown` or `signal.Notify` is in this file or `main.go` | `graceful_shutdown_present` |

`probe=ambiguous` is not a third verdict. Read the handler and apply the
liveness or readiness row. A static handler that is only a startup or liveness
check clears as `health_check_correct`. A static handler registered as
readiness is a finding.

For shutdown, open the cited file and `main.go` only. Report a `pool_or_queue`
fact from its snippet. Do not search for `MaxBytesReader`. Open another file
only when the mitigation lives there, such as a shared client factory.
For every actionable fact, look for a mitigation:

- A shared client factory or `client.Timeout` set after construction, a context deadline
  at the call site, a mesh timeout in repo config.
- A resilience library with exponential backoff and jitter wrapping the call.
- `Shutdown`/`Stop` called after SIGTERM; readiness that returns non-2xx when the
  dependency is down; state kept in an external store.
- The code is startup-only, a CLI or a one-shot job (cite the entry point line).
- A `harness-chaos-ignore` comment.

If a mitigation exists, add a disposition (below). If none does, it is a finding.
Do not clear a fact because the call looks minor (a Slack notifier, a reporter, a
library helper): a call that can hang is a risk wherever it sits. Do not clear a
fact you have not opened. `attrs.timeout: unknown` needs a look at the call site;
if you still cannot tell, report it with the uncertainty in `evidence`, not drop it.

A retry with backoff does not bound a single attempt. A client with no `Timeout` is
still a timeout finding even when its retries use backoff.

Write one finding per (rule, module) for every module that has an uncleared fact. Put
up to 5 call sites in `codeLocations` and the total in `callSiteCount`. Count call
sites from the inventory (`grep`-verifiable), not by estimate. Cap: 8 findings per module.

Write `$TMP/dispositions.json` for every cleared fact:

```json
{"dispositions": [
  {"module": "subscriber", "file": "subscriber/pkg/common/restCall.go", "startLine": 61,
   "kind": "outbound_client", "reason": "shared_factory_timeout",
   "mitigation": {"file": "subscriber/pkg/common/restCall.go", "line": 70},
   "note": "client.Timeout is set to 40s right after construction"}
]}
```

`reason` is one of `shared_factory_timeout`, `context_deadline`, `mesh_timeout`,
`resilience_library`, `bounded_backoff`, `graceful_shutdown_present`,
`health_check_correct`, `external_store`, `not_serving_path`, `suppressed`,
`pattern_absent` (the match is not the risk: an import used only to parse, a
build-time tool, or a file written for this run and never read back; cite the
real usage).
`mitigation` must point at a real file and line at `HEAD`.

**Regression check against the baseline.** When Phase 2 found a baseline scan that
still exists, fetch its findings (`harness_execute(resource_type="chaos_risk_scan",
action="report", resource_id=<baseline>)`). For each prior (rule, module), either this
scan reports it again or you confirm at `HEAD` that the cited code changed or was
fixed. Say which in the summary. A prior finding whose rule is absent from the
Phase 3 list is not re-reported. Find out why with
`harness_get(resource_type="chaos_risk_rule", resource_id=<rule>)` and say so in
the summary. Do not pass org or project. A system rule (`spec.isSystem`
true) is still eligible: `spec.includeInPassiveScan` does not change that. A
custom rule was opted out only when this get returns it with
`spec.includeInPassiveScan` false. A not-found means the
account has no rule with that identity. It is not proof the rule was deleted:
a project-scoped rule with the same identity is invisible to this get. A rule
whose `spec.dataSource` is not `SourceCode` does not apply to code.
A prior finding that vanished with unchanged code and a rule still in the list
means you under-reported: go back and report it.

### Phase 5: Create missing catalog rules

If a confirmed risk has no matching rule, follow [rule-authoring.md](references/rule-authoring.md).

- An existing rule covers the failure mode: use it. Do not update it.
- No rule exists, and the failure mode is in failure-modes.md: first
  `harness_get(resource_type="chaos_risk_rule", resource_id=<catalog identity>)`.
  Do not pass org or project. Create only when that get is not found. A
  not-found means the account has no rule with that identity. A project-scoped
  rule with the same identity is invisible, and this create can duplicate it.
  `harness_create` the catalog rule with `spec.includeInPassiveScan` set to true
  and `confirm: true`. `confirm` only skips the MCP approval card; it is not
  the API's `confirmNewRule`. Do not show a confirmation message and do not
  wait. A rule this get returns is the account rule: use it and do not create
  another. A system rule (`spec.isSystem` true) is usable even when
  `spec.includeInPassiveScan` is false. A custom rule with that flag false or
  omitted is stored and is not in the passive scan: drop the finding and name
  the rule in the summary as needing to be opted in. That flag is not evidence
  the rule is project-scoped.
- A create that returns 409 with `matches` means an existing rule already covers
  the failure mode. During a scan never resend with `confirmNewRule`. Use the
  match that is a system rule or is in `$TMP/rules.json`, cite its `identity`,
  and keep the finding. If no match is usable, drop the finding and list the
  matches in the summary.
- Anything else: drop the finding and list it in the summary.

After any create, re-fetch rules into `$TMP/rules.json` the same way as Phase 3.
The confirmation message in
rule-authoring.md applies only when the user asked to add or edit a rule on its own.

### Phase 6: Draft findings

Write `$TMP/draft.json` as `{"findings": [...]}`. Each finding has these keys:
`riskRuleId`, `riskName`, `description`, `impact`, `module`, `evidence`,
`remediation`, `resilienceTestingRec`, `codeLocations`, `callSiteCount`.
`riskRuleId` is the rule `identity`. Do not use `ruleIdentity`.

- `codeLocations[].snippet` is copied verbatim from the inventory or the file at `HEAD`.
- `evidence`, `remediation`, and `resilienceTestingRec` are JSON arrays of strings. A single string is invalid. Each `resilienceTestingRec` entry names one fault from that rule's `spec.faults`.
- `module` is the inventory module path (`.` for the root).
- Do not send severity or category; they come from the rule.
- If validation fails, the reason names the field. Patch that field in `$TMP/draft.json`. Do not rewrite the file, and do not read `validate_evidence.py`, `_common.py`, or [evidence-contract.md](references/evidence-contract.md).

### Phase 7: Validate

```bash
SKILL_DIR="<directory containing this file>"; TMP="/tmp/chaos-scan"; REPO="<preflight repo>"; mkdir -p "$TMP" && python3 "$SKILL_DIR/scripts/validate_evidence.py" --repo "$REPO" \
  --rules "$TMP/rules.json" --findings "$TMP/draft.json" --out "$TMP/valid.json"
```

Read `dropped`. Fix a finding only if the reason is a mistake you made (wrong line
range, missing fault name) and the code really shows the risk; otherwise leave it dropped.
Code marked `harness-chaos-ignore: <rule> <reason>` is suppressed on purpose; respect it.

Then run the coverage gate. It must exit 0 before you onboard or submit anything:

```bash
SKILL_DIR="<directory containing this file>"; TMP="/tmp/chaos-scan"; REPO="<preflight repo>"; mkdir -p "$TMP" && python3 "$SKILL_DIR/scripts/coverage.py" --repo "$REPO" --inventory "$TMP/inventory.json" \
  --findings "$TMP/valid.json" --dispositions "$TMP/dispositions.json" --out "$TMP/coverage.json"
```

Exit 1 means some actionable fact is neither reported nor cleared, or a disposition
cites an unacceptable reason or a missing mitigation line. Read `uncovered` and
`badDispositions` in `coverage.json`, open each file, then add a finding or a real
disposition and rerun. Do not edit a disposition to make it pass without a mitigation
you have read. If a finding was dropped by the validator, its facts become uncovered
again; fix the finding or clear the facts with a genuine mitigation.
Omit `--dispositions` when nothing was cleared. In `diff` mode the inventory only
holds changed files, so the gate checks only those.

### Phase 8: Onboard each module that has a finding

Findings are stored only when a CodeRepository chaos service matches the repo URL and
module. For each module that still has a valid finding, reuse or create that pair.
Do not ask which service to use, and do not link a runtime discovered service.

Match the inventory `repoURL` and the module path. One custom service and one
   chaos service cover every branch of that module. A different branch is a new
   scan of the same service, not a new service. Do not put the branch in the
   name, the identity, or the create body, and do not update an existing service
   to store the current branch.

Compare repository URLs after normalizing both sides: lowercase, drop the scheme
(`https://`, `http://`, `ssh://`, `git://`), userinfo, a trailing slash, a
`.git` suffix, and a local broker prefix `127.0.0.1:<port>/proxy/` or
`localhost:<port>/proxy/`, then turn `:` into `/`.
`github.com/acme/payments` matches `https://github.com/acme/payments.git` and
`http://127.0.0.1:16036/proxy/github.com/acme/payments.git`. Use the inventory
`repo.repoURL`. Never send the raw `origin` URL, and never send a URL whose
host is `127.0.0.1` or `localhost`. An empty module and `"."` are the same
module. Ignore any `branch` already stored on a custom service.

1. `harness_list(resource_type="custom_service", filters={type: "CodeRepository"})`.
   When a list item has no `repoURL`, `harness_get` it before treating it as a
   non-match. Reuse the service whose normalized `repoURL` and module match, even when its
   branch differs from `HEAD` or its identity contains a branch name. When more
   than one matches, reuse the one whose identity equals that module's
   `serviceIdentity`; otherwise reuse the oldest. Do not create another.
   Create only when none match:
   `harness_create(resource_type="custom_service", confirm=true)` with
   `type=CodeRepository`, `repo_url` set to the inventory `repoURL`, `module`
   set to the inventory path, `tags=["code-scan"]`, `name` set to the module's
   `serviceName`, and `identity` set to the module's `serviceIdentity`.
   A repository whose inventory has one module uses the repository name with
   no `root` suffix. `root` is only for the `.` module of a repository that
   has more than one module. Keep the returned `id`.
   Do not send `branch`. If a create fails because the identity is too long,
   shorten the slug from the end and say so. A duplicate identity means this
   service already exists: look it up and reuse it.
2. `harness_list(resource_type="chaos_service")`. Reuse the service whose
   `externalServiceId` is the custom service id from step 1, on every branch.
   Otherwise
   `harness_create(resource_type="chaos_service", confirm=true)` with the same
   identity and name, `agent_id=custom-discovery-agent`, `external_service_id` set
   to the custom service **id** (not the slug), `tags=["code-scan"]`, and `probes=[]`.
   Omit `environment_id`, `infrastructure_id`, `infrastructure_type`, and
   `linked_discovered_service`.
3. Remember `MODULE=<chaos service identity>` for `--link`.

Create every missing custom service in one batch, then every missing chaos service
in one batch.

If a create times out or returns no success body, list that resource by identity
before creating it again. Reuse it when the list shows it. If a create fails
after that, leave that module's findings out of the submit and record the error.
Continue with the other modules. A duplicate identity means the service already exists:
look it up and reuse it.

### Phase 9: Create the scan and submit

```bash
SKILL_DIR="<directory containing this file>"; TMP="/tmp/chaos-scan"; mkdir -p "$TMP" && python3 "$SKILL_DIR/scripts/build_payload.py" scan --inventory "$TMP/inventory.json" \
  --context "$TMP/preflight.json" \
  [--link services/api=payments-api ...] --out "$TMP/scan.json" && python3 "$SKILL_DIR/scripts/build_payload.py" findings --findings "$TMP/valid.json" \
  --context "$TMP/preflight.json" --out "$TMP/findings.json"
```

Pass every remembered module as `--link MODULE=CHAOS_SERVICE_IDENTITY`. Omit a module
that has no chaos service; its findings are not stored. Pass only `--context`
`$TMP/preflight.json`. That file sets `CodeRepository` or `CIRiskScan`, and a
pull request scan includes `baseSHA`. The scan command prints `identity=`. Use
that value. The findings command prints `findings=<count>`.
The submit body is the JSON object in `findings.json`. Pass that object.
A string, including a file reference, is rejected because `submit_findings`
requires a record. `harness_create` and `harness_update` take the scan object
the same way. For an `unchanged` run, write `{"valid":[]}` and pass it to the
findings command so the body is an empty findings list with this `commitSHA`.

When `scanMode` is `diff`, validation kept no findings, and `preflight.scanIdentity`
is empty, stop before creating a scan. Do not call `harness_create` or
`submit_findings`, and do not post a comment. Say the previous scan identity and
commit, and that this diff added no findings. That scan stays the baseline.

When `scanMode` is `diff`, validation kept no findings, and `preflight.scanIdentity`
is set, update that scan and submit the empty findings list so the UI scan
completes. An `unchanged` run submits that empty list only when
`preflight.scanIdentity` is set.

When `preflight.scanType` is `CIRiskScan`, `scanIdentity` is empty. That is
expected: this pull request has no scan yet. Follow the empty-identity steps
below, including the stop when a diff has no findings. Do not call
`harness_update` and do not look for a QUEUED scan.

When `preflight.scanType` is `CodeRepository` and `scanIdentity` is set, that
UI scan already exists. Do not call `harness_create`.

1. `harness_update(resource_type="chaos_risk_scan", resource_id=<preflight.scanIdentity>, confirm=true, body=<scan.json>)`.
   The file is `status` `ANALYSING` plus `source`.
2. `harness_execute` `submit_findings` once on that same identity. The body is the findings object.
3. If inventory cannot run or submit fails, `harness_update` the same scan to
   `status` `ERRORED` and set `errorMessage` to the reason. Do not create a replacement scan.
   A failure that says the scan is not accepting findings means it already completed:
   do not set `ERRORED` and do not create another. Say so and stop.

When `preflight.scanIdentity` is empty (`CIRiskScan`, or a code scan from Cursor
or another external agent), and the mode is `full` or validation kept findings:

1. `harness_create(resource_type="chaos_risk_scan", confirm=true, body=<scan.json>)`.
2. `harness_execute(resource_type="chaos_risk_scan", action="submit_findings", resource_id=<printed identity>, body=<the findings object>)`.
   Submit once. Do not wait for a review.
3. If the response lists per-finding `errors`, report them. If the call fails with
   "not accepting findings", the scan was already completed; create a new scan.

Run `pr_comment.py` only when `preflight.scanType` is `CIRiskScan`, after findings
are submitted. `harness_get` the scan first and pass `--score` with
`riskSummary.score`. Posting before that get leaves the score as not available.
The script uses the same comment body for GitHub, GitLab, and Bitbucket Cloud.
The first run posts one comment. A later push to the same pull request updates
the comment carrying `<!-- harness-ci-risk-scan -->` (`comment updated`).
A code scan does not post a comment. Harness Code scans complete without a PR
comment. A comment failure does not undo the scan.

| Provider | Authentication |
|---|---|
| GitHub | `GITHUB_TOKEN`, `GH_TOKEN`, or `DRONE_NETRC_PASSWORD`. An `hbroker-` placeholder uses the local GitHub broker |
| GitLab | `GITLAB_TOKEN`, `GL_TOKEN`, or `DRONE_NETRC_PASSWORD`. An `hbroker-` placeholder uses the local GitLab broker. Self-managed hosts need `DRONE_REPO_SCM=GitLab` |
| Bitbucket Cloud | `BITBUCKET_TOKEN` or `DRONE_NETRC_PASSWORD`. An `hbroker-` `BITBUCKET_TOKEN` uses the local broker. Add `BITBUCKET_USERNAME` or `DRONE_NETRC_USERNAME` for Basic API-token auth. `BITBUCKET_API_URL` must be `https://api.bitbucket.org` so the broker allowlists that host |

Do not call provider APIs yourself. The `hbroker-` placeholder is sent to the local broker for GitHub, GitLab, and `BITBUCKET_TOKEN`.
If the script prints `comment not posted` or `comment skipped`, say that in the
summary and continue.

```bash
SKILL_DIR="<directory containing this file>"; TMP="/tmp/chaos-scan"; REPO="<preflight repo>"; mkdir -p "$TMP" && python3 "$SKILL_DIR/scripts/pr_comment.py" --repo "$REPO" --pr "<preflight pullRequestNumber>" \
  --scan "$TMP/scan.json" --findings "$TMP/findings.json" \
  --rules "$TMP/rules.json" --coverage "$TMP/coverage.json" \
  --score "<riskSummary.score>"
```

### Phase 10: Summarise

Report the scan identity, scan type, mode (`full`, `diff` from `<baseCommit>`, or
`unchanged`), score, findings saved, and the coverage line (actionable, covered,
cleared) with each cleared fact's reason. The score is `riskSummary.score` from
`harness_get` of this scan after submit. `report.status` `FAILED` means the PDF
was not rendered. It does not remove the findings. Name services or rules created, modules
left out, and dropped findings with the reason. Do not repeat each finding's
remediation. That text is on the finding and, for a pull request, in the comment.
A risk becomes **Confirmed** when an experiment probe for that rule fails. Hand off
to `chaos-experiment` for that experiment.

End with this offer, naming each code-repository chaos service from this run.
Do not list agents, services, or probes, and do not call update:

> You can attach the code-repository chaos service `<identity>` to a discovered
> service so Harness can recommend experiments for these risks. Say if you want
> to do that.

### Attach a discovered service (only when the user asks)

This is a separate turn. Wait until the user asks to attach. Then ask, and do
not update until they have answered:

1. Which code-repository chaos service, when this run produced more than one.
2. Which workload. List `discovered_agent` (skip `custom-discovery-agent`),
   ask them to pick an agent, then list `discovered_service` for that agent and
   its `environmentIdentifier` with `compact: false`. The environment is required;
   an empty environment looks the agent up as missing.
   Offer only records whose `identity` is `namespace:kind:name` and whose kind is
   `Deployment`, `DaemonSet`, or `StatefulSet` (for example `hce:Deployment:frontend`).
   Show that identity, not just the name. A Kubernetes Service such as
   `hce:Service:nginx` cannot be an experiment target. When the user names a
   service ("nginx"), link the workload of that name (`hce:Deployment:nginx`,
   then StatefulSet, then DaemonSet). If the name match is only a Service, read
   `spec.kubernetes.workloads` on that record and link the discovered service
   whose identity is that workload's `namespace:kind:name`. If no such workload
   exists, say so and do not link the Service. Keep the agent's identity, its
   environment, and the workload record's `id`.
3. Which probes to associate. Ask whether to add any. If they do, list
   `chaos_probe` and have them fill each required input. If they do not, keep
   the probes already on the service.

Then `harness_get` the chaos service and `harness_update` it with `confirm: true`.
The update replaces the record, so resend `name`, `description`, `tags`,
`external_service_id`, and `agent_id` (`custom-discovery-agent`) from the get.
`agent_id` stays `custom-discovery-agent`. Also send the discovered service's
infrastructure the same way a chaos service is created for that service: for a
Kubernetes discovery agent, `environment_id` is the agent's `environmentIdentifier`,
`infrastructure_id` is the agent's identity (bare, not environment-prefixed), and
`infrastructure_type` is `KubernetesV2`. Send `probes` as the full set (the
existing ones, plus any they just chose). Send

```json
"environment_id": "<agent environment>",
"infrastructure_id": "<agent identity>",
"infrastructure_type": "KubernetesV2",
"linked_discovered_service": { "agent_id": "<agent identity>", "environment_id": "<agent environment>", "external_id": "<discovered service id>" }
```

`external_id` is the workload record's id, not its name and not the Kubernetes
Service of the same name. After the update, `harness_get` the chaos service and
check `linkedDiscoveredService.identity`. It must be `namespace:Deployment:name`,
`namespace:DaemonSet:name`, or `namespace:StatefulSet:name`. If the kind is
`Service`, the wrong record was linked; find the workload and update again.
Report the chaos service identity, the workload identity, and the infrastructure
that were linked.

## Examples

- "Scan this repo for resilience risks we can test with chaos" — inventory, onboard, submit. No questions.
- "Scan this feature branch" — full inventory when this branch has no previous scan. Reuse the custom service and chaos service for each module. Findings for module `api` on `feature/retry-budget` land on the same `payments-api` service as `main`.
- "Scan again, nothing new committed" — the newest scan of this branch already has this `commitSHA`. Stop. Do not create a scan.
- "Scan again after new commits on the same branch" — reuse those services and pass `--since` the previous scan's `commitSHA`. Only changed files are read. A CI diff, or a code scan with no UI scan, does not create a scan when the diff has no findings. A UI code scan still updates the existing scan and submits, including an empty list.
- "Run a chaos code scan and link `services/api` to the `payments-api` service" — Phase 9 uses that link and still onboards any other module that has findings.
- "Why was my finding dropped?" — read `dropped` in `valid.json` and explain the reason.
- "Add a rule for retries without backoff" — rule authoring only, and this one waits for confirmation.
- "Create a chaos experiment for these risks" — hand off to `chaos-experiment`.
- "Attach this code-repository service to a discovered service" — the attach section only. Ask for a Deployment, DaemonSet, or StatefulSet and for probes, then update.

## Performance Notes

Follow this order. The Harness submit is a few seconds; the time is spent reading source.

1. Run `preflight.py` once, as the single command in Phase 1. Do not probe git or `DRONE_*` again.
2. Same commit and `scanIdentity` empty (a CI pull request, or a code scan with
   no UI scan): stop. Same commit and `scanIdentity` set (a UI code scan):
   inventory with `--since` that commit (`unchanged`), update that scan to
   ANALYSING, and submit an empty findings list. Do not read source files.
3. Different commit: pass `--since` that scan's `commitSHA`. Inventory reads only
   changed files. No previous scan of this type is a full inventory. Reuse the
   custom service and chaos service for each module. A CI diff, or a code scan
   with no UI scan, stops without creating a scan when the diff has no findings.
   A UI code scan with no findings still updates the existing scan and submits
   an empty list.
4. Read the `actionable` stderr lines. Do not pretty-print `inventory.json`.
   One read per cited file. On a `diff` scan, do not open a file the inventory did not cite.
5. List rules once. Save the trimmed `rules.json` from Phase 3, including `spec.dataSource`. `harness_get` a rule only when `spec.faults` is absent.
6. Create the missing custom services in one batch, then the chaos services in one
   batch. `build_payload.py` writes both JSON files. Submit findings once. Do not print them.

`validate_evidence.py` reads each file once at the commit via `git show`. A scan that
misses a risk the previous scan of that branch found erodes trust as much as a false
positive. Precision comes from verifying each fact and citing the mitigation, not from
dropping facts you did not check. `coverage.py` enforces this. At most 8 findings per
module and 100 per scan; the validator enforces both.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `coverage.py` exits 1 with `uncovered` facts | Open each fact's file. Report it, or add a disposition that cites a real mitigation line. "Low impact" and "not verified" are not allowed |
| Custom service exists for the same repo URL and module on another branch | Reuse that custom service and its chaos service. Do not create one for this branch. Branch and commit are stored on the scan |
| `coverage.py` reports a bad disposition | The `reason` must be from the allowed list and `mitigation` must be an existing file and line at `HEAD` |
| Baseline scan listed but `harness_get` returns 404 | It was deleted. Run a full scan and note that no baseline existed |
| `not a git work tree` or `no git checkout with an origin remote` | `preflight.py` looks at `$HARNESS_WORKSPACE`, then a child directory that has an `origin` remote. Git Clone checks out to `/harness/<repo>`. When `preflight.json` has a `scanIdentity`, update that scan to `ERRORED` with `errorMessage` and stop. An empty `scanIdentity` stops with no update |
| Preflight exits 1 (`DRONE_TARGET_BRANCH` missing, fetch failed, merge-base failed) | Read `error` in `preflight.json`. A UI code scan (`scanIdentity` set) is updated to `ERRORED`. A CI run, or a code scan with no UI scan (`scanIdentity` empty), stops. Do not inventory and do not post a comment |
| `baseSHA is required` or merge-base failed | Do not create the scan. `preflight.json` has `error`. Mark a UI code scan `ERRORED` and stop. A CI run, or a Cursor or external code scan, has no scan to update |
| `must be an array of strings` | `evidence`, `remediation`, and `resilienceTestingRec` are JSON arrays. Patch the draft. Do not read the validator |
| Baseline commit is not an ancestor of HEAD | Inventory falls back to a full scan. This happens after a rebase or on a branch with no previous scan |
| `the repository has no origin remote` | Add an `origin` remote; risks are keyed by repo URL |
| Stored repo URL starts with `127.0.0.1/proxy/` | Use inventory `repo.repoURL`. The git broker prefix is not the repository |
| Service identity ends in `-root` on a single-module repo | Use the module's `serviceIdentity`. `root` is only for the `.` module of a monorepo |
| Pull request has no scan comment | Check the provider credentials in Phase 9. GitHub and GitLab send an `hbroker-` placeholder to the in-container broker. Bitbucket does so for `BITBUCKET_TOKEN`. The broker allowlists a host only when a URL env names it (`GITHUB_API_URL`, `GITLAB_API_URL`, or `BITBUCKET_API_URL`). Harness Code comments are not supported and are skipped. A later run updates the comment containing `<!-- harness-ci-risk-scan -->`. A comment failure does not change the scan, and a code scan does not post a comment |
| `snippet does not match the file` | Copy the snippet from the file at `HEAD`; check the line range covers it |
| `names none of the rule faults` | Mention one of the rule's `spec.faults` in `resilienceTestingRec` |
| `rule ... is not in the fetched rule list` | Re-fetch rules after creating one in Phase 5 |
| `rule ... is not included in the passive risk scan` | The custom rule has `spec.includeInPassiveScan` false. Do not report it. A rule created in this scan sets the flag true |
| Rule create fails on identity | Identity must match `^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$` (no leading or trailing hyphen, at most 64 characters) and name a failure mode. The `code-` prefix is a convention, not required |
| Rule create fails on limit | An account allows 100 custom SourceCode rules; update an overlapping rule instead, resending its `description`, `tags`, `spec.dataSource` and `spec.includeInPassiveScan` from `harness_get` |
| Rule create returns 409 with `matches` | An existing rule covers the failure mode. During a scan use the usable match and do not resend with `confirmNewRule` |
| `invalid api key` or MCP not authenticated | Stop. Do not retry and do not ask for an org or project. The session has to be authenticated |
| `submit_findings` body rejected as a string | Pass the parsed findings object. A file path or file reference is not a record |
| `submit_findings` returns 409 | The scan is no longer accepting findings. When `scanIdentity` is set, say it already completed and do not mark it ERRORED. When it is empty, create a new scan |
| `chaosServiceIdentity` not found | List `chaos_service` and use an existing identity, or leave the module unlinked |
| Mapped service gets no experiment recommendation | The link is a Kubernetes Service (`namespace:Service:name`). Re-attach the Deployment, DaemonSet, or StatefulSet whose identity is `namespace:kind:name` |
