---
name: create-policy
description: >-
  Create OPA governance policies for Harness via MCP. Writes Rego v1 and saves it as v1, falling back to
  v0 storage with v1-compatible syntax when the account has not enabled Rego v1.
  Define policies that enforce compliance rules on pipelines, services, environments,
  feature flags, artifacts, code repositories, templates, SBOM, security tests, Terraform,
  GitOps, connectors, secrets, and more. Use when asked to create, write, fix, or explain
  an OPA policy, Rego rule, deny rule, governance policy, compliance rule, or
  policy-as-code for any Harness entity. Do NOT use for migrating existing v0 policies to v1 -
  use migrate-policy-rego-v1. Trigger phrases: create policy, OPA policy,
  governance policy, compliance rule, rego policy, rego v1, deny rule, enforce policy,
  security policy, supply chain governance.
metadata:
  author: Harness
  version: 1.2.0
  mcp-server: harness-mcp-v2
  summary: Create OPA policies in Rego v1, falling back to v0 storage when v1 is not enabled
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2)
---

# Create Policy

Create OPA governance policies for Harness via MCP. New policies are written in Rego v1 and saved as v1 whenever the account allows it.

## Instructions

### Step 1: Identify Policy Requirements

Establish scope first (see [scope-establishment.md](../../../references/scope-establishment.md)), then determine what the policy should enforce:
- What entity type is the policy targeting? (pipeline, service, environment, feature flag, etc.)
- What is the enforcement action (warn, deny)?
- What scope should the policy apply to?
- What action triggers the policy? (onrun, onsave, onstep, etc.)

### Step 2: Write the Policy in Rego v1

- Take the `package` name from the entity table in [the writing guide](references/rego-writing-guide.md).
- Put `import rego.v1` on the line after `package`.
- Write rules as `deny contains msg if { ... }` (or `warn contains msg if { ... }`). Every rule, function, and `else` body has `if`.
- Read the matching entity reference below for input paths and examples. All examples are v1.
- If the user pastes v0 Rego to reuse, convert it with [rego-v1-conversion.md](../../../references/rego-v1-conversion.md) before saving.

If the user wants to convert an existing saved v0 policy, stop and hand off to `/migrate-policy-rego-v1`.

### Step 3 (Optional): Dry Run Before Saving

A dry run evaluates the draft against recent real evaluation inputs for the entity type, without saving. Offer it when the policy could block real work, for example any `deny` on pipelines or connectors. Recommend it for deny rules on `onrun`.

```
Call MCP tool: harness_execute
Parameters:
  resource_type: "policy"
  action: "dry_run"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    rego: "<package line, import rego.v1, rules>"
    type: "<entity type, e.g. pipeline, featureFlag, connector>"
    rego_version: "v1"
    action: "<onrun or onsave, optional>"
    entityOrgIdentifier: "<optional: only entities from this org>"
    entityProjectIdentifier: "<optional: only entities from this project>"
```

The response has `summary` (`total`, `passed`, `failed`, `errors`) and `results`. Each result has `entity`, `status` (`pass`, `fail`, or `error`), `deny_messages`, `error`, `source` (`history` or `sample_payload`), and `source_evaluation_id`. Show the user which entities would be denied and with which messages. Treat `error` results as a bug in the draft, usually a bad input path or a runtime error, and fix them before saving.

- If the dry run returns `rego_version v1 is not enabled for this account`, run it again with `rego_version` omitted. The `import rego.v1` line keeps the v1 syntax.
- If `harness_execute` rejects `dry_run` (unknown action, or the server is read-only), tell the user the dry run is not available in this session and continue with save-time validation only.
- `total: 0` means there were no recent evaluations for that entity type. Say so; it is not a pass.

### Step 4: Save the Policy

Follow this rule on every create and update:

1. Write v1 syntax with `import rego.v1` on the line after `package`.
2. Save with `rego_version: "v1"`.
3. If, and only if, the API returns `rego_version v1 is not enabled for this account`, retry the same body with `rego_version` omitted. The policy is stored as v0 and evaluates the same, because `import rego.v1` opts the v0 parser into v1 syntax. Tell the user it was saved in v0 mode with v1-compatible syntax.
4. If the API returns `rego does not parse as v1`, fix the Rego and retry with `rego_version: "v1"`. Never fall back to v0 on a parse error.
5. Never send `rego_version: "v0"` together with `import rego.v1`.
6. After saving, `harness_get` the policy and report the stored `rego_version`.
7. If the session context already says whether Rego v1 is enabled for the account, use it and skip the attempt that would fail.

Do not name the platform setting behind Rego v1 to the user. Say "Rego v1 is not enabled for this account". The fallback costs a second write call, and a second confirmation in clients that confirm writes, but only on accounts without v1.

```
Call MCP tool: harness_create
Parameters:
  resource_type: "policy"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<policy_id>"
    name: "<policy name>"
    rego_version: "v1"
    rego: "<package line, import rego.v1, deny contains msg if>"
```

