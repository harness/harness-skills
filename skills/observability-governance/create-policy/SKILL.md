---
name: create-policy
description: >-
  Create OPA governance policies for Harness via MCP. Write Rego v1 only when the account supports it, and Rego v0 otherwise.
  Define policies that enforce compliance rules on pipelines, services, environments,
  feature flags, artifacts, code repositories, templates, SBOM, security tests, Terraform,
  GitOps, connectors, secrets, and more. Use when asked to create, write, fix, or explain
  an OPA policy, Rego rule, deny rule, governance policy, compliance rule, or
  policy-as-code for any Harness entity. Trigger phrases: create policy, OPA policy,
  governance policy, compliance rule, rego policy, rego v1, deny rule, enforce policy,
  security policy, supply chain governance.
metadata:
  author: Harness
  version: 1.1.0
  mcp-server: harness-mcp-v2
  summary: Create OPA policies in Rego v1 or v0 based on the account flag
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2)
---

# Create Policy

Create OPA governance policies for Harness Software Supply Chain Assurance (SCS) via MCP.

## Instructions

### Step 1: Identify Policy Requirements

Determine what the policy should enforce:
- What entity type is the policy targeting? (pipeline, service, environment, feature flag, etc.)
- What is the enforcement action (warn, deny)?
- What scope should the policy apply to?
- What action triggers the policy? (onrun, onsave, onstep, etc.)

**Choose the Rego version from whether the account supports Rego v1 before writing.** This is an internal platform setting behind the Policy Editor's version toggle — there is no MCP call to read it, and it should never be named to the user; describe only the v0/v1 behavior below.

- v1 available: write Rego v1 and send `rego_version: "v1"`.
- v1 not available, or you cannot tell: write Rego v0. No `import rego.v1`. Use `deny[msg] { ... }`. Do not send `rego_version`.

How to tell, in order:

