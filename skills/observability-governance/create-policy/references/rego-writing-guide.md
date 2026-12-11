# Harness OPA Rego Policy Writing Guide

## Workflow

1. **Identify the entity type** the policy targets. Ask the user if unclear.
2. **Identify the policy set type and action** from [policy-set-types.md](policy-set-types.md). Ask the user if unclear.
3. **Read the matching entity schema** from the reference files to understand the payload structure.
4. **Read relevant example policies** from the reference files to match the pattern. All examples are Rego v1.
5. **Write Rego v1** with `import rego.v1` on the line after `package`, and save it with `rego_version: "v1"`. SKILL.md has the save rule, including the fallback for accounts where Rego v1 is not enabled. The only time to write v0 syntax is a small edit to an existing v0 policy (see "Editing an Existing v0 Policy" below).

## Entity Types, Packages, and Root Paths

Policy set types and allowed actions are in [policy-set-types.md](policy-set-types.md). Take both from there; never guess. Package names below follow the official policy-mgmt examples; use them. Firewall and SBOM policies must also keep their fixed output rules.

| Policy set type | Package Name | Root Input Path |
|---|---|---|
| pipeline | `pipeline` | `input.pipeline` |
| template | `template` | `input.template` |
| service | `service` | `input.serviceEntity` |
| environment | `environment` | `input.environmentEntity` |
| infrastructure | `infra` | `input.infrastructureEntity` |
| featureFlag | `fme_feature_flags` | `input.featureFlag` + `input.entityMetadata` + `input.context` |
| featureFlagDefinition | `fme_feature_flag_definitions` | `input.featureFlagDefinition` + `input.entityMetadata` + `input.context` |
| fmeEnvironment | `fme_environments` | `input.fmeEnvironment` + `input.entityMetadata` + `input.context` |
| fmeSegment | `fme_segments` | `input.fmeSegment` + `input.entityMetadata` + `input.context` |
| fmeSegmentDefinition | `fme_segment_definitions` | `input.fmeSegmentDefinition` + `input.entityMetadata` + `input.context` |
| flag (legacy FF) | `feature_flags` | `input.flag` + `input.metadata` |
| connector | `connector` | `input.entity` + `input.metadata` |
| secret | `secret` | `input.secret` + `input.metadata` |
| variable | `variable` | `input.variable` + `input.metadata` |
| override | `override` | `input.overrideEntity` |
| securityTests | `securityTests` | `input[i]` (array of outputs) |
| sbom | `sbom` | `input` (array of packages); outputs `deny_list_violations` and `allow_list_violations` |
| terraformPlan | `terraform_plan` | `input.planned_values`, `input.resource_changes` |
| terraformPlanCost | `terraform_plan_cost` | `input` (flat: cost fields, `input.Diff`, `input.metadata`) |
| terraformState | `terraform_state` | `input.resources`, `input.outputs` |
| workspace | `workspaces` | `input.workspace` |
| gitopsApplication | `gitopsApplication` | `input.gitopsApplication` + `input.metadata` |
| repository | `repository` | `input` (flat structure, no wrapper key; no policy-mgmt sample) |
| custom (DB DevOps) | `db_sql` | `input.dbInstance`, `input.dbSchema`, `input.sqlStatements` |
| upstreamProxy | `upstreamFirewall` | `input` (array of packages); `deny` built from `violations` |

Other types (activity, release, arVersion, idpEntity, and more) are covered in [policy-set-types.md](policy-set-types.md).

## Metadata Object

Many entity types include `input.metadata` (check the entity reference). When present it has:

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
- Put `import rego.v1` on the line after `package`. Do not add `import future.keywords` lines.
- Use `deny contains msg if { ... }` for enforced rules (block the action). Use `warn contains msg if { ... }` for advisory rules.
- Each `deny` rule should produce a human-readable `msg` via `sprintf` or direct string assignment.
- Prefer `msg := "direct string"` over `sprintf` when no interpolation is needed.
- Every rule, function, and `else` body has `if`. `every` bodies do not.

```rego
package pipeline

import rego.v1

deny contains msg if {
	input.pipeline.stages[_].stage.type == "Custom"
	msg := "Custom stages are not allowed"
}
```

### Field Access
- Always use `input.` prefix to access the payload. Fields are accessed with dot notation: `input.pipeline.stages[i].stage.type`.
- Use `[_]` for wildcard iteration, or `some x in xs` when you want a named element: `some s in input.pipeline.stages`.
- Use `[i]` or `some i, x in xs` when you need to reference the index elsewhere.
- Assign intermediate variables for readability: `stage := input.pipeline.stages[_].stage`.