Fallback, only after `rego_version v1 is not enabled for this account`. Same body, without `rego_version`:

```
Call MCP tool: harness_create
Parameters:
  resource_type: "policy"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<policy_id>"
    name: "<policy name>"
    rego: "<the same v1 source, including import rego.v1>"
```

Then verify:

```
Call MCP tool: harness_get
Parameters:
  resource_type: "policy"
  resource_id: "<policy_id>"
  org_id: "<organization>"
  project_id: "<project>"
```

Report `rego_version` from the response. If you sent `"v1"` and it comes back `v0` or missing, tell the user the version was not applied, and do not report the policy as v1. OPA policies are managed under the `governance` toolset; `resource_type: "policy"` supports list, get, create, update, and delete.

### Step 5: Edit an Existing Policy

1. `harness_get` the policy first and read `rego` and `rego_version`.
2. Stored `v1`: keep v1 syntax and send `rego_version: "v1"` together with `rego` on `harness_update`.
3. Stored `v0` (or missing): keep the user's existing syntax and omit `rego_version`. Do not rewrite a v0 policy into v1 during an unrelated edit. The "Editing an Existing v0 Policy" section of the writing guide covers v0 syntax.
4. If the user asks to migrate the policy to v1, hand off to `/migrate-policy-rego-v1`.
5. For a remote (Git) policy, the update commits to the Git file. Ask for the branch and commit message before updating.

```
Call MCP tool: harness_update
Parameters:
  resource_type: "policy"
  resource_id: "<policy_id>"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    rego_version: "v1"
    rego: "<updated v1 source>"
```

### Step 6: Attach and Verify Results

A policy does nothing until it is in a `policy_set` with an enforcement action. v0 and v1 policies can share a set. For supply chain policies, check compliance status on artifacts or repositories:

```
Call MCP tool: harness_list
Parameters:
  resource_type: "scs_compliance_result"
  org_id: "<organization>"
  project_id: "<project>"
```

## Common Policy Patterns

### Require SBOM Generation

Enforce that all artifacts have an SBOM before deployment:

```rego
package harness.artifact

import rego.v1

deny contains msg if {
	not input.artifact.sbom
	msg := "Artifact must have an SBOM before deployment"
}
```

### Block Critical Vulnerabilities

Deny deployment of artifacts with critical CVEs:

```rego
package harness.artifact

import rego.v1

deny contains msg if {
	some vuln in input.artifact.vulnerabilities
	vuln.severity == "CRITICAL"
	msg := sprintf("Critical vulnerability %s found in artifact", [vuln.cve_id])
}
```

### Enforce Approved Base Images

Restrict container images to approved base images:

```rego
package harness.artifact

import rego.v1

approved_bases := {"alpine", "distroless", "ubuntu"}

deny contains msg if {
	not input.artifact.base_image in approved_bases
	msg := sprintf("Base image '%s' is not in the approved list", [input.artifact.base_image])
}
```

### Require Signed Artifacts

Enforce artifact signing before deployment:

```rego
package harness.artifact

import rego.v1

deny contains msg if {
	not input.artifact.signed
	msg := "Artifact must be signed before deployment"
}
```

## Related Resource Types

| Resource Type | Operations | Description |
|--------------|-----------|-------------|
| `policy` | list, get, create, update, delete; execute `dry_run` where the server supports it | OPA governance policies (governance toolset) |
| `policy_set` | list, get, create, update, delete | Group policies with enforcement actions |
| `policy_evaluation` | list, get | View policy evaluation results |
| `scs_compliance_result` | list | Check SCS policy compliance status |
| `artifact_security` | list, get | View artifact security posture |
| `code_repo_security` | list, get | View repository security posture |
| `scs_chain_of_custody` | get | Verify artifact provenance |

## Rego Policy Reference Files

For writing Rego policies for any Harness entity, consult these reference files:

- [Rego writing guide and rules](references/rego-writing-guide.md) — Entity types, package names, idiomatic Rego v1, quality checklist
- [Rego v0 to v1 conversion](../../../references/rego-v1-conversion.md) — Pattern table and procedure for converting v0 source
- [Pipeline policies and schema](references/entity-pipeline.md) — Pipeline input schema, step/stage nesting, walk patterns
- [Feature Flag / FME policies](references/entity-feature-flag.md) — Feature flag, definition, FME environment, segment schemas
- [Service, Environment, Infrastructure](references/entity-service-env-infra.md) — Service, env, infra schemas and examples
- [Security Tests policies](references/entity-security-tests.md) — Security test output schema, severity/coverage checks
- [SBOM policies](references/entity-sbom.md) — SBOM deny/allow list patterns with semver comparison
- [Terraform and Workspace](references/entity-terraform.md) — Terraform plan, cost, state, workspace schemas
- [GitOps Application](references/entity-gitops.md) — GitOps app schema, namespace/label/revision policies
- [Code Repository](references/entity-code-repository.md) — Code repo naming, visibility, branch policies
- [Variable policies](references/entity-variable.md) — Variable schema, role-based restrictions
- [Override policies](references/entity-override.md) — Override schema, config file and variable protection
- [Connector policies](references/entity-connector.md) — Connector schema, type/auth/naming restrictions
- [Secret policies](references/entity-secret.md) — Secret schema, naming/type/provider restrictions
- [Template policies](references/entity-template.md) — Template schema, approval/versioning/environment checks
- [Database DevOps policies](references/entity-database.md) — SQL statement governance, DDL restrictions, transaction limits
- [Upstream Firewall](references/entity-upstream-firewall.md) — Firewall package schema, CVE/license policies
- [Advanced patterns](references/advanced-patterns.md) — Exception handling, walk, scoped references, exemptions
- [Quality tests](references/quality-tests.md) — Hold-out prompts and scoring for generated policies

