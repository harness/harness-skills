---
name: migrate-policy-rego-v1
description: >-
  Migrate existing Harness OPA policies from Rego v0 to Rego v1 via MCP. Inventories the v0 patterns
  in a policy, converts the source without changing its meaning, checks parity with an optional dry run
  against recent evaluations, and saves it as v1, with a fallback for accounts where Rego v1 is not
  enabled. Use when asked to migrate, convert, or upgrade a policy to Rego v1, modernize Rego syntax,
  migrate all v0 policies in a project, or check whether a policy still behaves the same after conversion.
  Do NOT use for writing a new policy - use create-policy instead. Trigger phrases: migrate policy,
  rego v1 migration, convert rego, upgrade policy to v1, v0 to v1 rego, import rego.v1, deny contains.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: Convert existing OPA policies from Rego v0 to v1 with a dry-run parity check
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2)
---

# Migrate Policy to Rego v1

Convert a saved Harness OPA policy from Rego v0 to Rego v1, prove it behaves the same, and save it as v1. The conversion is syntax only: the policy must deny and warn on exactly the same inputs as before.

## Instructions

### Step 1: Establish Scope and Fetch the Policy

Establish account, org, and project scope first (see [scope-establishment.md](../../../references/scope-establishment.md)). Then fetch the policy:

```
Call MCP tool: harness_get
Parameters:
  resource_type: "policy"
  resource_id: "<policy_identifier>"
  org_id: "<organization>"
  project_id: "<project>"
```

Read `rego`, `rego_version`, and, for a remote policy, its Git fields (connector, repo, file path, branch).

- `rego_version` is `v1`: stop. The policy is already v1. Tell the user.
- Stored `v0` (or missing) and the source already has `import rego.v1` on the line after `package`: no conversion is needed. Offer to re-save the unchanged source with `rego_version: "v1"` (Step 6).
- Otherwise continue.

Work out the entity type the policy evaluates (pipeline, featureFlag, connector, and so on). The dry run needs it. Use the policy sets that reference the policy, or the `package` line (`package pipeline` means pipeline). Ask the user if it is still unclear.

### Step 2: Inventory the v0 Patterns

Scan the source and list every pattern that must change, with line numbers. Show the list to the user before converting.

| Pattern | Example | v1 form |
|---------|---------|---------|
| deny or warn partial set | `deny[msg] {` | `deny contains msg if {` |
| other partial set rule | `all_stages[stage] {` | `all_stages contains stage if {` |
| partial object rule | `env_by_stage[name] = id {` | `env_by_stage[name] := id if {` |
| rule or function without `if` | `is_exempt {`, `f(x) {` | `is_exempt if {`, `f(x) if {` |
| `else` branch | `} else = "dev" {` | `} else := "dev" if {` |
| `future.keywords` import | `import future.keywords.in` | removed |
| helper named `contains` | `contains(arr, elem) {` | `list_contains(arr, elem) if {` |
| deprecated builtin | `re_match`, `any`, `all`, `set_diff`, `net.cidr_overlap`, `cast_*` | see the playbook table |
| `input` or `data` shadowing | a rule or variable named `input` | rename |
| `=` in rule heads and constants | `allowed = ["a"]` | `allowed := ["a"]` |

Also call out anything that needs a decision, such as an existing bug in the logic. Keep the bug unless the user asks for a fix; a migration must not change behavior silently.

### Step 3: Convert

Apply the numbered procedure in [rego-v1-conversion.md](../../../references/rego-v1-conversion.md) in order, then run its "Check the Result" list. [migration-examples.md](references/migration-examples.md) shows each pattern in real policy-mgmt before and after pairs.

Rules for the conversion:

- Keep the `package` line, rule names, messages, comments, and logic.
- Put `import rego.v1` on the line after `package`, exactly once.
- A helper named `contains` is renamed in its definition and at every call. Calls to the string builtin `contains(string, substring)` stay.
- Do not restyle the policy (for example, replacing `xs[_]` with `some x in xs`) unless the user asks. Smaller diffs are easier to review.

