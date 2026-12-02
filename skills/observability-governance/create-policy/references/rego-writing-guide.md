# Harness OPA Rego Policy Writing Guide

## Workflow

1. **Identify the entity type** the policy targets. Ask the user if unclear.
2. **Identify the action** (onSave, onRun, onStep, etc.). Ask the user if unclear.
3. **Read the matching entity schema** from the reference files to understand the payload structure.
4. **Read relevant example policies** from the reference files to match the pattern.
5. **Decide the Rego version from the account's Rego v1 capability.** Not available or unknown (default): write v0, exactly as in the examples below, and do not send `rego_version`. Available: write v1 instead — see "v0 vs v1" below for the exact diff — and send `rego_version: "v1"`. `rego_version: "v1"` on a saved policy means v1 is available for the account. A stored v0 does not mean v1 is unavailable. Do not create a policy just to test for v1 support. This is controlled by an internal platform setting — do not name it to the user; describe only the v0/v1 behavior above.

## Entity Types and Valid Actions

| Entity Type | Package Name | Root Input Path | Valid Actions |
|---|---|---|---|
| pipeline | `pipeline` | `input.pipeline` | onrun, onsave, onstepstart |
| template | `template` | `input.template` | onsave |
| service | `service` | `input.serviceEntity` | onsave, onrun |
| environment | `environment` or `env` | `input.environmentEntity` | onsave, onrun |
| infrastructure | `infra` | `input.infrastructureEntity` | onsave, onrun |
| featureFlag | `fme_feature_flags` | `input.featureFlag` + `input.entityMetadata` | onsave |
| featureFlagDefinition | `fme_feature_flags` | `input.featureFlagDefinition` + `input.entityMetadata` | onsave |
| fmeEnvironment | `fme_environment` | `input.fmeEnvironment` + `input.entityMetadata` | onsave |
| fmeSegment | `fme_segment` | `input.fmeSegment` + `input.entityMetadata` | onsave |
| flag (legacy FF) | `flag` | `input.flag` | onsave |
| connector | `connector` | `input.entity` + `input.metadata` | onsave |
| secret | `secret` | `input.secret` + `input.metadata` | onsave |
| variable | `variable` | `input.variable` + `input.metadata` | onsave |
| override | `override` | `input.overrideEntity` | onsave |
| securityTests | `securityTests` | `input[i]` (array of outputs) | onstep |
| sbom | `sbom` | `input` (array of packages) | onstep |
| terraformPlan | `terraform_plan` | `input.planned_values`, `input.resource_changes` | afterTerraformPlan |
| terraformPlanCost | `terraform_plan_cost` | `input` (flat: cost fields, `input.Diff`, `input.metadata`, `input.iacmMetadata`) | afterTerraformPlan |
| terraformState | `terraform_state` | `input.resources`, `input.outputs`, `input.metadata`, `input.iacmMetadata` | afterTerraformPlan, afterTerraformApply |
| workspace | `workspace` | `input.workspace` | onsave |
| gitopsApplication | `gitopsApplication` | `input.gitopsApplication` | onsave, onsync |
| repository | `repository` | `input` (flat structure, no wrapper key) | onsave |
| serviceAccount | `serviceAccount` | `input.serviceAccount` + `input.metadata` | onsave |
| apiKey | `apiKey` | `input.apiKey` + `input.metadata` | onsave |
| token | `token` | `input.token` + `input.metadata` | onsave |
| dbSql | `db_sql` | `input.dbInstance`, `input.dbSchema`, `input.sqlStatements` | onsave |
| upstreamProxy | `firewall` | `input` (array of packages) | onEvaluation |

## Metadata Object

Every evaluation includes `input.metadata` (or `metadata` at root level) with:

```json
{
  "metadata": {
    "type": "pipeline",
    "action": "onrun",
    "timestamp": 1651585226,
    "principalIdentifier": "user-id",
    "principalType": "USER",
    "user": { "name": "...", "email": "...", "uuid": "..." },
    "userGroups": [{ "identifier": "...", "name": "...", "users": [...] }],
    "roleAssignmentMetadata": [{
      "roleIdentifier": "_account_admin",
      "roleName": "Account Admin",
      "resourceGroupIdentifier": "...",
      "resourceGroupName": "..."
    }],
    "projectMetadata": { "identifier": "...", "name": "...", "orgIdentifier": "..." }
  }
}
```

Use metadata for: user/role-based restrictions, time-based policies, action-aware behavior.

## Rego Writing Rules

### Structure
- Always declare `package <name>` as the first line. The package comes from the entity table above.
- Use `deny[msg]` for enforced rules (block the action). Use `warn[msg]` for advisory rules.
- Each `deny` rule should produce a human-readable `msg` via `sprintf` or direct string assignment.
- Prefer `msg := "direct string"` over `sprintf` when no interpolation is needed.