## Examples

- "Create a policy to block critical CVEs" -- Create OPA deny rule for critical severity
- "Enforce SBOM generation for all artifacts" -- Create policy requiring SBOM presence
- "Only allow approved base images" -- Create policy with allowed base image list
- "Require artifact signing before production" -- Create policy checking signature status
- "Require approval before production deployments" -- Pipeline policy with Approval stage check
- "Enforce disallowPipelineExecutor on approval steps" -- Pipeline walk-based step check
- "Block Terraform plans exceeding $100/month" -- Terraform plan cost policy
- "Require feature flag descriptions" -- FME feature flag onsave policy
- "Prevent GitOps deployments to kube-system" -- GitOps namespace restriction
- "Which recent pipelines would this policy deny?" -- Dry run the draft before saving
- "Check which artifacts violate our policies" -- List scs_compliance_result
- "Convert my existing v0 policy to v1" -- Hand off to `/migrate-policy-rego-v1`

## Performance Notes

- Write v1 by default. Save with `rego_version: "v1"` and fall back to omitting it only on `rego_version v1 is not enabled for this account`. Never name the underlying platform setting to the user.
- Validate Rego before submitting: `import rego.v1` once after `package`, `deny contains msg if`, `if` on every rule body, and a `msg` in every deny rule.
- Use the package name from the entity table in `references/rego-writing-guide.md` (artifact policies use `package harness.artifact`).
- Check every input path against the entity schema. A typo makes the rule silently never fire. A dry run catches this when the entity has recent evaluations.
- A dry run reads recent evaluations only. It does not prove the policy is correct for inputs that have not happened yet, so still test the logic against the expected input shapes.

## Troubleshooting

### Policy Not Enforcing
- Verify the policy was created successfully (list via `resource_type: "policy"`)
- Policies must be attached to a `policy_set` with an enforcement action (warn/deny) before they fire
- Check that the policy scope matches the target entities
- Use `policy_evaluation` or `scs_compliance_result` to verify the policy is being evaluated
- Check input paths: a misspelled path makes a deny rule produce nothing

### Save and Compile Errors
- `rego_version v1 is not enabled for this account` — Retry the same body with `rego_version` omitted. It is stored as v0 and runs the same. Tell the user it was saved in v0 mode with v1-compatible syntax.
- `rego does not parse as v1; use v1 syntax (if/contains) or import rego.v1, or switch to v0: ...` — The source has a syntax error. Read the position in the message, fix the Rego, and retry with `rego_version: "v1"`. Do not fall back to v0.
- `rego_version v0 was requested but source declares import rego.v1; remove the import or select v1` — `"v0"` was sent with v1 source. Send `rego_version: "v1"` instead. When editing a stored v0 policy whose source already has `import rego.v1`, omit `rego_version`.
- `rego does not parse as v0: ...` — The account validates Rego on save and the policy was sent without `rego_version`. If the source is v1 syntax, make sure `import rego.v1` is on the line after `package`. If it is v0 syntax, fix the error at the reported position.
- `contains keyword cannot be used for rule name` — A helper is named `contains`. Rename it to `list_contains` in the definition and every call, or use `in`.
- `rules must not shadow input` (or `data`) — Rename the rule, function, or variable.
- `deprecated built-in function calls in expression: re_match` (or `any`, `all`, `set_diff`, `cast_*`) — Replace the builtin; see the table in the writing guide.
- `var _ is unsafe` or `var x is unsafe` — A `not` contains an unbound variable. Move the iteration into a helper rule and negate the helper.
- `harness_get` shows `v0` after sending `"v1"` — The version was not applied. Tell the user and do not report the policy as v1.

### Dry Run Problems
- Unknown action or read-only server — The dry run is not available in this session. Say so and continue with save-time validation only.
- `rego_version v1 is not enabled for this account` — Retry the dry run with `rego_version` omitted.
- Results with `status: error` — The policy failed at runtime for that input. Inspect `error`, fix the Rego, and run again.

### Limitations
- Policies apply within the scope where they are created
- Attach policies to a `policy_set` to activate enforcement