### Pipeline Step Nesting (CRITICAL)

Pipeline steps can be nested arbitrarily deep. Each execution slot is exactly **one of**: `step`, `stepGroup`, `parallel`, or `insert`. Step groups contain their own `steps[]` array, so nesting is **recursive**.

**Always use `walk()` to find steps at any depth** — otherwise policies miss steps inside step groups, parallel blocks, or inserts:

```rego
deny contains msg if {
	[_, step] := walk(input.pipeline)
	step.type == "HarnessApproval"
	step.spec.approvers.disallowPipelineExecutor != true
	msg := sprintf("approval step '%s' must set disallowPipelineExecutor", [step.name])
}
```

Similarly, stages can be sequential or parallel:

```rego
all_stages contains stage if { stage := input.pipeline.stages[_].stage }
all_stages contains stage if { stage := input.pipeline.stages[_].parallel[_].stage }
```

### Common Patterns

**Require a step type exists (walk-based):**
```rego
package pipeline

import rego.v1

deny contains msg if {
	some stage in all_stages
	stage.type == "Deployment"
	not stage_has_step_type(stage, "HarnessApproval")
	msg := sprintf("stage '%s' missing required step", [stage.name])
}

all_stages contains stage if { stage := input.pipeline.stages[_].stage }
all_stages contains stage if { stage := input.pipeline.stages[_].parallel[_].stage }

stage_has_step_type(stage, t) if {
	[_, v] := walk(stage.spec.execution)
	v.type == t
}
```

**Forbid a step type (walk-based):**
```rego
package pipeline

import rego.v1

deny contains msg if {
	some stage in all_stages
	stage.type == "Deployment"
	[_, step] := walk(stage.spec.execution)
	step.type == "ShellScript"
	msg := sprintf("stage '%s' has forbidden step '%s'", [stage.name, step.name])
}

all_stages contains stage if { stage := input.pipeline.stages[_].stage }
all_stages contains stage if { stage := input.pipeline.stages[_].parallel[_].stage }
```

**Check membership in a list:**
```rego
package pipeline

import rego.v1

allowed_environments := {"prod", "staging"}

deny contains msg if {
	some stage in all_stages
	stage.type == "Deployment"
	env := stage.spec.infrastructure.environment.identifier
	not env in allowed_environments
	msg := sprintf("environment '%s' not allowed", [env])
}

all_stages contains stage if { stage := input.pipeline.stages[_].stage }
all_stages contains stage if { stage := input.pipeline.stages[_].parallel[_].stage }
```

**Role-based restriction:**
```rego
deny contains msg if {
	some role in input.metadata.roleAssignmentMetadata
	role.roleIdentifier == "_project_viewer"
	msg := "viewers cannot perform this action"
}
```

**Pipeline exemption by org/project/pipeline:**
```rego
exempted_pipelines := [{"org": "default", "project": "prod", "pipeline": "emergency_deploy"}]

is_pipeline_exempt if {
	some e in exempted_pipelines
	e.org == input.pipeline.orgIdentifier
	e.project == input.pipeline.projectIdentifier
	e.pipeline == input.pipeline.identifier
}
```

## Idiomatic Rego v1

The patterns below are what a well-written Harness v1 policy looks like. They follow the policy-mgmt example policies.

### deny and warn are partial sets

`deny` and `warn` collect messages. Each `deny contains msg if { ... }` rule adds zero or more messages. Several rules with the same name add to the same set, so write one rule per violation instead of one large rule with branches.

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
	count(input.entityMetadata.owners) == 0
	msg := sprintf("FME Feature Flag '%s' must have at least one owner", [input.featureFlag.name])
}

deny contains msg if {
	some owner in input.entityMetadata.owners
	owner.ownerType == "user"
	owner_name := object.get(owner, "ownerName", owner.ownerId)
	msg := sprintf("FME Feature Flag '%s' has an individual user owner '%s'", [input.featureFlag.name, owner_name])
}
```

### Messages

- Name the entity and the offending value: `sprintf("deployment stage '%s' cannot be deployed to environment '%s'", [stage.name, env])`.
- Use `%s` for strings and `%v` for numbers, arrays, and objects.
- A message must be defined in every rule. If a value in `sprintf` is undefined, the whole rule is undefined and no message is produced.

### Iteration with some

`some x in xs` iterates over array elements, set members, or object values. `some i, x in xs` also binds the index or key. Both read better than `xs[_]` and make the variable's scope explicit.

```rego
deny contains msg if {
	some i, stage in input.pipeline.stages
	stage.stage.type == "Deployment"
	not stages_with_approval[i]
	msg := sprintf("deployment stage '%s' does not have a HarnessApproval step", [stage.stage.name])
}