### v0 vs v1
All examples in this guide, and in the entity reference files, are v0 — write them as-is by default. Write v1 only when v1 is available for the account, by applying this same diff to any v0 example:

```rego
# v0 (default)
package pipeline

deny[msg] {
	input.pipeline.stages[_].stage.type == "Custom"
	msg := "Custom stages are not allowed"
}

# v1 (only when v1 is available for the account)
package pipeline

import rego.v1

deny contains msg if {
	input.pipeline.stages[_].stage.type == "Custom"
	msg := "Custom stages are not allowed"
}
```

The diff is always the same changes: add `import rego.v1` as the second line; `deny[msg] { ... }` becomes `deny contains msg if { ... }` (same for `warn`); any other rule gains `if` before its body (`helper(x) { ... }` → `helper(x) if { ... }`); a rule that collects into a set uses `contains` too (`all_stages[x] { ... }` → `all_stages contains x if { ... }`). Nothing else about the policy's logic changes. `if`, `contains`, `in`, and `every` are built into v1 — do not also `import future.keywords`. Send `rego_version: "v1"` with the Rego on create/update; omitting it saves as v0, and a v0 save containing `import rego.v1` is rejected. If the API returns `rego_version v1 is not enabled for this account`, the flag is off — rewrite in v0 and save again without `rego_version`.

**The one case the diff above does not cover:** a v0 helper literally named `contains(arr, elem) { ... }` (used for list membership, distinct from the unrelated string built-in `contains(string, search)`). `contains` is a reserved keyword in v1 — the rule cannot be named `contains` at all, adding `if` is not enough and is still invalid. Rename it to `list_contains` and add `if`, matching the real v0→v1 conversions already in `policy-mgmt/examples/` (e.g. `pipeline-required`, `pipeline-environment`, `tfplan-ec2`):

```rego
# v0
not contains(allowed_environments, env)
...
contains(arr, elem) { arr[_] = elem }

# v1
not list_contains(allowed_environments, env)
...
list_contains(arr, elem) if { arr[_] = elem }
```

For a literal inline list (not a reusable helper), use `in` directly instead of a helper at all: `stage.type in ["CI", "Security"]`.

v0 and v1 policies can sit in the same policy set. When editing a saved v0 policy and the user did not ask to upgrade, keep v0 syntax and omit `rego_version` (or send `"v0"`).

### Field Access
- Always use `input.` prefix to access the payload. Fields are accessed with dot notation: `input.pipeline.stages[i].stage.type`.
- Use `[_]` for wildcard iteration: `input.pipeline.stages[_].stage`.
- Use `[i]` when you need to reference the index elsewhere.
- Assign intermediate variables for readability: `stage = input.pipeline.stages[_].stage`.

### Pipeline Step Nesting (CRITICAL)

Pipeline steps can be nested arbitrarily deep. Each execution slot is exactly **one of**: `step`, `stepGroup`, `parallel`, or `insert`. Step groups contain their own `steps[]` array, so nesting is **recursive**.

**Always use `walk()` to find steps at any depth** — otherwise policies miss steps inside step groups, parallel blocks, or inserts:

```rego
deny[msg] {
  [_, step] = walk(input.pipeline)
  step.type == "HarnessApproval"
  step.spec.approvers.disallowPipelineExecutor != true
  msg := sprintf("approval step '%s' must set disallowPipelineExecutor", [step.name])
}
```

Similarly, stages can be sequential or parallel:

```rego
all_stages[stage] { stage := input.pipeline.stages[_].stage }
all_stages[stage] { stage := input.pipeline.stages[_].parallel[_].stage }
```

### Common Patterns

**Require a step type exists (walk-based):**
```rego
# v0
deny[msg] {
  stage := all_stages[_]
  stage.type == "Deployment"
  not stage_has_step_type(stage, "HarnessApproval")
  msg := sprintf("stage '%s' missing required step", [stage.name])
}
all_stages[stage] { stage := input.pipeline.stages[_].stage }
all_stages[stage] { stage := input.pipeline.stages[_].parallel[_].stage }
stage_has_step_type(stage, t) { [_, v] = walk(stage.spec.execution); v.type == t }

# v1 — only when v1 is available for the account (matches policy-mgmt/examples/pipeline-required)
import rego.v1

deny contains msg if {
  stage := all_stages[_]
  stage.type == "Deployment"
  not stage_has_step_type(stage, "HarnessApproval")
  msg := sprintf("stage '%s' missing required step", [stage.name])
}
all_stages contains stage if { stage := input.pipeline.stages[_].stage }
all_stages contains stage if { stage := input.pipeline.stages[_].parallel[_].stage }
stage_has_step_type(stage, t) if { [_, v] = walk(stage.spec.execution); v.type == t }
```