1. Use whatever signal is already in the session, account, or feature-flag context about v1 support — without naming the underlying setting to the user.
2. If you are editing a policy, `harness_get` it. `rego_version: "v1"` means v1 is available for the account. A stored `v0` does not mean v1 is unavailable, because v0 policies still exist on accounts with v1 available. Keep that policy on v0 unless the user asks to upgrade.
3. Do not create a policy just to test for v1 support. But if the user explicitly asks for v1, write v1 and try it. If a save returns `rego_version v1 is not enabled for this account` (the API's own message), v1 is not available and nothing was created. Rewrite the same policy in v0 and save it again without `rego_version`.

The entity examples in this skill are v0, the default. When the flag is on, translate them: add `import rego.v1`, write `deny contains msg if { ... }` instead of `deny[msg] { ... }`, and write `name contains x if { ... }` instead of `name[x] { ... }`. The exact diff and a worked example are in `references/rego-writing-guide.md`.

The Policy Editor's own "Ask AI" chat applies this same flag check server-side (policy-mgmt), so a policy you write here via MCP and one generated through that chat use the same version for the same account.

### Step 2: Create the Policy

Write the version chosen above. The package name comes from the entity table in the writing guide.

Flag on:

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

Flag off. Omit `rego_version`. Sending `"v1"` is rejected.

```
Call MCP tool: harness_create
Parameters:
  resource_type: "policy"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<policy_id>"
    name: "<policy name>"
    rego: "<package line and deny[msg] rules, no import rego.v1>"
```

On update (`harness_update`) when the flag is on, send `rego_version` together with `rego`. When the flag is off, omit `rego_version`.

After a v1 save, `harness_get` the policy and check that `rego_version` is `v1`. If it comes back as `v0` or is missing, the version was not applied: tell the user, and do not report the policy as v1. The API never infers v1 from the source, so a v1 policy saved without `rego_version` is stored as v0. OPA policies are managed under the `governance` toolset — `resource_type: "policy"` supports full CRUD (list, get, create, update, delete).

### Step 3: Verify Compliance Results

After a policy is created, check compliance status on artifacts or repositories:

```
Call MCP tool: harness_list
Parameters:
  resource_type: "scs_compliance_result"
  org_id: "<organization>"
  project_id: "<project>"
```

## Common Policy Patterns

These samples are v0, the default. Apply the "v0 vs v1" diff from `references/rego-writing-guide.md` when v1 is available for the account.

### Require SBOM Generation

Enforce that all artifacts have an SBOM before deployment:

```rego
package harness.artifact

deny[msg] {
  not input.artifact.sbom
  msg := "Artifact must have an SBOM before deployment"
}
```

### Block Critical Vulnerabilities

Deny deployment of artifacts with critical CVEs:

```rego
package harness.artifact

deny[msg] {
  vuln := input.artifact.vulnerabilities[_]
  vuln.severity == "CRITICAL"
  msg := sprintf("Critical vulnerability %s found in artifact", [vuln.cve_id])
}
```

### Enforce Approved Base Images

Restrict container images to approved base images:

```rego
package harness.artifact

approved_bases := {"alpine", "distroless", "ubuntu"}

deny[msg] {
  not approved_bases[input.artifact.base_image]
  msg := sprintf("Base image '%s' is not in the approved list", [input.artifact.base_image])
}
```

### Require Signed Artifacts

Enforce artifact signing before deployment:

```rego
package harness.artifact

deny[msg] {
  not input.artifact.signed
  msg := "Artifact must be signed before deployment"
}
```

## Related Resource Types

| Resource Type | Operations | Description |
|--------------|-----------|-------------|
| `policy` | list, get, create, update, delete | OPA governance policies (governance toolset) |
| `policy_set` | list, get, create, update, delete | Group policies with enforcement actions |
| `policy_evaluation` | list, get | View policy evaluation results |
| `scs_compliance_result` | list | Check SCS policy compliance status |
| `artifact_security` | list, get | View artifact security posture |
| `code_repo_security` | list, get | View repository security posture |
| `scs_chain_of_custody` | get | Verify artifact provenance |

## Rego Policy Reference Files

For writing Rego policies for any Harness entity, consult these reference files:

- [Rego writing guide and rules](references/rego-writing-guide.md) — Entity types, package names, Rego patterns, quality checklist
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
- "Check which artifacts violate our policies" -- List scs_compliance_result

## Performance Notes

- Decide v1 or v0 from whether the account supports v1 before writing. Unknown means v0. Never name the underlying platform setting to the user.
- Validate Rego syntax before submitting. v1 needs `import rego.v1`. v0 must not have that import. Every deny rule needs a `msg`.
- Use the package name from the entity table in `references/rego-writing-guide.md` (artifact policies use `package harness.artifact`).
- Send `rego_version: "v1"` only when the flag is on and the Rego is v1. Omit it for v0.
- Test policy logic mentally against expected inputs before creating.

## Troubleshooting

### Policy Not Enforcing
- Verify the policy was created successfully (list via `resource_type: "policy"`)
- Policies must be attached to a `policy_set` with an enforcement action (warn/deny) before they fire
- Check that the policy scope matches the target artifacts/repositories
- Use `scs_compliance_result` or `policy_evaluation` to verify the policy is being evaluated

### Policy Syntax Errors
- Match the flag. Flag on: `deny contains msg if { ... }` and `import rego.v1`. Flag off: `deny[msg] { ... }` and no `import rego.v1`.
- The package name comes from the entity table in `references/rego-writing-guide.md` (artifact policies use `package harness.artifact`).
- Deny rules must return a `msg` string explaining the violation.
- `rego_version v1 is not enabled for this account` — the flag is off. Rewrite in v0 and save without `rego_version`.
- `rego does not parse as v1` — the flag is on, but the body is still v0 syntax. Use `if` and `contains`, and keep `import rego.v1`.
- `rego_version v0 was requested but source declares import rego.v1` — remove the import and use v0 syntax, or select v1 when the flag is on.
- `contains keyword cannot be used for rule name` — a helper is named `contains`. Rename it, or use `in` for membership.

### Limitations
- Policies apply within the project scope where they are created
- Attach policies to a `policy_set` to activate enforcement