### Step 4: Check Parity with a Dry Run (Optional)

A dry run evaluates Rego against recent real evaluation inputs for an entity type, without saving. Run it twice with the same `type`, `action`, and entity filters, and with `identifier` set so the stored policy's permissions and defaults apply. Setting `identifier` needs edit permission on the policy.

Original, with `rego_version` omitted so the stored v0 version is used:

```
Call MCP tool: harness_execute
Parameters:
  resource_type: "policy"
  action: "dry_run"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<policy_identifier>"
    rego: "<original v0 source>"
    type: "<entity type>"
    action: "<onrun or onsave, optional>"
    entityOrgIdentifier: "<optional>"
    entityProjectIdentifier: "<optional>"
```

Converted, with `rego_version: "v1"`:

```
Call MCP tool: harness_execute
Parameters:
  resource_type: "policy"
  action: "dry_run"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<policy_identifier>"
    rego: "<converted v1 source>"
    type: "<entity type>"
    rego_version: "v1"
    action: "<same as the first run>"
    entityOrgIdentifier: "<same as the first run>"
    entityProjectIdentifier: "<same as the first run>"
```

If the converted run returns `rego_version v1 is not enabled for this account`, run it again with `rego_version` omitted. The `import rego.v1` line makes the v0 parser read v1 syntax, so the result is the same.

Compare the two responses:

1. Match results by `source_evaluation_id`, falling back to `entity`. Compare only entities present in both runs; a new evaluation can arrive between the calls.
2. For each match, `status` (`pass`, `fail`, `error`) must be the same, and `deny_messages` must contain the same messages (order does not matter).
3. Any difference is a semantic change. Find the conversion step that caused it and fix it, or explain it to the user, before saving.
4. An `error` result only in the converted run is a conversion bug. An `error` in both runs is an existing problem; report it.

Report parity as: verified (N entities, all identical), differences found (list them), or not verified. If `summary.total` is 0, there were no recent evaluations; say parity was not verified. If `harness_execute` rejects `dry_run` (unknown action, or a read-only server), tell the user parity was not verified by a dry run and continue to review.

### Step 5: Review with the User

Show:

- The original and converted source side by side, or as a diff.
- The pattern inventory from Step 2.
- The parity result from Step 4.

Then ask for confirmation. Recommend updating in place; it keeps the identifier, so every policy set that references the policy picks up the change. Offer the alternative: create a v1 copy under a new identifier, then swap it into policy sets yourself and delete the original later.

For a remote (Git) policy, warn that the update commits to the Git file on the chosen branch. Ask for the branch and the commit message before saving. Use the Git fields that `harness_describe(resource_type="policy")` lists for updates.

### Step 6: Save

Update in place (default):

```
Call MCP tool: harness_update
Parameters:
  resource_type: "policy"
  resource_id: "<policy_identifier>"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    rego_version: "v1"
    rego: "<converted v1 source>"
```

Or create a v1 copy:

```
Call MCP tool: harness_create
Parameters:
  resource_type: "policy"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<policy_identifier>_v1"
    name: "<policy name> (v1)"
    rego_version: "v1"
    rego: "<converted v1 source>"
```

Apply the save rule:

1. Send `rego_version: "v1"`.
2. If, and only if, the API returns `rego_version v1 is not enabled for this account`, retry the same body with `rego_version` omitted. The policy is stored as v0 with v1 syntax: it is v1-ready and evaluates the same. Tell the user it was saved in v0 mode with v1-compatible syntax, and that re-saving with `rego_version: "v1"` completes the migration once Rego v1 is enabled for the account.
3. If the API returns `rego does not parse as v1`, fix the source and retry with `rego_version: "v1"`. Never fall back to v0 on a parse error.
4. Never send `rego_version: "v0"` together with `import rego.v1`.
5. If the session context already says whether Rego v1 is enabled, use it and skip the attempt that would fail.

Do not name the platform setting behind Rego v1. Say "Rego v1 is not enabled for this account".

### Step 7: Verify