**Forbid a step type (walk-based):**
```rego
# v0
deny[msg] {
  stage := all_stages[_]
  stage.type == "Deployment"
  [_, step] = walk(stage.spec.execution)
  step.type == "ShellScript"
  msg := sprintf("stage '%s' has forbidden step '%s'", [stage.name, step.name])
}
all_stages[stage] { stage := input.pipeline.stages[_].stage }
all_stages[stage] { stage := input.pipeline.stages[_].parallel[_].stage }

# v1 — only when v1 is available for the account (matches policy-mgmt/examples/pipeline-forbidden)
import rego.v1

deny contains msg if {
  stage := all_stages[_]
  stage.type == "Deployment"
  [_, step] = walk(stage.spec.execution)
  step.type == "ShellScript"
  msg := sprintf("stage '%s' has forbidden step '%s'", [stage.name, step.name])
}
all_stages contains stage if { stage := input.pipeline.stages[_].stage }
all_stages contains stage if { stage := input.pipeline.stages[_].parallel[_].stage }
```

**Check membership in a list:**
```rego
# v0
allowed_environments = ["prod", "staging"]
deny[msg] {
  stage := all_stages[_]
  stage.type == "Deployment"
  env := stage.spec.infrastructure.environment.identifier
  not array_contains(allowed_environments, env)
  msg := sprintf("environment '%s' not allowed", [env])
}
array_contains(arr, elem) { arr[_] = elem }

# v1 — only when v1 is available for the account (matches policy-mgmt/examples/pipeline-environment).
# array_contains is already a safe name in v0; if the v0 source instead named the helper
# `contains(arr, elem)`, rename it to `list_contains` here too — `contains` cannot be a rule name in v1.
import rego.v1

allowed_environments = ["prod", "staging"]
deny contains msg if {
  stage := all_stages[_]
  stage.type == "Deployment"
  env := stage.spec.infrastructure.environment.identifier
  not array_contains(allowed_environments, env)
  msg := sprintf("environment '%s' not allowed", [env])
}
array_contains(arr, elem) if { arr[_] = elem }
```

**Role-based restriction:**
```rego
deny[msg] {
  some i
  input.metadata.roleAssignmentMetadata[i].roleIdentifier == "_project_viewer"
  msg := "viewers cannot perform this action"
}
```

**Pipeline exemption by org/project/pipeline:**
```rego
exempted_pipelines = [
  {"org": "default", "project": "prod", "pipeline": "emergency_deploy"},
]
is_pipeline_exempt {
  pipeline = input.pipeline
  orgs = [elem | some elem in exempted_pipelines; elem.org == pipeline.orgIdentifier]
  prjs = [elem | some elem in orgs; elem.project == pipeline.projectIdentifier]
  pipes = [elem.pipeline | some elem in prjs]
  array_contains(pipes, pipeline.identifier)
}
```

### Things to Avoid
- Do NOT use `not` to negate an expression with an unbounded variable (`_`). Instead, create a helper rule and negate that.
- Do NOT use `sprintf` when a plain string suffices.
- Do NOT use `allow` rules unless explicitly required (SBOM allow-lists are the exception). Harness OPA uses `deny` semantics.
- Do NOT import `future.keywords` in v0 unless using `if`, `in`, `every`, or `contains` keywords. In v1, don't import it at all — `import rego.v1` already enables those keywords, and a duplicate import is rejected.
- In v1, do NOT define a rule or function named `contains()` — it is a reserved keyword and the policy fails to parse regardless of `if`. Rename a reusable list-membership helper to `list_contains` (see "v0 vs v1" above). For a literal inline list, use `in` directly instead of a helper.
- In v1, do NOT name a rule, function, or local variable `input` or `data` — both are reserved and the policy fails to parse.
- Do NOT use deprecated OPA builtins: `any()`, `all()`, `re_match()`, `set_diff()`, `cast_*()`.

## Quality Checklist

Before returning a policy, verify:

- [ ] `package` declaration matches entity type convention
- [ ] All field paths exist in the entity's JSON schema
- [ ] Syntax matches the flag: v0 → `deny[msg] { ... }`, no `import rego.v1`, no `rego_version` sent. v1 → `import rego.v1`, `deny contains msg if { ... }`, `rego_version: "v1"` sent.
- [ ] `msg` is human-readable and includes relevant identifiers
- [ ] No unbounded `_` inside `not` expressions
- [ ] Helper functions like `array_contains()`/`contains()` are defined if used (v0); in v1 a `contains()` helper is renamed to `list_contains()` (never left as `contains`), and inline literal lists use `in` instead of a helper
- [ ] Policy handles edge cases (missing fields, empty arrays)
- [ ] **For pipeline step policies:** Uses `walk()` or covers all nesting levels (step groups, parallel blocks, insert nodes) — NOT just `steps[_].step`
- [ ] **For pipeline stage policies:** Handles both sequential (`stages[_].stage`) and parallel (`stages[_].parallel[_].stage`) stages
- [ ] **For pipeline step policies:** Consider whether rollback steps (`rollbackSteps[]`) should also be checked
