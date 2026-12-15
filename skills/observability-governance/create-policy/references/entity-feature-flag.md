# Feature Flag / FME Policies

## Entity Types Covered

Package names follow the official policy-mgmt examples.

- `featureFlag` — FME feature flags (package: `fme_feature_flags`)
- `featureFlagDefinition` — FME feature flag definitions (package: `fme_feature_flag_definitions`)
- `fmeEnvironment` — FME environments (package: `fme_environments`)
- `fmeSegment` — FME segments (package: `fme_segments`)
- `fmeSegmentDefinition` — FME segment definitions (package: `fme_segment_definitions`)
- `flag` — Legacy feature flags (package: `feature_flags`)

All of these use action `onsave`. FME experiments (`experiment`) and metrics (`metric`) are in [policy-set-types.md](policy-set-types.md).

Fields marked `(unverified)` are not in the policy-mgmt sample inputs. Confirm them with a dry run before a policy depends on them.

---

## featureFlag Schema

```
input.featureFlag.id
input.featureFlag.name
input.featureFlag.description
input.featureFlag.tags[i]                   # array of strings, e.g. "owner:alice@example.com"
input.featureFlag.status                    # (unverified) "ACTIVE", "ARCHIVED", etc.
input.featureFlag.lastTrafficDate           # (unverified) RFC 3339 timestamp

# Context sent with every FME type
input.context.pipelineExecution.pipelineIdentifier
input.context.pipelineExecution.executionId
input.context.featureFlagDefinitions[i].environment.name    # featureFlag only: the flag's definitions
input.context.featureFlagDefinitions[i].environment.type
input.context.featureFlagDefinitions[i].status
input.context.featureFlagDefinitions[i].killed
input.context.featureFlagDefinitions[i].treatments[j]

# Entity metadata sent with every FME type
input.entityMetadata.actor.type             # "user"
input.entityMetadata.actor.id
input.entityMetadata.project.id
input.entityMetadata.trafficType.id
input.entityMetadata.trafficType.name
input.entityMetadata.owners[i].id
input.entityMetadata.owners[i].ownerType    # "team", "user"
input.entityMetadata.owners[i].ownerId
input.entityMetadata.owners[i].ownerName    # optional; read with object.get
input.entityMetadata.changeTrigger          # "create" or "update" in samples; examples also check "delete" and "archive"
```

## Example 1: Naming convention enforcement

**Scenario:** Feature flag names must start with `ff_` and use only lowercase letters, numbers, underscores.

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
	not regex.match("^ff_[a-z]+[a-z0-9_]*$", input.featureFlag.name)
	msg := sprintf("FME Feature Flag name '%s' must start with 'ff_' and contain only lowercase letters, numbers, and underscores", [input.featureFlag.name])
}

deny contains msg if {
	count(input.featureFlag.name) < 5
	msg := sprintf("FME Feature Flag name '%s' is too short (minimum 5 characters)", [input.featureFlag.name])
}

deny contains msg if {
	count(input.featureFlag.name) > 100
	msg := sprintf("FME Feature Flag name '%s' is too long (maximum 100 characters)", [input.featureFlag.name])
}
```

## Example 2: Required tags

**Scenario:** Feature flags must have owner, team, service, and component tags.

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
	count(input.featureFlag.tags) == 0
	msg := sprintf("FME Feature Flag '%s' must have at least one tag", [input.featureFlag.name])
}

deny contains msg if {
	not contains_required_tag("owner")
	msg := sprintf("FME Feature Flag '%s' must have an 'owner' tag", [input.featureFlag.name])
}

deny contains msg if {
	not contains_required_tag("team")
	msg := sprintf("FME Feature Flag '%s' must have a 'team' tag", [input.featureFlag.name])
}

deny contains msg if {
	not contains_required_tag("service")
	msg := sprintf("FME Feature Flag '%s' must have a 'service' tag", [input.featureFlag.name])
}

contains_required_tag(tag_name) if {
	some i
	contains(input.featureFlag.tags[i], tag_name)
}

warn contains msg if {
	input.featureFlag.description == ""
	msg := sprintf("FME Feature Flag '%s' should have a description", [input.featureFlag.name])
}
```