stages_with_approval contains i if {
	input.pipeline.stages[i].stage.spec.execution.steps[_].step.type == "HarnessApproval"
}
```

### every

`every x in xs { ... }` is true when the body holds for every element, and also when `xs` is empty. It takes no `if`. Use it for "all of" rules instead of a negated helper.

```rego
deny contains msg if {
	every stage in input.pipeline.stages {
		stage.stage.type != "Deployment"
	}
	msg := "The pipeline must include at least one 'Deployment' stage."
}
```

### Helper rules and functions

Helpers carry `if` like any other rule. A function with several definitions is true when any definition matches.

```rego
has_approval(stage) if {
	[_, step] := walk(stage.spec.execution)
	step.type == "HarnessApproval"
}

is_production(stage) if stage.spec.environment.type == "Production"
```

### else

`else` picks the first matching branch, top to bottom. Each branch with a body needs `if`; the final fallback has none.

```rego
tier(name) := "prod" if {
	startswith(name, "prod-")
} else := "staging" if {
	startswith(name, "stg-")
} else := "dev"
```

### default

`default` gives a rule a value when no definition matches. Use it so later comparisons never see an undefined value.

```rego
default max_cost := 100

max_cost := 500 if input.metadata.projectMetadata.identifier == "platform"
```

### Partial object rules

Use `obj[key] := value if { ... }` to build a lookup table. Do not write it with `contains`; that makes a set and changes the meaning.

```rego
stage_env[name] := env if {
	some s in input.pipeline.stages
	name := s.stage.name
	env := s.stage.spec.environment.environmentRef
}
```

### Missing fields and safe navigation

A reference to a field that does not exist is undefined, not `null` or `false`. A rule body stops at the first undefined expression, so the rule produces nothing. For a "must not" rule this means a typo in an input path makes the rule never fire, and the policy silently passes everything.

- Check every path against the entity schema in the reference files. `input.pipeline.stage[_]` (missing `s`) never matches anything.
- Use `object.get(obj, key_or_path, default)` when a field is optional, so the rule still runs with a known value: `object.get(stage, ["spec", "execution", "rollbackSteps"], [])`.
- Think deny-by-default for required settings: deny when the field is missing (`not stage.spec.timeout`) and when it has a bad value, as two separate rules.

```rego
deny contains msg if {
	some stage in input.pipeline.stages
	stage.stage.type == "Deployment"
	not stage.stage.spec.infrastructure.environment.identifier
	msg := sprintf("deployment stage '%s' has no environment identifier", [stage.stage.name])
}

deny contains msg if {
	some stage in input.pipeline.stages
	owner := object.get(stage.stage, ["tags", "owner"], "")
	owner == ""
	msg := sprintf("stage '%s' must have an owner tag", [stage.stage.name])
}
```

### not and safety

`not expr` is true when `expr` is undefined or false. Every variable inside a `not` must already be bound; the compiler rejects `not input.pipeline.stages[_].stage.type == "CI"` as unsafe. Put the iteration in a helper rule and negate the helper, or use `every`.

```rego
deny contains msg if {
	not has_ci_stage
	msg := "pipeline must have a CI stage"
}

