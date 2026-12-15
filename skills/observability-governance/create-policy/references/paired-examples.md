# Paired Rego v0 and v1 Examples

One official example per entity group, copied verbatim from the policy-mgmt `examples/` folder. Each shows the v1 source to author, the v0 source it replaces, and a sample input.

- Write new policies in v1. Use the v0 source only to read or edit a policy that is stored as v0.
- Sample inputs are trimmed to keep this file small. Real inputs have more items and fields.
- Policy set types and actions: [policy-set-types.md](policy-set-types.md).

- [Pipeline](#pipeline): `pipeline-required-security-tests-step`
- [Template](#template): `template-approval`
- [Service, Environment, Infrastructure](#service-environment-infrastructure): `service-blocked-name-and-depl-type`
- [Override](#override): `override_config`
- [Variable](#variable): `variable-edit-deny`
- [Feature Flag and FME](#feature-flag-and-fme): `fme-feature-flag-naming`
- [Security Tests](#security-tests): `security-tests-cisa-kev`
- [SBOM](#sbom): `sbom-package-age-deny`
- [Terraform and Workspace](#terraform-and-workspace): `tfplan-cost-total`
- [GitOps Application](#gitops-application): `gitops-application-required-labels`
- [Database DevOps](#database-devops): `db-prevent-permission-grants`
- [Upstream Firewall](#upstream-firewall): `upstream-firewall-cvss-threshold`

## Pipeline

- Example: `pipeline-required-security-tests-step` (Pipeline - Required Security Tests Step). Ensuring that pipeline has a Security Test step.
- Type: `pipeline`. Actions: `onrun`, `onsave`, `onstepstart`. Package: `pipeline`.
- Entity reference: [entity-pipeline.md](entity-pipeline.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; the `future.keywords` imports are replaced by `import rego.v1`; the `contains` helper is renamed `list_contains`.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
package pipeline

import rego.v1

# Security Test steps based on security tool that must be present in every Pipeline
required_steps := ["AquaTrivy"]

# Deny pipelines that are missing required steps
deny contains msg if {
	# Find all stages ...
	stage = input.pipeline.stages[_].stage

	# ... that are CI or Security
	stage.type in ["CI", "Security"]

	# ... and create a list of all step types in use
	existing_steps := [s | s = stage.spec.execution.steps[_].step.type]

	# For each required step ...
	required_step := required_steps[_]

	# ... check if it's present in the existing steps
	not list_contains(existing_steps, required_step)

	# Show a human-friendly error message
	msg := sprintf("stage '%s' is missing required step '%s'", [stage.name, required_step])
}

list_contains(arr, elem) if {
	arr[_] = elem
}
```

Rego v0:

```rego v0
package pipeline

import future.keywords.in

# Security Test steps based on security tool that must be present in every Pipeline
required_steps = ["AquaTrivy"]

# Deny pipelines that are missing required steps
deny[msg] {
	# Find all stages ...
	stage = input.pipeline.stages[_].stage

	# ... that are CI or Security
	stage.type in ["CI", "Security"]

	# ... and create a list of all step types in use
	existing_steps := [s | s = stage.spec.execution.steps[_].step.type]

	# For each required step ...
	required_step := required_steps[_]

	# ... check if it's present in the existing steps
	not contains(existing_steps, required_step)

	# Show a human-friendly error message
	msg := sprintf("stage '%s' is missing required step '%s'", [stage.name, required_step])
}

contains(arr, elem) {
	arr[_] = elem
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened; keys the policy does not read were dropped.

```json
{
  "metadata": {
    "type": "pipeline"
  },
  "pipeline": {
    "name": "test - Clone",
    "stages": [
      {
        "stage": {
          "name": "test",
          "spec": {
            "execution": {
              "steps": [
                {
                  "step": {
                    "enforce": {
                      "policySets": [
                        "account.test4custom"
                      ]
                    },
                    "name": "AquaTrivy_1",
                    "spec": {
                      "image": {
                        "name": "vulhub/activemq",
                        "type": "docker_v2"
                      },
                      "target": {
                        "name": "test",
                        "type": "container"
                      }
                    },
                    "type": "AquaTrivy"
                  }
                }
              ]
            },
            "runtime": {
              "spec": {},
              "type": "Docker"
            },
            "sharedPaths": [
              "/var/run"
            ]
          },
          "type": "CI"
        }
      }
    ]
  }
}
```

## Template

- Example: `template-approval` (Template - Approval). Ensuring that all templates have an approval step.
- Type: `template`. Actions: `onsave`. Package: `template`.
- Entity reference: [entity-template.md](entity-template.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added; other partial set rules (`stages_with_approval`) use `contains ... if`.
- On the sample input below, v0 and v1 give the same result: deny: "deployment stage 'Deployment' does not have a HarnessApproval step".

Rego v1:

```rego
package template

import rego.v1

# Deny template that don't have an approval step
# NOTE: Try removing the HarnessApproval step from your input to see the policy fail
deny contains msg if {
	# Find all stages that are Deployments ...
	input.template.spec.stages[i].stage.type == "Deployment"

	# ... that are not in the set of stages with HarnessApproval steps
	not stages_with_approval[i]

	# Show a human-friendly error message
	msg := sprintf("deployment stage '%s' does not have a HarnessApproval step", [input.template.spec.stages[i].stage.name])
}

# Find the set of stages that contain a HarnessApproval step
stages_with_approval contains i if {
	input.template.spec.stages[i].stage.spec.execution.steps[_].step.type == "HarnessApproval"
}
```

Rego v0:

```rego v0
package template

# Deny template that don't have an approval step
# NOTE: Try removing the HarnessApproval step from your input to see the policy fail
deny[msg] {
	# Find all stages that are Deployments ...
	input.template.spec.stages[i].stage.type == "Deployment"

	# ... that are not in the set of stages with HarnessApproval steps
	not stages_with_approval[i]

	# Show a human-friendly error message
	msg := sprintf("deployment stage '%s' does not have a HarnessApproval step", [input.template.spec.stages[i].stage.name])
}

# Find the set of stages that contain a HarnessApproval step
stages_with_approval[i] {
	input.template.spec.stages[i].stage.spec.execution.steps[_].step.type == "HarnessApproval"
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened; keys the policy does not read were dropped.

```json
{
  "template": {
    "name": "TemplatePipeline",
    "type": "Pipeline",
    "spec": {
      "stages": [
        {
          "stage": {
            "name": "Deployment",
            "type": "Deployment",
            "spec": {
              "execution": {
                "steps": [
                  {
                    "step": {
                      "name": "Rollout Deployment",
                      "type": "K8sRollingDeploy",
                      "spec": {
                        "skipDryRun": false,
                        "pruningEnabled": false
                      }
                    }
                  }
                ],
                "rollbackSteps": [
                  {
                    "step": {
                      "name": "Rollback Rollout Deployment",
                      "type": "K8sRollingRollback",
                      "spec": {
                        "pruningEnabled": false
                      }
                    }
                  }
                ]
              }
            },
            "failureStrategies": [
              {
                "onFailure": {
                  "errors": [
                    "AllErrors"
                  ],
                  "action": {
                    "type": "StageRollback"
                  }
                }
              }
            ]
          }
        }
      ]
    }
  }
}
```

## Service, Environment, Infrastructure

- Example: `service-blocked-name-and-depl-type` (Service - Block name with prefix and deployment type). Ensuring that service name has desired prefix and deployment type.
- Type: `service`. Actions: `onsave`, `onrun`. Package: `service`.
- Entity reference: [entity-service-env-infra.md](entity-service-env-infra.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
# Policy to deny access to services based on certain conditions
# This policy checks if the service is of type "Kubernetes" or if the service name starts with a specific blocked name.
# If either condition is met, access is denied.

# Try to change the service name to BLOCKED_SERVICE_NAME_1 or type to Kubernetes to see the policy fail
package service

import rego.v1

# Deny access if the service definition type is Kubernetes
deny contains msg if {
	input.serviceEntity.serviceDefinition.type == "Kubernetes"
	msg := "Service with Kubernetes deployment type is not allowed"
}

# Deny access if the service name starts with a blocked prefix
deny contains msg if {
	startswith(input.serviceEntity.name, "BLOCKED_SERVICE_NAME")
	msg := "Service which starts with BLOCKED_SERVICE_NAME prefix is not allowed"
}
```

Rego v0:

```rego v0
# Policy to deny access to services based on certain conditions
# This policy checks if the service is of type "Kubernetes" or if the service name starts with a specific blocked name.
# If either condition is met, access is denied.

# Try to change the service name to BLOCKED_SERVICE_NAME_1 or type to Kubernetes to see the policy fail
package service

# Deny access if the service definition type is Kubernetes
deny[msg] {
  input.serviceEntity.serviceDefinition.type == "Kubernetes"
  msg := "Service with Kubernetes deployment type is not allowed"
}

# Deny access if the service name starts with a blocked prefix
deny[msg] {
  startswith(input.serviceEntity.name, "BLOCKED_SERVICE_NAME")
  msg := "Service which starts with BLOCKED_SERVICE_NAME prefix is not allowed"
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
{
  "serviceEntity": {
    "identifier": "demo",
    "name": "demo",
    "orgIdentifier": "demo",
    "projectIdentifier": "demo",
    "serviceDefinition": {
      "spec": {
        "release": {
          "name": "release-<+INFRA_KEY_SHORT_ID>"
        },
        "variables": [
          {
            "description": "Variable description",
            "name": "variable",
            "required": false,
            "type": "String",
            "value": "value"
          }
        ]
      },
      "type": "Asg"
    }
  }
}
```

## Override

- Example: `override_config` (Override - Config). Ensuring that override of config with store type Github and fetch from non-main branch is not allowed.
- Type: `override`. Actions: `onsave`. Package: `override`.
- Entity reference: [entity-override.md](entity-override.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
package override

import rego.v1

# Policy to deny overriding config files based on specific conditions
# This policy checks two conditions:
# 1. If a config file is set to fetch from "Github", overriding is denied.
# 2. If a config file is set to fetch from a branch other than "main", overriding is denied.

# Try changing the config file store type is to "Github" see the policy fail
deny contains msg if {
	# Check if the 'store.type' for the config file is set to "Github"
	input.overrideEntity.configFiles[_].configFile.spec.store.type == "Github"

	msg := "Cannot override config files to fetch from Github"
}

# Try changing the config file store branch to fetch from a branch other than "main"
deny contains msg if {
	# Check if the 'branch' for the config file store is not set to "main"
	input.overrideEntity.configFiles[_].configFile.spec.store.spec.branch != "main"

	msg := "Cannot override config files to fetch from non main branch"
}
```

Rego v0:

```rego v0
package override

# Policy to deny overriding config files based on specific conditions
# This policy checks two conditions:
# 1. If a config file is set to fetch from "Github", overriding is denied.
# 2. If a config file is set to fetch from a branch other than "main", overriding is denied.

# Try changing the config file store type is to "Github" see the policy fail
deny[msg] {
  # Check if the 'store.type' for the config file is set to "Github"
  input.overrideEntity.configFiles[_].configFile.spec.store.type == "Github"

  msg := "Cannot override config files to fetch from Github"
}

# Try changing the config file store branch to fetch from a branch other than "main"
deny[msg] {
  # Check if the 'branch' for the config file store is not set to "main"
  input.overrideEntity.configFiles[_].configFile.spec.store.spec.branch != "main"

  msg := "Cannot override config files to fetch from non main branch"
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
{
  "overrideEntity": {
    "configFiles": [
      {
        "configFile": {
          "identifier": "demo",
          "spec": {
            "store": {
              "spec": {
                "branch": "main",
                "commitId": null,
                "connectorRef": "demo",
                "folderPath": null,
                "gitFetchType": "Branch",
                "paths": [
                  "/"
                ],
                "repoName": "main"
              },
              "type": "Git"
            }
          }
        }
      }
    ]
  }
}
```

## Variable

- Example: `variable-edit-deny` (Variable - Deny Edit). Deny create and edit permissions for variables based on role assignment and variable name.
- Type: `variable`. Actions: `onsave`. Package: `variable`.
- Entity reference: [entity-variable.md](entity-variable.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
# Policy to deny create and edit access to variables based on certain conditions
# This policy checks if the variable name starts with a predefined identifier and if a certain role is present.
# If both the conditions are met, access for create and edit is denied.

package variable

import rego.v1

# Deny access if the variable name starts with "demo" and contains _project_viewer
deny contains msg if {
	# Check if variable name starts with "demo"
	startswith(input.variable.name, "demo")

	# Check if roleAssignmentMetadata contains _project_viewer
	some i
	input.metadata.roleAssignmentMetadata[i].roleIdentifier == "_project_viewer"

	msg := "Variable with name starting with 'demo' is not allowed when role '_project_viewer' is present"
}
```

Rego v0:

```rego v0
# Policy to deny create and edit access to variables based on certain conditions
# This policy checks if the variable name starts with a predefined identifier and if a certain role is present.
# If both the conditions are met, access for create and edit is denied.

package variable

# Deny access if the variable name starts with "demo" and contains _project_viewer
deny[msg] {
  # Check if variable name starts with "demo"
  startswith(input.variable.name, "demo")
  
  # Check if roleAssignmentMetadata contains _project_viewer
  some i
  input.metadata.roleAssignmentMetadata[i].roleIdentifier == "_project_viewer"
  
  msg := "Variable with name starting with 'demo' is not allowed when role '_project_viewer' is present"
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
{
  "variable": {
    "identifier": "demo",
    "name": "demo",
    "type": "string",
    "value": "demo-value"
  },
  "metadata": {
    "action": "onrun",
    "roleAssignmentMetadata": [
      {
        "identifier": "role_assignment_1",
        "managedRole": true,
        "managedRoleAssignment": true,
        "resourceGroupIdentifier": "_all_account_level_resources",
        "resourceGroupName": "All Account Level Resources",
        "roleIdentifier": "_account_viewer",
        "roleName": "Account Viewer"
      }
    ],
    "timestamp": 1651585226,
    "type": "pipeline",
    "user": {
      "disabled": false,
      "email": "cassiecook@harness.io",
      "externallyManaged": false,
      "locked": false,
      "name": "Cassie Cook",
      "uuid": "jHuiDE-k69WYUNQsuqAU"
    },
    "userGroups": [
      {
        "accountIdentifier": "Ws0xvw71Sm2YmpSC7A8z4g",
        "description": "",
        "externallyManaged": false,
        "identifier": "test1",
        "name": "test1",
        "notificationConfigs": [],
        "ssoLinked": false,
        "tags": {},
        "users": [
          "jHuiDE-k69WYUNQsuqAU"
        ]
      }
    ]
  }
}
```

## Feature Flag and FME

- Example: `fme-feature-flag-naming` (FME Feature Flag - Naming Convention). Ensure that FME feature flag names follow organizational naming conventions.
- Type: `featureFlag`. Actions: `onsave`. Package: `fme_feature_flags`.
- Entity reference: [entity-feature-flag.md](entity-feature-flag.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
package fme_feature_flags

import rego.v1

# Deny feature flags whose names do not follow naming conventions
# Feature flag names must start with 'ff_' prefix and contain only lowercase letters, numbers, and underscores
# e.g. "ff_user_authentication_v2" is allowed but "FF_User_Auth" or "user_auth" is not
deny contains msg if {
	not regex.match("^ff_[a-z]+[a-z0-9_]*$", input.featureFlag.name)
	msg := sprintf("FME Feature Flag name '%s' must start with 'ff_' and contain only lowercase letters, numbers, and underscores", [input.featureFlag.name])
}

# Deny feature flags with names that are too short
deny contains msg if {
	count(input.featureFlag.name) < 5
	msg := sprintf("FME Feature Flag name '%s' is too short (minimum 5 characters)", [input.featureFlag.name])
}

# Deny feature flags with names that are too long
deny contains msg if {
	count(input.featureFlag.name) > 100
	msg := sprintf("FME Feature Flag name '%s' is too long (maximum 100 characters)", [input.featureFlag.name])
}
```

Rego v0:

```rego v0
package fme_feature_flags

# Deny feature flags whose names do not follow naming conventions
# Feature flag names must start with 'ff_' prefix and contain only lowercase letters, numbers, and underscores
# e.g. "ff_user_authentication_v2" is allowed but "FF_User_Auth" or "user_auth" is not
deny[msg] {
	not regex.match("^ff_[a-z]+[a-z0-9_]*$", input.featureFlag.name)
	msg := sprintf("FME Feature Flag name '%s' must start with 'ff_' and contain only lowercase letters, numbers, and underscores", [input.featureFlag.name])
}

# Deny feature flags with names that are too short
deny[msg] {
	count(input.featureFlag.name) < 5
	msg := sprintf("FME Feature Flag name '%s' is too short (minimum 5 characters)", [input.featureFlag.name])
}

# Deny feature flags with names that are too long
deny[msg] {
	count(input.featureFlag.name) > 100
	msg := sprintf("FME Feature Flag name '%s' is too long (maximum 100 characters)", [input.featureFlag.name])
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
{
  "featureFlag": {
    "id": "5f8d9a1b2c3d4e5f6a7b8c9d",
    "name": "ff_user_authentication_v2",
    "description": "Enable new authentication flow for users"
  },
  "context": {
    "pipelineExecution": {
      "pipelineIdentifier": "fme_change_pipeline",
      "executionId": "exec_01HXYZABCDEFGHJKLMNPQRST"
    },
    "featureFlagDefinitions": [
      {
        "defaultAllocation": [
          {
            "size": 100,
            "treatment": "off"
          }
        ],
        "definition": [],
        "dependents": [],
        "environment": {
          "name": "production",
          "type": "production"
        },
        "killed": false,
        "status": "active",
        "trafficAllocation": 100,
        "treatments": [
          {
            "description": "Enable new authentication flow",
            "name": "on"
          }
        ]
      }
    ]
  },
  "entityMetadata": {
    "actor": {
      "id": "user_developer_001",
      "type": "user"
    },
    "changeTrigger": "update",
    "owners": [
      {
        "id": "_project_all_users",
        "ownerId": "_project_all_users",
        "ownerType": "team"
      }
    ],
    "project": {
      "id": "ws_prod_001"
    },
    "trafficType": {
      "id": "tt_user_001",
      "name": "user"
    }
  }
}
```

## Security Tests

- Example: `security-tests-cisa-kev` (Security Tests - CISA KEV). Blocking based on whether an issue is on the CISA Known Exploited Vulnerabilities catalog.
- Type: `securityTests`. Actions: `onstep`. Package: `securityTests`.
- Entity reference: [entity-security-tests.md](entity-security-tests.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; the `future.keywords` imports are replaced by `import rego.v1`.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
package securityTests

import rego.v1

deny_list := fill_defaults([
	{
		"maxCISAKnownExploitedIssues": {"value": 0, "operator": ">"},
	},
])

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny contains msg if {
	input[i].name == "securityTestData"
	issues := input[i].outcome.issues
	rule := deny_list[_]

	kev_issues := [issue |
		issue := issues[_]
		issue.details.inKev == true
	]
	matched_count := count(kev_issues)

	num_compare(matched_count, rule.maxCISAKnownExploitedIssues.operator, rule.maxCISAKnownExploitedIssues.value)

	msg := sprintf(
		"Too many CISA KEV vulnerabilities detected! Found %d issue(s) on the CISA KEV catalog, maximum allowed is %d",
		[matched_count, rule.maxCISAKnownExploitedIssues.value],
	)
}

num_compare(a, "==", b) := a == b
num_compare(a, "<=", b) := a <= b
num_compare(a, ">=", b) := a >= b
num_compare(a, "<", b) := a < b
num_compare(a, ">", b) := a > b
num_compare(a, null, b) := a == b if b != null
num_compare(a, null, null) := true

fill_defaults(obj) := list if {
	defaults := {
		"maxCISAKnownExploitedIssues": {"value": null, "operator": null},
	}
	list := [x | x := object.union(defaults, obj[_])]
}
```

Rego v0:

```rego v0
package securityTests

import future.keywords.if

deny_list := fill_defaults([
  {
    "maxCISAKnownExploitedIssues": {"value": 0, "operator": ">"},
  }
])

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny[msg] {
    input[i].name == "securityTestData"
    issues := input[i].outcome.issues
    rule := deny_list[_]

    kev_issues := [issue |
        issue := issues[_]
        issue.details.inKev == true
    ]
    matched_count := count(kev_issues)

    num_compare(matched_count, rule.maxCISAKnownExploitedIssues.operator, rule.maxCISAKnownExploitedIssues.value)

    msg := sprintf("Too many CISA KEV vulnerabilities detected! Found %d issue(s) on the CISA KEV catalog, maximum allowed is %d",
        [matched_count, rule.maxCISAKnownExploitedIssues.value])
}

num_compare(a, "==", b) := a == b
num_compare(a, "<=", b) := a <= b
num_compare(a, ">=", b) := a >= b
num_compare(a, "<", b) := a < b
num_compare(a, ">", b) := a > b
num_compare(a, null, b) := a == b if { b != null}
num_compare(a, null, null) := true

fill_defaults(obj) := list {
    defaults := {
        "maxCISAKnownExploitedIssues": {"value": null, "operator": null},
    }
    list := [x | x := object.union(defaults, obj[_])]
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
[
  {
    "group": null,
    "name": "output",
    "outcome": {
      "outputVariables": {
        "CRITICAL": "1",
        "HIGH": "1",
        "INFO": "0",
        "LOW": "0",
        "MEDIUM": "0",
        "TOTAL": "2"
      }
    }
  }
]
```

## SBOM

- Example: `sbom-package-age-deny` (SBOM Package Age — Deny). Block components whose published version is younger than a configurable cooldown window (in days). Components with an unknown published date are skipped.
- Type: `sbom`. Actions: `onstep`. Package: `sbom`.
- Entity reference: [entity-sbom.md](entity-sbom.md)
- What changed: The `future.keywords` imports are replaced by `import rego.v1`; other partial set rules (`deny_list_violations`) use `contains ... if`.
- On the sample input below, v0 and v1 give the same result: `deny_list_violations` has 0 entries and `allow_list_violations` has 0 (this policy has no `deny` rule).

Rego v1:

```rego
package sbom

import rego.v1

# Denies components published within the cooldown window; undated ones are skipped.

#### CONFIGURE COOLDOWN PERIOD (days) ####
# Editable window, allowed range 1-14.
cooldown_days := 2

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

# Rule echoed on each violation so Harness can render the message and threshold.
package_age_rule := {"package_age": {"operator": "<", "value": cooldown_days, "unit": "days"}}

# Signals a package_age rule ran, so the skipped-count is meaningful.
package_age_evaluated := true

# No allow rules, but the key must exist for the evaluator.
allow_list_violations := []

# Emits one deny entry only when at least one component is too young.
deny_list_violations contains violations if {
	denied_ids := [violating_id |
		some pkg in input
		violating_id := pkg.uuid
		is_package_age_denied(pkg, package_age_rule)
	]

	count(denied_ids) > 0

	violations := [{
		"type": "deny",
		"rule": package_age_rule,
		"violations": denied_ids,
	}]
}

# Denies when age is a real number below cooldown; is_number skips null/missing.
is_package_age_denied(pkg, rule) if {
	is_number(pkg.packageAgeDays)
	num_compare(pkg.packageAgeDays, rule.package_age.operator, rule.package_age.value)
}

# package_age_rule only ever uses "<".
num_compare(a, "<", b) := a < b
```

Rego v0:

```rego v0
package sbom

import future.keywords.if
import future.keywords.in

# Denies components published within the cooldown window; undated ones are skipped.

#### CONFIGURE COOLDOWN PERIOD (days) ####
# Editable window, allowed range 1-14.
cooldown_days := 2

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

# Rule echoed on each violation so Harness can render the message and threshold.
package_age_rule := {"package_age": {"operator": "<", "value": cooldown_days, "unit": "days"}}

# Signals a package_age rule ran, so the skipped-count is meaningful.
package_age_evaluated := true

# No allow rules, but the key must exist for the evaluator.
allow_list_violations := []

# Emits one deny entry only when at least one component is too young.
deny_list_violations[violations] {
	denied_ids := [violating_id |
		some pkg in input
		violating_id := pkg.uuid
		is_package_age_denied(pkg, package_age_rule)
	]

	count(denied_ids) > 0

	violations := [{
		"type": "deny",
		"rule": package_age_rule,
		"violations": denied_ids,
	}]
}

# Denies when age is a real number below cooldown; is_number skips null/missing.
is_package_age_denied(pkg, rule) if {
	is_number(pkg.packageAgeDays)
	num_compare(pkg.packageAgeDays, rule.package_age.operator, rule.package_age.value)
}

# package_age_rule only ever uses "<".
num_compare(a, "<", b) := a < b
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
[
  {
    "uuid": "65544df05cc9ad50c48e2201",
    "packageName": "left-pad",
    "packageLicense": [
      "MIT"
    ],
    "packageVersion": "1.3.1",
    "purl": "pkg:npm/left-pad@1.3.1",
    "packageAgeDays": 30
  }
]
```

## Terraform and Workspace

- Example: `tfplan-cost-total` (Terraform Plan Cost - Total Cost Estimate). Ensuring that a Terraform plans total cost does not exceed the specified amount.
- Type: `terraformPlanCost`. Actions: `afterTerraformPlan`. Package: `terraform_plan_cost`.
- Entity reference: [entity-terraform.md](entity-terraform.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
package terraform_plan_cost

import rego.v1

deny contains msg if {
	to_number(input.TotalMonthlyCost) > 100
	msg := "The total monthly costs exceeds $100."
}
```

Rego v0:

```rego v0
package terraform_plan_cost

deny[msg] {
    to_number(input.TotalMonthlyCost) > 100 
    msg := "The total monthly costs exceeds $100."
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
{
  "Currency": "USD",
  "Diff": {
    "aws_instance": {
      "CurrentMonthlyCost": "99.00",
      "DiffMonthlyCost": "99.00",
      "PercentageChangeMonthlyCost": 100,
      "PreviousMonthlyCost": "0.00",
      "Diff": [
        {
          "CurrentMonthlyCost": "99.00",
          "DiffMonthlyCost": "99.00",
          "Name": "aws_instance.main1",
          "PercentageChangeMonthlyCost": 100,
          "PreviousMonthlyCost": "0.00",
          "Subresources": {
            "Instance usage (Linux/UNIX, on-demand, t2.micro \u2192 t2.medium)": {
              "CurrentMonthlyCost": "99.00",
              "DiffMonthlyCost": "99.00",
              "PercentageChangeMonthlyCost": 100,
              "PreviousMonthlyCost": "0.00"
            }
          }
        }
      ]
    }
  },
  "DiffTotalMonthlyCost": "99.00",
  "PastTotalMonthlyCost": "0.00",
  "PercentageChangeTotalMonthlyCost": 100,
  "TotalMonthlyCost": "99.00",
  "metadata": {
    "action": "afterTerraformPlan",
    "principalIdentifier": "",
    "principalType": "",
    "projectMetadata": {
      "description": "",
      "identifier": "project",
      "modules": [
        "CD"
      ],
      "name": "project",
      "orgIdentifier": "default",
      "tags": {}
    },
    "timestamp": 1715866302,
    "type": "terraformPlanCost"
  }
}
```

## GitOps Application

- Example: `gitops-application-required-labels` (GitOps Application - Require Service and Environment Labels). Ensures that GitOps Applications have the required harness.io/serviceRef and harness.io/envRef labels before syncing. These labels link applications to Harness Services and Environments for deployment tracking.
- Type: `gitopsApplication`. Actions: `onsave`, `onsync`. Package: `gitopsApplication`.
- Entity reference: [entity-gitops.md](entity-gitops.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added.
- On the sample input below, v0 and v1 give the same result: deny: "Application 'my-gitops-application' is missing required label 'harness.io/envRef'. Please add the Harness Environment reference label to track deployments.".

Rego v1:

```rego
# Policy to enforce that GitOps Applications have required Harness Service and Environment labels
# These labels (harness.io/serviceRef and harness.io/envRef) are used to link GitOps Applications
# to Harness Services and Environments for tracking deployments and governance.
#
# This policy should be applied with action "onsync" to enforce labels before syncing.

package gitopsApplication

import rego.v1

# Deny sync if the Service label (harness.io/serviceRef) is missing
deny contains msg if {
	not input.gitopsApplication.app.metadata.labels["harness.io/serviceRef"]
	msg := sprintf("Application '%s' is missing required label 'harness.io/serviceRef'. Please add the Harness Service reference label to track deployments.", [input.gitopsApplication.name])
}

# Deny sync if the Service label is empty
deny contains msg if {
	input.gitopsApplication.app.metadata.labels["harness.io/serviceRef"] == ""
	msg := sprintf("Application '%s' has an empty 'harness.io/serviceRef' label. Please provide a valid Harness Service identifier.", [input.gitopsApplication.name])
}

# Deny sync if the Environment label (harness.io/envRef) is missing
deny contains msg if {
	not input.gitopsApplication.app.metadata.labels["harness.io/envRef"]
	msg := sprintf("Application '%s' is missing required label 'harness.io/envRef'. Please add the Harness Environment reference label to track deployments.", [input.gitopsApplication.name])
}

# Deny sync if the Environment label is empty
deny contains msg if {
	input.gitopsApplication.app.metadata.labels["harness.io/envRef"] == ""
	msg := sprintf("Application '%s' has an empty 'harness.io/envRef' label. Please provide a valid Harness Environment identifier.", [input.gitopsApplication.name])
}
```

Rego v0:

```rego v0
# Policy to enforce that GitOps Applications have required Harness Service and Environment labels
# These labels (harness.io/serviceRef and harness.io/envRef) are used to link GitOps Applications
# to Harness Services and Environments for tracking deployments and governance.
#
# This policy should be applied with action "onsync" to enforce labels before syncing.

package gitopsApplication

# Deny sync if the Service label (harness.io/serviceRef) is missing
deny[msg] {
    not input.gitopsApplication.app.metadata.labels["harness.io/serviceRef"]
    msg := sprintf("Application '%s' is missing required label 'harness.io/serviceRef'. Please add the Harness Service reference label to track deployments.", [input.gitopsApplication.name])
}

# Deny sync if the Service label is empty
deny[msg] {
    input.gitopsApplication.app.metadata.labels["harness.io/serviceRef"] == ""
    msg := sprintf("Application '%s' has an empty 'harness.io/serviceRef' label. Please provide a valid Harness Service identifier.", [input.gitopsApplication.name])
}

# Deny sync if the Environment label (harness.io/envRef) is missing
deny[msg] {
    not input.gitopsApplication.app.metadata.labels["harness.io/envRef"]
    msg := sprintf("Application '%s' is missing required label 'harness.io/envRef'. Please add the Harness Environment reference label to track deployments.", [input.gitopsApplication.name])
}

# Deny sync if the Environment label is empty
deny[msg] {
    input.gitopsApplication.app.metadata.labels["harness.io/envRef"] == ""
    msg := sprintf("Application '%s' has an empty 'harness.io/envRef' label. Please provide a valid Harness Environment identifier.", [input.gitopsApplication.name])
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened; keys the policy does not read were dropped.

```json
{
  "gitopsApplication": {
    "name": "my-gitops-application",
    "app": {
      "metadata": {
        "name": "my-gitops-application",
        "labels": {
          "harness.io/serviceRef": "my_service_id"
        }
      },
      "spec": {
        "syncPolicy": {
          "syncOptions": [
            "CreateNamespace=true"
          ]
        }
      },
      "status": {
        "sync": {
          "status": "Synced",
          "revision": "abc123def456"
        }
      }
    }
  },
  "metadata": {
    "action": "onsync",
    "projectMetadata": {
      "identifier": "your_project_id",
      "name": "Your Project Name",
      "modules": [
        "CD"
      ]
    }
  }
}
```

## Database DevOps

- Example: `db-prevent-permission-grants` (Database - Prevent permission grants). Prevents granting permissions (GRANT statements and equivalent role membership or privilege escalation statements).
- Type: `custom`. Actions: `onstep`. Package: `db_sql`.
- Entity reference: [entity-database.md](entity-database.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; `import rego.v1` is added; other partial set rules (`statements`) use `contains ... if`; functions gain `if`.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
package db_sql

import rego.v1

# Statements matching any of these patterns are denied, for every database type.
# Patterns are matched case-insensitively and across newlines, after comments are
# stripped and each element of sqlStatements is split on ";". They are anchored to
# the start of a statement (or Oracle EXECUTE IMMEDIATE) to avoid matching text in
# string literals.
grant_rules := [{"regex": [
	`(?is)(?:^\s*|\bexecute\s+immediate\s+['"]\s*)grant\b.+\bto\b`,
	`(?is)^\s*(?:exec|execute)\s+(?:\w+\.)*sp_add(?:srv)?rolemember\b`,
	`(?is)^\s*alter\s+(?:server\s+)?role\b.+\badd\s+member\b`,
	`(?is)^\s*(?:alter|create)\s+(?:role|user|group)\b.+\b(?:superuser|createrole|createdb|replication|bypassrls)\b`,
]}]

deny contains msg if {
	rule := grant_rules[_]
	pattern := rule.regex[_]
	statement := statements[_]
	regex.match(pattern, statement)
	msg := sprintf("granting permissions is not permitted. Statement: '%s'", [trim_space(statement)])
}

statements contains s if {
	s := split(strip_comments(input.sqlStatements[_]), ";")[_]
}

# Removes comments. MySQL executable comments (/*! ... */) are unwrapped, not removed.
strip_comments(sql) := out if {
	unwrapped := regex.replace(sql, `/\*!\d*`, " ")
	no_block := regex.replace(regex.replace(unwrapped, `(?s)/\*.*?\*/`, " "), `\*/`, " ")
	no_line := regex.replace(no_block, `--[^\n]*`, " ")
	out := regex.replace(no_line, `(?m)^[ \t]*#[^\n]*`, " ")
}
```

Rego v0:

```rego v0
package db_sql

# Statements matching any of these patterns are denied, for every database type.
# Patterns are matched case-insensitively and across newlines, after comments are
# stripped and each element of sqlStatements is split on ";". They are anchored to
# the start of a statement (or Oracle EXECUTE IMMEDIATE) to avoid matching text in
# string literals.
grant_rules := [{"regex": [
	`(?is)(?:^\s*|\bexecute\s+immediate\s+['"]\s*)grant\b.+\bto\b`,
	`(?is)^\s*(?:exec|execute)\s+(?:\w+\.)*sp_add(?:srv)?rolemember\b`,
	`(?is)^\s*alter\s+(?:server\s+)?role\b.+\badd\s+member\b`,
	`(?is)^\s*(?:alter|create)\s+(?:role|user|group)\b.+\b(?:superuser|createrole|createdb|replication|bypassrls)\b`,
]}]

deny[msg] {
	rule := grant_rules[_]
	pattern := rule.regex[_]
	statement := statements[_]
	regex.match(pattern, statement)
	msg := sprintf("granting permissions is not permitted. Statement: '%s'", [trim_space(statement)])
}

statements[s] {
	s := split(strip_comments(input.sqlStatements[_]), ";")[_]
}

# Removes comments. MySQL executable comments (/*! ... */) are unwrapped, not removed.
strip_comments(sql) = out {
	unwrapped := regex.replace(sql, `/\*!\d*`, " ")
	no_block := regex.replace(regex.replace(unwrapped, `(?s)/\*.*?\*/`, " "), `\*/`, " ")
	no_line := regex.replace(no_block, `--[^\n]*`, " ")
	out := regex.replace(no_line, `(?m)^[ \t]*#[^\n]*`, " ")
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
{
  "dbInstance": {
    "dbConnectionUrl": "jdbc:postgresql://myhost:5432/mydb",
    "identifier": "my_db_instance",
    "name": "My Database",
    "tags": {
      "team": "platform",
      "env": "production"
    },
    "type": "jdbc:postgresql"
  },
  "dbSchema": {
    "identifier": "my_schema",
    "name": "public"
  },
  "sqlStatements": [
    "CREATE TABLE users (id INT PRIMARY KEY, name VARCHAR(100))"
  ]
}
```

## Upstream Firewall

- Example: `upstream-firewall-cvss-threshold` (Upstream Firewall - CVSS Threshold). Fail if any CVE CVSS base score exceeds a configured threshold.
- Type: `upstreamProxy`. Actions: `onEvaluation`. Package: `upstreamFirewall`.
- Entity reference: [entity-upstream-firewall.md](entity-upstream-firewall.md)
- What changed: `deny[msg] {` becomes `deny contains msg if {`; the `future.keywords` imports are replaced by `import rego.v1`; other partial set rules (`violations`) use `contains ... if`.
- On the sample input below, v0 and v1 give the same result: passes (no deny or warn).

Rego v1:

```rego
package upstreamFirewall

import rego.v1

cvss_threshold := 9.0

violations_list := [v |
	pkg := input[p]
	cve := pkg.cves[i]
	score := cve.impact.base_score
	score > cvss_threshold
	severity := cve.impact.base_severity

	v := {
		"CVE ID": cve.id,
		"CVSS Score": sprintf("%v (%s)", [score, severity]),
		"Category": "Security",
		"Policy Threshold": cvss_threshold,
		"message": sprintf("CVE '%s' (CVSS %v) exceeds threshold %v for package '%s'", [cve.id, score, cvss_threshold, pkg.purl]),
	}
]

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny contains msg if {
	item := violations[i]
	msg := item.message
}

violations contains v if {
	count(violations_list) > 0
	v := violations_list[0]
}
```

Rego v0:

```rego v0
package upstreamFirewall

import future.keywords.in
import future.keywords.if

cvss_threshold := 9.0

violations_list := [v |
  pkg := input[p]
  cve := pkg.cves[i]
  score := cve.impact.base_score
  score > cvss_threshold
  severity := cve.impact.base_severity

  v := {
    "CVE ID": cve.id,
    "CVSS Score": sprintf("%v (%s)", [score, severity]),
    "Category": "Security",
    "Policy Threshold": cvss_threshold,
    "message": sprintf("CVE '%s' (CVSS %v) exceeds threshold %v for package '%s'", [cve.id, score, cvss_threshold, pkg.purl]),
  }
]

#### DO NOT CHANGE THE FOLLOWING SCRIPT ####

deny[msg] {
  item := violations[i]
  msg := item.message
}

violations[v] {
  count(violations_list) > 0
  v := violations_list[0]
}
```

Sample input. Trimmed: arrays cut to the first element and long strings shortened.

```json
[
  {
    "purl": "pkg:npm/react@17.2.3",
    "licenses": [
      "MIT"
    ],
    "cves": [
      {
        "id": "CVE-2022-12345",
        "description": "Improper input sanitization in React development server could allow cross-sit...",
        "impact": {
          "vector_string": "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N",
          "base_score": 3.1,
          "base_severity": "MEDIUM",
          "cvss_version": "3.1",
          "cvss_type": "CVSSv3"
        },
        "published_date": "2025-04-18",
        "last_modified_date": "2023-01-10",
        "reference_identifiers": [
          {
            "id": "https://nvd.nist.gov/vuln/detail/CVE-2022-12345",
            "type": "NVD"
          }
        ]
      }
    ],
    "current_version_release_date": "2021-03-22",
    "latest_version_release_date": "2024-11-15",
    "critical_vulnerabilities": "0",
    "high_vulnerabilities": "1",
    "medium_vulnerabilities": "2",
    "low_vulnerabilities": "3",
    "info_vulnerabilities": "1"
  }
]
```