## Example 3: Team ownership enforcement

**Scenario:** Feature flags must have at least one owner and all owners must be teams (not individual users).

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
	count(input.entityMetadata.owners) == 0
	msg := sprintf("FME Feature Flag '%s' must have at least one owner", [input.featureFlag.name])
}

deny contains msg if {
	some i
	owner := input.entityMetadata.owners[i]
	owner.ownerType == "user"
	owner_name := object.get(owner, "ownerName", owner.ownerId)
	msg := sprintf("FME Feature Flag '%s' has an individual user owner '%s'. Owners must be teams, not individual users", [input.featureFlag.name, owner_name])
}
```

---

## featureFlagDefinition Schema

A definition is a flag's configuration in one environment.

```
input.featureFlagDefinition.id
input.featureFlagDefinition.name
input.featureFlagDefinition.environment.name          # e.g. "production"
input.featureFlagDefinition.environment.type
input.featureFlagDefinition.status
input.featureFlagDefinition.killed                    # boolean
input.featureFlagDefinition.trafficAllocation         # number
input.featureFlagDefinition.treatments[i].name        # e.g. "on", "off"
input.featureFlagDefinition.treatments[i].description
input.featureFlagDefinition.treatments[i].defaultTreatment   # boolean, true on the default treatment
input.featureFlagDefinition.treatments[i].baseline           # boolean
input.featureFlagDefinition.defaultAllocation[i].treatment
input.featureFlagDefinition.defaultAllocation[i].size
input.featureFlagDefinition.definition                # targeting rules
input.featureFlagDefinition.dependents
input.context.pipelineExecution
input.entityMetadata                                   # same structure as featureFlag
```

There is no top-level `defaultTreatment` or `environmentName`. Use `treatments[i].defaultTreatment` and `environment.name`.

## Example 4: Definition validation

**Scenario:** Definitions need `on` and `off` treatments with descriptions, and `off` must be the default. Source: policy-mgmt `examples/fme-feature-flag-definition-validation`.

```rego
package fme_feature_flag_definitions

import rego.v1

# Deny feature flag definitions without at least 2 treatments
deny contains msg if {
	count(input.featureFlagDefinition.treatments) < 2
	msg := sprintf("FME Feature Flag Definition '%s' must have at least 2 treatments", [input.featureFlagDefinition.name])
}

# Deny feature flag definitions without 'on' treatment
deny contains msg if {
	not has_treatment("on")
	msg := sprintf("FME Feature Flag Definition '%s' must have an 'on' treatment", [input.featureFlagDefinition.name])
}

# Deny feature flag definitions without 'off' treatment
deny contains msg if {
	not has_treatment("off")
	msg := sprintf("FME Feature Flag Definition '%s' must have an 'off' treatment", [input.featureFlagDefinition.name])
}

# Helper to check if a treatment exists
has_treatment(treatment_name) if {
	some i
	input.featureFlagDefinition.treatments[i].name == treatment_name
}

# Deny treatments with empty or missing descriptions
deny contains msg if {
	some i
	treatment := input.featureFlagDefinition.treatments[i]
	description := object.get(treatment, "description", "")
	description == ""
	msg := sprintf("FME Feature Flag Definition '%s' treatment '%s' must have a non-empty description", [input.featureFlagDefinition.name, treatment.name])
}

