# Policy Set Types and Actions

A policy set has one `type` (the entity it evaluates) and one `action` (the event that triggers it). The API accepts only the pairs below. The table comes from policy-mgmt `ValidPolicySetTypeActions` and the UI labels.

## Rules

- Pick `type` and `action` only from this table. Never guess.
- If the API returns `invalid action '...' for policy set type '...'. Valid actions are: [...]`, use one of the listed values and retry once.
- If it returns `invalid policy set type`, look the type up here. Do not try variants such as `firewall` or `upstream_firewall`.
- The policy dry run (`harness_execute` with `action: "dry_run"`) takes the same `type` values.

## Types and Actions

| API type | UI label | Allowed actions | Entity reference | Example group |
|---|---|---|---|---|
| `pipeline` | Pipeline | `onrun`, `onsave`, `onstepstart` | [entity-pipeline.md](entity-pipeline.md) | [Pipeline](paired-examples.md#pipeline) |
| `flag` | Feature Flag | `onsave` | [entity-feature-flag.md](entity-feature-flag.md) | [Feature Flag and FME](paired-examples.md#feature-flag-and-fme) |
| `connector` | Connector | `onsave` | [entity-connector.md](entity-connector.md) | - |
| `secret` | Secret | `onsave` | [entity-secret.md](entity-secret.md) | - |
| `custom` | Custom | `onstep` | [entity-database.md](entity-database.md) | [Database DevOps](paired-examples.md#database-devops) |
| `template` | Template | `onsave` | [entity-template.md](entity-template.md) | [Template](paired-examples.md#template) |
| `workspace` | Workspace | `onsave` | [entity-terraform.md](entity-terraform.md) | [Terraform and Workspace](paired-examples.md#terraform-and-workspace) |
| `terraformPlan` | Terraform Plan | `afterTerraformPlan` | [entity-terraform.md](entity-terraform.md) | [Terraform and Workspace](paired-examples.md#terraform-and-workspace) |
| `terraformPlanCost` | Terraform Plan Cost | `afterTerraformPlan` | [entity-terraform.md](entity-terraform.md) | [Terraform and Workspace](paired-examples.md#terraform-and-workspace) |
| `terraformState` | Terraform State | `afterTerraformPlan`, `afterTerraformApply` | [entity-terraform.md](entity-terraform.md) | [Terraform and Workspace](paired-examples.md#terraform-and-workspace) |
| `sbom` | SBOM | `onstep` | [entity-sbom.md](entity-sbom.md) | [SBOM](paired-examples.md#sbom) |
| `securityTests` | Security Tests | `onstep` | [entity-security-tests.md](entity-security-tests.md) | [Security Tests](paired-examples.md#security-tests) |
| `serviceAccount` | Service Account | `onsave` | - | - |
| `apiKey` | API Key | `onsave` | - | - |
| `token` | Token | `onsave` | - | - |
| `repository` | Repository | `onsave` | [entity-code-repository.md](entity-code-repository.md) | - |
| `service` | Service | `onsave`, `onrun` | [entity-service-env-infra.md](entity-service-env-infra.md) | [Service, Environment, Infrastructure](paired-examples.md#service-environment-infrastructure) |
| `environment` | Environment | `onsave`, `onrun` | [entity-service-env-infra.md](entity-service-env-infra.md) | [Service, Environment, Infrastructure](paired-examples.md#service-environment-infrastructure) |
| `infrastructure` | Infrastructure | `onsave`, `onrun` | [entity-service-env-infra.md](entity-service-env-infra.md) | [Service, Environment, Infrastructure](paired-examples.md#service-environment-infrastructure) |
| `override` | Override | `onsave` | [entity-override.md](entity-override.md) | [Override](paired-examples.md#override) |
| `variable` | Variable | `onsave` | [entity-variable.md](entity-variable.md) | [Variable](paired-examples.md#variable) |
| `registry` | Registry | `onsave` | - | - |
| `featureFlag` | FME Feature Flag | `onsave` | [entity-feature-flag.md](entity-feature-flag.md) | [Feature Flag and FME](paired-examples.md#feature-flag-and-fme) |
| `featureFlagDefinition` | FME Feature Flag Definition | `onsave` | [entity-feature-flag.md](entity-feature-flag.md) | [Feature Flag and FME](paired-examples.md#feature-flag-and-fme) |
| `fmeEnvironment` | FME Environment | `onsave` | [entity-feature-flag.md](entity-feature-flag.md) | [Feature Flag and FME](paired-examples.md#feature-flag-and-fme) |
| `fmeSegment` | FME Segment | `onsave` | [entity-feature-flag.md](entity-feature-flag.md) | [Feature Flag and FME](paired-examples.md#feature-flag-and-fme) |
| `fmeSegmentDefinition` | FME Segment Definition | `onsave` | [entity-feature-flag.md](entity-feature-flag.md) | [Feature Flag and FME](paired-examples.md#feature-flag-and-fme) |
| `upstreamProxy` | Upstream Proxy | `onEvaluation` | [entity-upstream-firewall.md](entity-upstream-firewall.md) | [Upstream Firewall](paired-examples.md#upstream-firewall) |
| `gitopsApplication` | GitOps Application | `onsave`, `onsync` | [entity-gitops.md](entity-gitops.md) | [GitOps Application](paired-examples.md#gitops-application) |
| `experiment` | FME Experiment | `onsave` | - | - |
| `idpEntity` | IDP Entity | `onsave` | - | - |
| `aiAgent` | AI Agent | `onsave` | - | - |
| `awsCdkSynth` | AWS CDK Synth | `afterAWSCDKSynth` | - | - |
| `ansiblePlaybook` | Ansible Playbook | `onsave` | - | - |
| `ansibleInventory` | Ansible Inventory | `onsave` | - | - |
| `attestation` | Attestation | `onstep` | - | - |
| `userGroup` | User Group | `onsave` | - | - |
| `user` | User | `onsave` | - | - |
| `release` | Release | `onrun` | - | - |
| `releaseGroup` | Release Group | `onsave` | - | - |
| `process` | Process | `onsave`, `onrun` | - | - |
| `activity` | Activity | `onsave` | - | - |
| `serviceMapping` | Service Mapping | `onsave` | - | - |
| `arVersion` | Artifact Registry Version | `onupload` | - | - |
| `metric` | FME Metric | `onsave` | - | - |

Action values are case-sensitive: `onEvaluation`, `afterTerraformPlan`, `afterTerraformApply`, and `afterAWSCDKSynth` are camelCase; the rest are lowercase.

## Synonyms

| The user says | Use |
|---|---|
| Dependency Firewall, Upstream Firewall, Upstream Proxy | type `upstreamProxy`, action `onEvaluation` |
| FME feature flag | `featureFlag` |
| Legacy Harness feature flag (FF) | `flag` |
| Artifact Registry version, artifact upload | type `arVersion`, action `onupload` |
| DB DevOps, database migration | type `custom`, action `onstep` |
| STO scan step | `securityTests` |
| SBOM enforcement | policy set type `sbom`, action `onstep`; the policies inside use `sbom_enforcement` |

## Create a Policy Set

```
Call MCP tool: harness_create
Parameters:
  resource_type: "policy_set"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<policy_set_id>"
    name: "<policy set name>"
    type: "<API type from the table>"
    action: "<allowed action for that type>"
    enabled: true
    policies:
      - identifier: "<policy_id>"
        severity: "error"
```

- `severity` is `error` (deny) or `warning` (warn only). `variable` policy sets accept only `error`.
- A policy saved at a higher scope than the set is referenced with a prefix: `account.<policy_id>` or `org.<policy_id>`.
- Then `harness_get` the policy set (`resource_type: "policy_set"`) and confirm `enabled` is `true` and the policies are listed.

## Types Without an Entity Reference

These types have no entity reference in this skill. The fields come from the policy-mgmt sample inputs; the named examples are folders in policy-mgmt `examples/`. Before relying on a field, confirm it with a dry run or a real entity.

### activity
- Root: `input.activity`, plus `input.action` and `input.date`.
- Key fields: `activity.identifier`, `activity.type` (for example `"PIPELINE"`), `activity.pipeline`, `activity.gitDetails.store_type`.
- Examples: `activity-allowed-types`, `activity-git-not-inline`, `activity-naming` (package `release`).

### ansiblePlaybook
- Root: `input.playbook`.
- Key fields: `playbook.identifier`, `playbook.repository_connector`, `playbook.repository_branch`, `playbook.repository_path`.
- Example: `ansible-playbook-connector` (package `ansible_playbook`).

### ansibleInventory
- Root: `input.inventory`.
- Key fields: `inventory.identifier`, `inventory.type` (for example `"manual"`), `inventory.data.groups[]`, `inventory.tags[]`.
- Example: `ansible-inventory-type` (package `ansible_inventory`).

### arVersion
- Root: `input` (flat object).
- Key fields: `artifactName`, `packageType` (for example `"NUGET"`), `registryName`, `currentUploader.email`, `firstUploader.email`.
- Examples: `ar-version-banned-artifacts`, `ar-version-uploader-enforcement` (package `artifactRegistry`).

### awsCdkSynth
- Root: `input` (the synthesized CloudFormation template), plus `input.metadata`.
- Key fields: `Resources[name].Type` (for example `"AWS::S3::Bucket"`), `Resources[name].Properties`, `metadata.action`.
- Example: `awscdk-synth-s3-encryption` (package `aws_cdk_synth`).

### idpEntity
- Root: `input.idpEntity`.
- Key fields: `idpEntity.kind` (for example `"environmentblueprint"`), `idpEntity.spec.ttl`, `idpEntity.ttl_default_hours`, `idpEntity.ttl_max_hours`.
- Examples: `idp-entity-blueprint-max-ttl`, `idp-entity-blueprint-require-ttl`, `idp-entity-environment-max-ttl` (package `idpEntity`).

### process
- Root: `input.process`, plus `input.action` and `input.date`.
- Key fields: `process.identifier`, `process.gitDetails.repo`, `process.gitDetails.branch`, `process.directProcessExecution`.
- Examples: `process-approved-repo-branch`, `process-change-freeze`, `process-git-not-inline`, `process-naming`, `process-no-direct-execution` (package `release`).

### release
- Root: `input.release`, plus `input.action` and `input.date`.
- Key fields: `release.identifier`, `release.isAdHoc`, `release.status`, `release.releaseVersion`.
- Example: `release-disallow-adhoc` (package `release`).

### releaseGroup
- Root: `input.releaseGroup`, plus `input.action` and `input.date`.
- Key fields: `releaseGroup.identifier`, `releaseGroup.releaseVersion`, `releaseGroup.cadence.timezone`, `releaseGroup.cadence.frequency`.
- Example: `release-group-semver-timezone` (package `release`).

### experiment
- Root: `input.experiment` and `input.entityMetadata` (same shape as the FME types in entity-feature-flag.md).
- Key fields: `experiment.name`, `experiment.status`, `experiment.environment.name`, `experiment.keyMetrics[]`.
- Example: `experiment-naming` (package `fme_experiments`).

### metric
- Root: `input.metric` and `input.entityMetadata`.
- Key fields: `metric.name`, `metric.aggregation` (for example `"COUNT"`), `metric.tags[]`, `metric.trafficType.name`.
- Example: `metric-naming` (package `fme_metrics`).

### No sample input

`aiAgent`, `attestation`, `user`, `userGroup`, `serviceAccount`, `apiKey`, `token`, `registry`, `serviceMapping`: no sample input in policy-mgmt; call `harness_get` on a real entity or ask the user for a sample. Then confirm the paths with a dry run before saving.
