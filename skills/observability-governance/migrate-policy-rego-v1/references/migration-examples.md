# Rego v0 to v1 Migration Examples

These before and after pairs are copied verbatim from the Harness policy-mgmt example policies (`examples/<name>/` in the policy-mgmt repository). Each v1 file was evaluated against its v0 original on the example input, and on a modified input that triggers the deny rules, and produced the same results.

The pattern table and the conversion procedure are in the shared playbook `references/rego-v1-conversion.md` at the repo root. This file shows the patterns in real policies.

| # | Example | Patterns shown |
|---|---------|----------------|
| 1 | [pipeline-approval](#1-pipeline-step-check-with-an-indexed-partial-set) | `deny[msg]`, indexed partial set |
| 2 | [pipeline-multi-environments](#2-membership-with-a-helper-named-contains) | `contains` helper rename, `=` to `:=` |
| 3 | [ansible-playbook-connector](#3-connector-restriction) | single deny rule |
| 4 | [fme-feature-flag-required-tags](#4-feature-flag-tags-with-a-helper-function-and-the-string-builtin-contains) | helper function, `warn`, string builtin `contains` kept |
| 5 | [override_variable](#5-secret-typed-variables-in-overrides) | several deny rules |
| 6 | [error-budget-burndown](#6-complete-rule-with-else) | complete rule with `else` |
| 7 | [upstream-firewall-oss-risk-level](#7-future-keywords-imports-and-a-set-of-objects) | `future.keywords` removal, set of objects |
| 8 | [tfplan-ec2](#8-computed-deny-messages) | computed deny members, `contains` helper rename |
| 9 | [walk-based step check](#9-walk-based-step-check-not-from-policy-mgmt) | `walk()`, function and partial set rules |

## 1. Pipeline step check with an indexed partial set

Source: policy-mgmt `examples/pipeline-approval/`. Deny Deployment stages that have no HarnessApproval step.

Before (v0):

```rego v0
package pipeline

# Deny pipelines that don't have an approval step
# NOTE: Try removing the HarnessApproval step from your input to see the policy fail
deny[msg] {
	# Find all stages that are Deployments ...
	input.pipeline.stages[i].stage.type == "Deployment"

	# ... that are not in the set of stages with HarnessApproval steps
	not stages_with_approval[i]

	# Show a human-friendly error message
	msg := sprintf("deployment stage '%s' does not have a HarnessApproval step", [input.pipeline.stages[i].stage.name])
}

# Find the set of stages that contain a HarnessApproval step
stages_with_approval[i] {
	input.pipeline.stages[i].stage.spec.execution.steps[_].step.type == "HarnessApproval"
}
```

After (v1):

```rego
package pipeline

import rego.v1

# Deny pipelines that don't have an approval step
# NOTE: Try removing the HarnessApproval step from your input to see the policy fail
deny contains msg if {
	# Find all stages that are Deployments ...
	input.pipeline.stages[i].stage.type == "Deployment"

	# ... that are not in the set of stages with HarnessApproval steps
	not stages_with_approval[i]

	# Show a human-friendly error message
	msg := sprintf("deployment stage '%s' does not have a HarnessApproval step", [input.pipeline.stages[i].stage.name])
}

# Find the set of stages that contain a HarnessApproval step
stages_with_approval contains i if {
	input.pipeline.stages[i].stage.spec.execution.steps[_].step.type == "HarnessApproval"
}
```

What changed:

- `deny[msg] {` becomes `deny contains msg if {`.
- `stages_with_approval[i] {` is a partial set of stage indexes, so it becomes `stages_with_approval contains i if {`.
- `not stages_with_approval[i]` is unchanged.

## 2. Membership with a helper named contains

Source: policy-mgmt `examples/pipeline-multi-environments/`. Deny deployment stages that target an environment outside an allow list.

Before (v0):

```rego v0
package pipeline

# Deny pipelines that do not use allowed environments
# NOTE: Try removing "nonprod" from the 'allowed_environments' list to see the policy fail
deny[msg] {
	# Find all deployment stages
	stage = input.pipeline.stages[_].stage
	stage.type == "Deployment"

	environments := [s | s = stage.spec.environments.values[_].identifier]

	# For each environment ...
	environment := environments[_]

	# ... check if it's present in the allowed environments
	not contains(allowed_environments, environment)

	# Show a human-friendly error message
	msg := sprintf("deployment stage '%s' cannot be deployed to environment '%s'", [stage.name, environment])
}

# Environments that can be used for deployment
allowed_environments = {"stage", "nonprod"}

contains(arr, elem) {
	arr[_] = elem
}
```

After (v1):

```rego
package pipeline

import rego.v1

# Deny pipelines that do not use allowed environments
# NOTE: Try removing "nonprod" from the 'allowed_environments' list to see the policy fail
deny contains msg if {
	# Find all deployment stages
	stage = input.pipeline.stages[_].stage
	stage.type == "Deployment"

	environments := [s | s = stage.spec.environments.values[_].identifier]

	# For each environment ...
	environment := environments[_]

	# ... check if it's present in the allowed environments
	not list_contains(allowed_environments, environment)

	# Show a human-friendly error message
	msg := sprintf("deployment stage '%s' cannot be deployed to environment '%s'", [stage.name, environment])
}

# Environments that can be used for deployment
allowed_environments := {"stage", "nonprod"}

list_contains(arr, elem) if {
	arr[_] = elem
}
```

What changed:

- The helper `contains(arr, elem)` is renamed to `list_contains` in its definition and at the call site. `contains` cannot be a rule name in v1.
- `allowed_environments = {...}` becomes `allowed_environments := {...}`.

## 3. Connector restriction

Source: policy-mgmt `examples/ansible-playbook-connector/`. Deny playbooks whose repository connector is not the approved one.

Before (v0):

```rego v0
package ansible_playbook

# deny
deny[msg] {
  # if the repository connector does not equal the approved connector
  input.playbook.repository_connector != "githubtest"
  msg := sprintf("the connector was %s but the policy specifies githubtest", [input.playbook.repository_connector])
}
```

After (v1):

```rego
package ansible_playbook

import rego.v1

# deny
deny contains msg if {
	# if the repository connector does not equal the approved connector
	input.playbook.repository_connector != "githubtest"
	msg := sprintf("the connector was %s but the policy specifies githubtest", [input.playbook.repository_connector])
}
```

What changed:

- Only the rule head and the import change. Formatting moves to tabs because the v1 file was formatted with `opa fmt`.

## 4. Feature flag tags with a helper function and the string builtin contains

Source: policy-mgmt `examples/fme-feature-flag-required-tags/`. Deny FME feature flags that are missing required tags, and warn when the description is empty.

Before (v0):

```rego v0
package fme_feature_flags

# Deny feature flags without any tags
deny[msg] {
	count(input.featureFlag.tags) == 0
	msg := sprintf("FME Feature Flag '%s' must have at least one tag", [input.featureFlag.name])
}

# Deny feature flags without required owner tag
deny[msg] {
	not contains_required_tag("owner")
	msg := sprintf("FME Feature Flag '%s' must have an 'owner' tag", [input.featureFlag.name])
}

# Deny feature flags without required team tag
deny[msg] {
	not contains_required_tag("team")
	msg := sprintf("FME Feature Flag '%s' must have a 'team' tag", [input.featureFlag.name])
}

# Deny feature flags without required service tag
deny[msg] {
	not contains_required_tag("service")
	msg := sprintf("FME Feature Flag '%s' must have a 'service' tag", [input.featureFlag.name])
}

# Deny feature flags without required component tag
deny[msg] {
	not contains_required_tag("component")
	msg := sprintf("FME Feature Flag '%s' must have a 'component' tag", [input.featureFlag.name])
}

# Helper function to check if a required tag exists
contains_required_tag(tag_name) {
	some i
	contains(input.featureFlag.tags[i], tag_name)
}

# Warning for feature flags without a description
warn[msg] {
	input.featureFlag.description == ""
	msg := sprintf("FME Feature Flag '%s' should have a description for better documentation", [input.featureFlag.name])
}
```

After (v1):

```rego
package fme_feature_flags

import rego.v1

# Deny feature flags without any tags
deny contains msg if {
	count(input.featureFlag.tags) == 0
	msg := sprintf("FME Feature Flag '%s' must have at least one tag", [input.featureFlag.name])
}

# Deny feature flags without required owner tag
deny contains msg if {
	not contains_required_tag("owner")
	msg := sprintf("FME Feature Flag '%s' must have an 'owner' tag", [input.featureFlag.name])
}

# Deny feature flags without required team tag
deny contains msg if {
	not contains_required_tag("team")
	msg := sprintf("FME Feature Flag '%s' must have a 'team' tag", [input.featureFlag.name])
}

# Deny feature flags without required service tag
deny contains msg if {
	not contains_required_tag("service")
	msg := sprintf("FME Feature Flag '%s' must have a 'service' tag", [input.featureFlag.name])
}

# Deny feature flags without required component tag
deny contains msg if {
	not contains_required_tag("component")
	msg := sprintf("FME Feature Flag '%s' must have a 'component' tag", [input.featureFlag.name])
}

# Helper function to check if a required tag exists
contains_required_tag(tag_name) if {
	some i
	contains(input.featureFlag.tags[i], tag_name)
}

# Warning for feature flags without a description
warn contains msg if {
	input.featureFlag.description == ""
	msg := sprintf("FME Feature Flag '%s' should have a description for better documentation", [input.featureFlag.name])
}
```

What changed:

- `deny[msg]` and `warn[msg]` become `deny contains msg if` and `warn contains msg if`.
- The helper `contains_required_tag(tag_name) {` gains `if`.
- The call `contains(input.featureFlag.tags[i], tag_name)` is the string builtin, so it stays. Only a rule or function named `contains` must be renamed.

## 5. Secret-typed variables in overrides

Source: policy-mgmt `examples/override_variable/`. Deny overrides that make a variable optional or change its type to Secret.

Before (v0):

```rego v0
package override

# Policy to deny overriding variables based on specific conditions
# This policy checks two conditions:
# 1. If a variable is marked as not required (optional), overriding it is denied.
# 2. If a variable's type is "Secret", overriding it is denied.

# Try changing required == false for any of the variables to see the policy fail
deny[msg] {
  # Check if the variable's 'required' field is set to false
  input.overrideEntity.variables[_].required == false

  msg := "Cannot override variables to optional"
}

# Try changing the variable type to "Secret" to see the policy fail
deny[msg] {
  # Check if the variable's type is set to "Secret"
  input.overrideEntity.variables[_].type == "Secret"

  msg := "Cannot override secret variable type"
}
```

After (v1):

```rego
package override

import rego.v1

# Policy to deny overriding variables based on specific conditions
# This policy checks two conditions:
# 1. If a variable is marked as not required (optional), overriding it is denied.
# 2. If a variable's type is "Secret", overriding it is denied.

# Try changing required == false for any of the variables to see the policy fail
deny contains msg if {
	# Check if the variable's 'required' field is set to false
	input.overrideEntity.variables[_].required == false

	msg := "Cannot override variables to optional"
}

# Try changing the variable type to "Secret" to see the policy fail
deny contains msg if {
	# Check if the variable's type is set to "Secret"
	input.overrideEntity.variables[_].type == "Secret"

	msg := "Cannot override secret variable type"
}
```

What changed:

- Two `deny[msg]` rules become two `deny contains msg if` rules. Messages and conditions are unchanged.

## 6. Complete rule with else

Source: policy-mgmt `examples/error-budget-burndown/`. Deny deployments of `orderservice_dev` when the SLO error budget is below 80 percent.

Before (v0):

```rego v0
package pipeline

budget_global = 0 {
    input.pipeline.stages[_].stage.spec.sloPolicy.sloErrorBudgetRemainingPercentage<=0
} else = input.pipeline.stages[_].stage.spec.sloPolicy.sloErrorBudgetRemainingPercentage

# Deny pipelines that are configured for service name is orderservice_dev and sloErrorBudgetRemainingPercentage is less than 80%.
# Absence of either of these will not halt the pipeline execution
deny[msg] {
    stage = input.pipeline.stages[_].stage      # Find all stages ...
    stage.type == "Deployment"                  # ... that are deployments
    stage.spec.service.service.name == "orderservice_dev" # ... that are configured for order service dev
    budget_global<80   # change it here to configure the error budget

    msg := sprintf("deployment stage '%s' has sloErrorBudgetRemainingPercentage less than 80, current budget value: '%v'", [stage.name, budget_global])
}
```

After (v1):

```rego
package pipeline

import rego.v1

budget_global := 0 if {
	input.pipeline.stages[_].stage.spec.sloPolicy.sloErrorBudgetRemainingPercentage <= 0
} else := input.pipeline.stages[_].stage.spec.sloPolicy.sloErrorBudgetRemainingPercentage

# Deny pipelines that are configured for service name is orderservice_dev and sloErrorBudgetRemainingPercentage is less than 80%.
# Absence of either of these will not halt the pipeline execution
deny contains msg if {
	stage = input.pipeline.stages[_].stage # Find all stages ...
	stage.type == "Deployment" # ... that are deployments
	stage.spec.service.service.name == "orderservice_dev" # ... that are configured for order service dev
	budget_global < 80 # change it here to configure the error budget

	msg := sprintf("deployment stage '%s' has sloErrorBudgetRemainingPercentage less than 80, current budget value: '%v'", [stage.name, budget_global])
}
```

What changed:

- `budget_global = 0 {` becomes `budget_global := 0 if {`.
- The `else = ...` without a body becomes `else := ...`.

## 7. Future keywords imports and a set of objects

Source: policy-mgmt `examples/upstream-firewall-oss-risk-level/`. Deny upstream packages whose OSS risk level is OUTDATED.

Before (v0):

```rego v0
package upstreamFirewall


import future.keywords.in
import future.keywords.if

blocked_risk_level := "OUTDATED"

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny[msg] {
  item := violations[i]
  msg := item.message
}

violations[v] {
  res := input[i]
  risk_level := res.ossRiskLevel
  risk_level == blocked_risk_level
  risk_score := object.get(res, "eolRiskScore", null)
  v := {
    "OssRiskLevel": risk_level,
    "OssRiskScore": risk_score,
    "Category": "OssRiskLevel",
    "message": sprintf(
      "Package '%s' is marked as OUTDATED",
      [res.purl],
    ),
  }
}
```

After (v1):

```rego
package upstreamFirewall

import rego.v1

blocked_risk_level := "OUTDATED"

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny contains msg if {
	item := violations[i]
	msg := item.message
}

violations contains v if {
	res := input[i]
	risk_level := res.ossRiskLevel
	risk_level == blocked_risk_level
	risk_score := object.get(res, "eolRiskScore", null)
	v := {
		"OssRiskLevel": risk_level,
		"OssRiskScore": risk_score,
		"Category": "OssRiskLevel",
		"message": sprintf(
			"Package '%s' is marked as OUTDATED",
			[res.purl],
		),
	}
}
```

What changed:

- Both `import future.keywords...` lines are removed; `import rego.v1` replaces them.
- `violations[v] {` builds a set of objects, so it becomes `violations contains v if {`.

## 8. Computed deny messages

Source: policy-mgmt `examples/tfplan-ec2/`. Deny Terraform plans that use unapproved AMIs or instance types, or miss required tags.

Before (v0):

```rego v0
package terraform_plan

# Define the list of allowed AMIs
# NOTE Try changing the allowed AMIs to see the policy fail
allowed_amis = ["ami-0aa7d40eeae50c9a9"]

# Define the list of allowed instance types
# NOTE Try changing the allowed instance types to see the policy fail
allowed_instance_types = ["t2.nano", "t2.micro"]

# Define tags that must be present on all instances
# NOTE Try changing the required tags to see the policy fail
required_tags = ["Name", "Team"]

# Deny any plan that makes use of an AMI outside of the allowed list
deny[sprintf("%s: ami %s is not allowed", [r.address, r.values.ami])] {
	r = input.planned_values.root_module.resources[_]
	r.type == "aws_instance"
	not contains(allowed_amis, r.values.ami)
}

# Deny any plan that makes use of an instance type outside of the allowed list
deny[sprintf("%s: instance type %s is not allowed", [r.address, r.values.instance_type])] {
	r = input.planned_values.root_module.resources[_]
	r.type == "aws_instance"
	not contains(allowed_instance_types, r.values.instance_type)
}

# Deny any plan that makes specified instances that are missing any of the required tags
deny[sprintf("%s: missing required tag '%s'", [r.address, required_tag])] {
	r = input.planned_values.root_module.resources[_]
	r.type == "aws_instance"
	existing_tags := [key | r.values.tags[key]]
	required_tag := required_tags[_]
	not contains(existing_tags, required_tag)
}

contains(arr, elem) {
	arr[_] = elem
}
```

After (v1):

```rego
package terraform_plan

import rego.v1

# Define the list of allowed AMIs
# NOTE Try changing the allowed AMIs to see the policy fail
allowed_amis := ["ami-0aa7d40eeae50c9a9"]

# Define the list of allowed instance types
# NOTE Try changing the allowed instance types to see the policy fail
allowed_instance_types := ["t2.nano", "t2.micro"]

# Define tags that must be present on all instances
# NOTE Try changing the required tags to see the policy fail
required_tags := ["Name", "Team"]

# Deny any plan that makes use of an AMI outside of the allowed list
deny contains sprintf("%s: ami %s is not allowed", [r.address, r.values.ami]) if {
	r = input.planned_values.root_module.resources[_]
	r.type == "aws_instance"
	not list_contains(allowed_amis, r.values.ami)
}

# Deny any plan that makes use of an instance type outside of the allowed list
deny contains sprintf("%s: instance type %s is not allowed", [r.address, r.values.instance_type]) if {
	r = input.planned_values.root_module.resources[_]
	r.type == "aws_instance"
	not list_contains(allowed_instance_types, r.values.instance_type)
}

# Deny any plan that makes specified instances that are missing any of the required tags
deny contains sprintf("%s: missing required tag '%s'", [r.address, required_tag]) if {
	r = input.planned_values.root_module.resources[_]
	r.type == "aws_instance"
	existing_tags := [key | r.values.tags[key]]
	required_tag := required_tags[_]
	not list_contains(existing_tags, required_tag)
}

list_contains(arr, elem) if {
	arr[_] = elem
}
```

What changed:

- `deny[sprintf(...)] {` keeps the message expression: `deny contains sprintf(...) if {`.
- The `contains` helper is renamed to `list_contains`, and constants change from `=` to `:=`.

## 9. Walk-based step check (not from policy-mgmt)

No policy-mgmt example uses `walk()`, so this pair is written for this skill. `walk()` itself does not change between v0 and v1; only the rule heads do.

Before (v0):

```rego v0
package pipeline

deny[msg] {
	stage := all_stages[_]
	stage.type == "Deployment"
	not stage_has_step_type(stage, "HarnessApproval")
	msg := sprintf("stage '%s' missing required step", [stage.name])
}

all_stages[stage] { stage := input.pipeline.stages[_].stage }
all_stages[stage] { stage := input.pipeline.stages[_].parallel[_].stage }

stage_has_step_type(stage, t) { [_, v] = walk(stage.spec.execution); v.type == t }
```

After (v1):

```rego
package pipeline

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

What changed:

- `all_stages[stage] {` becomes `all_stages contains stage if {`.
- The function `stage_has_step_type(stage, t) {` gains `if`.
- The `walk()` call and the comparison are unchanged.