# Deny feature flag definitions where default treatment is not 'off'
deny contains msg if {
	some i
	treatment := input.featureFlagDefinition.treatments[i]
	treatment.defaultTreatment == true
	treatment.name != "off"
	msg := sprintf("FME Feature Flag Definition '%s' must have 'off' as the default treatment, but '%s' is set as default", [input.featureFlagDefinition.name, treatment.name])
}
```

---

## fmeEnvironment Schema

```
input.fmeEnvironment.id
input.fmeEnvironment.name
input.fmeEnvironment.environmentType                         # e.g. "production"
input.fmeEnvironment.changeSettings.areApprovalsRequired     # boolean
input.fmeEnvironment.changeSettings.areApproversRestricted   # boolean
input.fmeEnvironment.changeSettings.areKillsAllowedWithoutApproval
input.fmeEnvironment.changeSettings.approvers[i].id
input.fmeEnvironment.changeSettings.approvers[i].type
input.fmeEnvironment.changeSettings.approvalsSkippableBy[i]
input.context.pipelineExecution
input.entityMetadata                        # same structure as featureFlag
```

## Example 5: FME environment naming

```rego
package fme_environments

import rego.v1

deny contains msg if {
	not regex.match("^[a-z][a-z0-9_]*$", input.fmeEnvironment.name)
	msg := sprintf("FME Environment name '%s' must start with lowercase letter and contain only lowercase letters, numbers, and underscores", [input.fmeEnvironment.name])
}
```

---

## fmeSegment Schema

```
input.fmeSegment.id
input.fmeSegment.name
input.fmeSegment.description
input.fmeSegment.segmentType                # e.g. "standard_segment"
input.fmeSegment.status
input.fmeSegment.tags[i]
input.fmeSegment.trafficType.id
input.fmeSegment.trafficType.name
input.context.pipelineExecution
input.entityMetadata                        # same structure as featureFlag
```

## fmeSegmentDefinition Schema

A segment definition is a segment's configuration in one environment.

```
input.fmeSegmentDefinition.id
input.fmeSegmentDefinition.name
input.fmeSegmentDefinition.description
input.fmeSegmentDefinition.environment.name
input.fmeSegmentDefinition.environment.type
input.fmeSegmentDefinition.segmentType
input.fmeSegmentDefinition.status
input.fmeSegmentDefinition.trafficType.name
input.fmeSegmentDefinition.currentKeyCount
input.fmeSegmentDefinition.addingKeyCount
input.fmeSegmentDefinition.excludedKeys
input.fmeSegmentDefinition.excludedSegments[i].name
input.fmeSegmentDefinition.excludedSegments[i].type
input.fmeSegmentDefinition.definition[i].condition.combiner
input.fmeSegmentDefinition.definition[i].condition.matchers
input.context.pipelineExecution
input.entityMetadata                        # same structure as featureFlag
```

Official examples: `fme-segment-naming`, `fme-segment-definition-validation`, and `fme-segment-definition-exclude-high-priority` in policy-mgmt `examples/`.

---

## Legacy Flag Schema

`envProperties` is an **array** with one entry per environment.

```
input.flag.identifier
input.flag.name
input.flag.description
input.flag.kind                            # "boolean", "multivariate"
input.flag.owner[i]                        # owner emails
input.flag.tags[i]
input.flag.project
input.flag.variations[i].identifier
input.flag.variations[i].name
input.flag.variations[i].value
input.flag.defaultOnVariation
input.flag.defaultOffVariation
input.flag.envProperties[i].environment    # e.g. "production"
input.flag.envProperties[i].state          # "on", "off"
input.flag.envProperties[i].rules[j]
input.flag.envProperties[i].defaultServe.variation
input.flag.envProperties[i].offVariation
input.flag.services[i].identifier
input.flag.services[i].name
input.metadata.action                      # e.g. "oncreate"
input.metadata.user.email
input.metadata.userGroups[i]
```

## Example 6: Legacy flag defaults

```rego
package feature_flags

import rego.v1

deny contains msg if {
	input.flag.defaultOnVariation != "false"
	msg := sprintf("flag '%s' on-variation must be 'false'", [input.flag.name])
}