has_ci_stage if {
	some s in input.pipeline.stages
	s.stage.type == "CI"
}
```

### Strings and regex

- `startswith(s, prefix)`, `endswith(s, suffix)`, and `contains(s, substring)` for plain checks. `contains` here is the string builtin; calling it is fine in v1. Only a rule or function named `contains` is invalid.
- `regex.match(pattern, s)` for patterns. Use raw strings in backticks to avoid double escaping: ``regex.match(`^ff_[a-z0-9_]+$`, name)``.
- `glob.match(pattern, [], s)` for wildcard branch or name patterns such as `release/*`.
- `lower(s)` before comparing user-entered names.

```rego
deny contains msg if {
	not regex.match(`^ff_[a-z]+[a-z0-9_]*$`, input.featureFlag.name)
	msg := sprintf("FME Feature Flag name '%s' must start with 'ff_'", [input.featureFlag.name])
}

deny contains msg if {
	startswith(lower(input.secret.name), "secret")
	msg := sprintf("Secret '%s' must not begin with 'secret'", [input.secret.name])
}
```

### count

`count` works on strings, arrays, sets, and objects. Compare it directly: `count(input.flag.prerequisites) > 0`. If the field may be missing, wrap it: `count(object.get(input.flag, "prerequisites", [])) > 0`.

### Sets and arrays

- Use a set literal for allow and deny lists, and `in` for membership: `allowed := {"K8sCluster", "Git"}` then `not input.entity.type in allowed`.
- Arrays keep order and duplicates. Sets do not. Use arrays only when order matters.
- Set operations: `a - b` (difference), `a & b` (intersection), `a | b` (union).
- A reusable list-membership helper is fine, but name it `list_contains`, never `contains`.

```rego
package connector

import rego.v1

allowed_types := {"K8sCluster", "Git", "DockerRegistry"}

deny contains msg if {
	not input.entity.type in allowed_types
	msg := sprintf("Connector type '%s' is not allowed", [input.entity.type])
}
```

### Deprecated builtins and future.keywords

These fail to compile in v1. Use the replacement.

| Do not use | Use |
|---|---|
| `re_match(p, s)` | `regex.match(p, s)` |
| `any(bools)` | `true in bools` |
| `all(bools)` | `every b in bools { b }` |
| `set_diff(a, b)` | `a - b` |
| `net.cidr_overlap(cidr, ip)` | `net.cidr_contains(cidr, ip)` |
| `cast_array`, `cast_set`, `cast_string`, other `cast_*` | comprehensions such as `[x \| some x in s]`, or the value directly |
| `import future.keywords...` | nothing; `import rego.v1` covers `if`, `in`, `contains`, and `every` |

### Things to Avoid
- Do NOT put `_` or any unbound variable inside `not`. Negate a helper rule instead.
- Do NOT use `sprintf` when a plain string suffices.
- Do NOT use `allow` rules unless explicitly required (SBOM allow-lists are the exception). Harness OPA uses `deny` semantics.
- Do NOT define a rule or function named `contains`. It is a reserved keyword in v1 and the policy fails to parse. Use `list_contains` or `in`.
- Do NOT name a rule, function, argument, or local variable `input` or `data`. The policy fails to compile with `rules must not shadow input` (or `data`).
- Do NOT import `rego.v1` twice. A duplicate import fails to compile.

## Editing an Existing v0 Policy

Use this section only when the user edits a policy that is stored as v0 and has not asked to migrate it. Keep its existing syntax, make the requested change in the same style, and omit `rego_version` on update. To convert it, follow the conversion playbook at the repo root (`references/rego-v1-conversion.md`, linked from SKILL.md) or hand off to `/migrate-policy-rego-v1`.

v0 syntax differs from v1 only in rule heads and imports:

```rego v0
package pipeline

deny[msg] {
	input.pipeline.stages[_].stage.type == "Custom"
	msg := "Custom stages are not allowed"
}

all_stages[stage] { stage := input.pipeline.stages[_].stage }

contains(arr, elem) { arr[_] = elem }
```

- `deny[msg] { ... }` and `name[x] { ... }` without `contains` or `if`.
- Rule and function bodies without `if`.
- `some x in xs`, `every`, and `if` need `import future.keywords.in` (or `.every`, `.if`) in v0.
- Do not add `import rego.v1` to a v0 policy during an unrelated edit, and never send `rego_version: "v0"` with source that contains `import rego.v1`.

## Quality Checklist

Before returning a policy, verify:

- [ ] `package` declaration matches entity type convention
- [ ] `import rego.v1` is on the line after `package`, exactly once, and no `future.keywords` import remains
- [ ] All field paths exist in the entity's JSON schema (a typo makes the rule silently never fire)
- [ ] `deny contains msg if { ... }` / `warn contains msg if { ... }`; every rule, function, and `else` body has `if`; `every` bodies do not
- [ ] `msg` is human-readable and includes relevant identifiers
- [ ] No unbound variable or `_` inside `not` expressions
- [ ] No rule or function named `contains`, `input`, or `data`; no deprecated builtins
- [ ] Policy handles edge cases (missing fields, empty arrays), using `object.get` or a separate "missing" rule
- [ ] **For pipeline step policies:** Uses `walk()` or covers all nesting levels (step groups, parallel blocks, insert nodes) — NOT just `steps[_].step`
- [ ] **For pipeline stage policies:** Handles both sequential (`stages[_].stage`) and parallel (`stages[_].parallel[_].stage`) stages
- [ ] **For pipeline step policies:** Consider whether rollback steps (`rollbackSteps[]`) should also be checked