`harness_get` the policy and report the stored `rego_version`. If you sent `"v1"` and it comes back `v0` or missing, say the version was not applied.

Policy sets that reference the policy keep working. v0 and v1 policies can be in the same policy set, so a partial migration is safe. If you created a copy, remind the user to swap it into each policy set and remove the original when ready.

### Batch Mode

Use when the user asks to migrate every v0 policy in a scope.

1. `harness_list` with `resource_type: "policy"` at the scope, paging through all results.
2. Keep policies whose `rego_version` is `v0` or missing. If the list does not return `rego_version`, `harness_get` each policy.
3. Show the candidates with a count and ask which to migrate. Recommend starting with a few low-risk policies.
4. Migrate one policy at a time through Steps 2 to 7, with a confirmation for each save.
5. After the first `rego_version v1 is not enabled for this account`, omit `rego_version` for the rest of the batch instead of repeating the failing call, and tell the user once.
6. Finish with a summary table: policy, result (v1, v0 with v1 syntax, skipped, failed), parity (verified, differences explained, not verified), and any follow-up.

## Examples

- "Migrate the require-approval policy to Rego v1" -- Fetch, inventory, convert, dry-run both versions, review, update in place
- "Convert this policy to v1 but keep the old one" -- Create a v1 copy under a new identifier
- "Migrate all v0 policies in the payments project" -- Batch mode with one confirmation per policy
- "Will my policy behave the same in v1?" -- Convert and run the dry-run parity check without saving
- "Why does my policy fail with rego does not parse as v1?" -- Inventory the v0 patterns and convert
- "Write a new v1 policy for connectors" -- Hand off to `/create-policy`

## Performance Notes

- Fetch the full policy before converting. Converting from a pasted fragment can miss helpers defined elsewhere in the file.
- The conversion is mechanical. Follow the playbook steps in order rather than rewriting the policy by hand.
- A dry run only covers recent evaluations. Parity on those inputs is strong evidence, not proof. Branches that recent inputs never reached are only checked by review.
- The fallback costs a second write call, and a second confirmation in clients that confirm writes, only on accounts without Rego v1.
- In batch mode, migrate and verify one policy before starting the next. Do not queue several writes before checking the first result.

## Troubleshooting

### Save Errors
- `rego_version v1 is not enabled for this account` — Retry the same body with `rego_version` omitted. It is stored as v0 with v1 syntax and evaluates the same. Tell the user.
- `rego does not parse as v1; use v1 syntax (if/contains) or import rego.v1, or switch to v0: ...` — A v0 pattern is left. Check the reported position against the Step 2 table, fix it, and retry with `rego_version: "v1"`.
- `rego_version v0 was requested but source declares import rego.v1; remove the import or select v1` — `"v0"` was sent with converted source. Send `rego_version: "v1"`, or omit it on the fallback path.
- `rego does not parse as v0: ...` — The account validates Rego on save and `rego_version` was omitted. Make sure `import rego.v1` is on the line after `package`; without it the v0 parser rejects v1 syntax.
- `contains keyword cannot be used for rule name` — A helper is still named `contains`. Rename it and every call to `list_contains`.
- `rules must not shadow input` (or `data`) — Rename the rule or variable.
- `deprecated built-in function calls in expression` — Replace the builtin using the playbook table.

### Dry Run Problems
- Unknown action or read-only server — Dry run is not available. Report parity as not verified and continue with review.
- Permission error with `identifier` set — The user needs edit permission on the policy. Retry without `identifier` and with `rego_version` set explicitly for both runs, or skip the dry run.
- `summary.total` is 0 — No recent evaluations for that entity type and filter. Widen the org or project filter, or report parity as not verified.
- Results differ between the runs — Compare the differing entity's `deny_messages`. A missing message usually means a set rule was turned into a different kind of rule, or a helper call was renamed in one place but not another.

### Remote (Git) Policies
- The update commits to the Git file. Confirm the branch and commit message first.
- If the branch is protected, save to a new branch and let the user open a pull request.