deny contains msg if {
	input.flag.defaultOffVariation != "false"
	msg := sprintf("flag '%s' off-variation must be 'false'", [input.flag.name])
}
```

## Example 7: Require description before save (FME)

**Scenario:** Feature flags must have a non-empty description. Skip validation during deletion.

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
  input.entityMetadata.changeTrigger != "delete"
  not input.featureFlag.description
  msg := sprintf(
    "Feature flag '%s' must include a description before it can be saved",
    [input.featureFlag.name]
  )
}

deny contains msg if {
  input.entityMetadata.changeTrigger != "delete"
  input.featureFlag.description == ""
  msg := sprintf(
    "Feature flag '%s' must include a non-empty description",
    [input.featureFlag.name]
  )
}
```

## Example 8: Require owner for active flags (FME)

**Scenario:** Active feature flags cannot exist without an assigned owner.

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
  input.featureFlag.status == "ACTIVE"
  count(input.entityMetadata.owners) == 0
  msg := sprintf(
    "Feature flag '%s' cannot be active without an assigned owner",
    [input.featureFlag.name]
  )
}
```

## Example 9: Enforce Jira ticket in flag name (FME)

**Scenario:** New feature flag names must start with a valid Jira ticket prefix.

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
  input.entityMetadata.changeTrigger == "create"
  not regex.match("^FME-[0-9]+-.*", input.featureFlag.name)
  msg := sprintf(
    "Feature flag name '%s' must start with a valid Jira ticket (for example, FME-1234-*)",
    [input.featureFlag.name]
  )
}
```

## Example 10: Prevent archiving flags with recent traffic (FME)

**Scenario:** Feature flags that received traffic within the last 24 hours cannot be archived.

```rego
package fme_feature_flags

import rego.v1

deny contains msg if {
  input.entityMetadata.changeTrigger == "archive"
  last_traffic_ns := time.parse_rfc3339_ns(input.featureFlag.lastTrafficDate)
  now_ns := time.now_ns()
  one_day_ns := 24 * 60 * 60 * 1000000000
  now_ns - last_traffic_ns < one_day_ns
  msg := sprintf(
    "Feature flag '%s' cannot be archived because it received traffic within the last 24 hours (last traffic: %s)",
    [input.featureFlag.name, input.featureFlag.lastTrafficDate]
  )
}
```

---

## Example 11: Production/stage sync check (Legacy)

**Scenario:** A flag cannot be enabled in production if it is disabled in stage.

```rego
package feature_flags

import rego.v1

deny contains msg if {
  prod := input.flag.envProperties[_]
  prod.environment == "production"
  prod.state == "on"
  stage := input.flag.envProperties[_]
  stage.environment == "stage"
  stage.state == "off"
  msg := sprintf("Flag '%s' cannot be enabled in 'production' because it is disabled in 'stage'", [input.flag.name])
}
```

## Example 12: Boolean type enforcement (Legacy)

**Scenario:** Flags must be of boolean type only.

```rego
package feature_flags

import rego.v1

deny contains msg if {
  input.flag.kind != "boolean"
  msg := sprintf("Flag '%s' isn't of type 'boolean'", [input.flag.name])
}
```

## Example 13: Jira ticket naming (Legacy)

**Scenario:** Flag names must contain a Jira ticket number.

```rego
package feature_flags

import rego.v1

deny contains msg if {
  not regex.match("[FFM|OPA|CI|CD]+[-][1-9][0-9]?", input.flag.name)
  msg := sprintf("Flag name '%s' doesn't contain a Jira ticket number", [input.flag.name])
}
```

## Sample featureFlag JSON

From policy-mgmt `examples/fme-feature-flag-required-tags`, trimmed: arrays cut to the first element.

```json
{
  "featureFlag": {
    "id": "5f8d9a1b2c3d4e5f6a7b8c9e",
    "name": "ff_new_dashboard_ui",
    "description": "Enable the redesigned dashboard interface",
    "tags": [
      "owner:alice@example.com"
    ]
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
            "description": "Enable redesigned dashboard",
            "name": "on"
          }
        ]
      }
    ]
  },
  "entityMetadata": {
    "actor": {
      "id": "user_alice_001",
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
      "id": "ws_frontend_001"
    },
    "trafficType": {
      "id": "tt_user_001",
      "name": "user"
    }
  }
}
```
