---
name: migrate-artifacts
description: >-
  Migrate CI pipeline artifact push/pull steps off JFrog Artifactory, Nexus, or other third-party
  registries onto Harness Artifact Registry (HAR). Scans pipeline YAML for dedicated vendor steps
  and Run-step scripts calling npm/docker/maven/pip/curl against a vendor URL, infers package type
  and direction, then rewrites each as a HAR step or script. Never creates or requests a raw token
  -- the user creates the HAR token, stores it as a Harness secret, and hands back only the secret
  identifier. Use when asked to migrate off JFrog/Nexus, switch a pipeline to HAR, or convert
  uploadToJfrog/uploadToNexus-style steps. Do NOT use for first-time registry setup with no prior
  vendor (onboard-artifact-registry), or for ongoing registry/policy configuration once already on
  HAR (manage-artifacts). Trigger phrases: migrate off jfrog, migrate off nexus, move to harness
  artifact registry, switch to HAR, replace artifactory, uploadToJfrog, uploadToNexus,
  DownloadNexusArtifact, ArtifactoryUpload to HAR.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp-v2
  summary: Migrate JFrog/Nexus artifact push/pull in CI pipelines to Harness Artifact Registry
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2)
---

# Migrate Artifacts

Find artifact upload/download usage against JFrog Artifactory, Sonatype Nexus, or other third-party
registries inside a CI pipeline's YAML, and rewrite it to use Harness Artifact Registry (HAR) instead.
This skill only moves existing usage; it does not do first-time AR onboarding
([onboard-artifact-registry](../onboard-artifact-registry/SKILL.md)) and does not own ongoing
registry/policy configuration ([manage-artifacts](../manage-artifacts/SKILL.md)) — it delegates
registry creation there and never duplicates its API calls.

## Instructions

### Step 1: Establish scope

Follow [scope-establishment.md](../../../references/scope-establishment.md) to confirm account/org/project
before any read or write.

### Step 2: Fetch the pipeline YAML

```
Call MCP tool: harness_get
Parameters:
  resource_type: "pipeline"
  resource_id: "<pipeline_identifier>"
  org_id: "<organization>"
  project_id: "<project>"
```

Detection is YAML-only — do not fetch or scan execution logs. The registry URL or step type is almost
always literal in the committed pipeline; logs only help for runtime-injected URLs, which is rare
enough not to justify the extra scan surface.

### Step 3: Scan for the three migration shapes

A single pipeline can contain any mix of these. Classify every hit before asking the user anything.
Vendors and their dedicated step types are not a fixed list — treat Shape A/B as a pattern to detect,
not a lookup against two hardcoded step types.

**Shape A — dedicated vendor upload step.** Any step whose `type` is not `HarUpload`/`Run` and whose
`spec.connectorRef` points at a connector for a third-party artifact vendor (Artifactory, Nexus, or
any other package-repository vendor Harness ships a dedicated step for). Known example today:
`ArtifactoryUpload` (`spec` has `connectorRef`, `sourcePath`, `target`, optional `uploadAsFlat`). This
is a publish (upload) action — infer direction from the step type name (`Upload`, `Publish`, `Push`)
or the connector it references. If you hit an unfamiliar vendor-specific step type, call
`harness_schema(resource_type: "pipeline")` or `harness_describe` for that step type to get its real
field names before assuming the `ArtifactoryUpload` field names apply — don't guess field names across
vendors.

**Shape B — dedicated vendor download step.** Any step whose `type` is not `Run`/`HarUpload` and whose
`spec.connectorRef` points at the same kind of third-party vendor connector, but pulls rather than
pushes. Known example today: `DownloadNexusArtifact`. This is a consume (download) action — infer from
the step type name (`Download`, `Fetch`, `Pull`). There is no equivalent dedicated HAR download step
for any vendor — see Step 7b, which applies the same way regardless of which vendor's dedicated step
it replaces.

**Shape C — Run-step script referencing a third-party registry.** No dedicated step type; the registry
usage is inline in a `Run` step's `command`/`script`. Look for:
- URLs/hosts: `*.jfrog.io`, `/artifactory/`, a Nexus host, `/repository/` (Nexus path convention)
- npm: `npm publish --registry <url>` / `npm install --registry <url>` or an inline `.npmrc` write
- docker: `docker login <jfrog/nexus host>`, `docker push/pull <jfrog/nexus host>/...`
- maven: `mvn deploy` with a `<distributionManagement>`/`-DaltDeploymentRepository` pointing at
  Artifactory/Nexus, or `mvn ... -s settings.xml` where the referenced server is Artifactory/Nexus
- pip: `pip install --index-url <url>` / `twine upload --repository-url <url>`
- raw curl: `curl -u ... -T <file> <jfrog/nexus url>` (Artifactory/Nexus REST upload pattern)

Each Shape C hit can be either direction (publish or consume) — infer from the command (`publish`,
`push`, `upload`, `-T`, `deploy` = publish; `install`, `pull`, `download`, `-O`/`-o` = consume).

### Step 4: Classify and confirm with the user

For every hit, report: step/line, shape (A/B/C), vendor (Artifactory, Nexus, or whichever connector
the step references), inferred package type (npm, docker, maven, pypi, nuget, generic, ...), and
direction (publish/consume). Package type can be inferred confidently for Shape C (the CLI tells you)
and for Shape B steps whose own spec names the package type (e.g. `DownloadNexusArtifact`). For Shape A
steps that have no package-type field on the step itself (e.g. `ArtifactoryUpload`), infer from
`target`'s file extension or path convention and flag it explicitly as inferred, not certain; ask the
user to confirm before moving on. Don't assume every Shape A/B vendor step exposes the same fields as
the known examples — check the actual step's fields first.

Ask which of the reported hits the user wants migrated — do not assume "all of them."

### Step 5: Registry selection

For each hit being migrated, confirm the target HAR registry:

```
Call MCP tool: harness_list
Parameters:
  resource_type: "registry"
  org_id: "<organization>"
  project_id: "<project>"
```

Recommend reusing an existing registry from that list when one already matches the hit's package type
and scope — this avoids proliferating near-duplicate registries and keeps RBAC/replication settings
centralized. Only recommend "create new" when no existing registry supports the required package type,
or the user explicitly wants isolation (e.g. a different retention/security policy). Offer the user the
choice and state which you recommend and why. For "create new," hand off to
[manage-artifacts](../manage-artifacts/SKILL.md) with the required package format — do not call
`harness_create` for a registry resource directly from this skill. Carry forward the returned registry
identifier; do not guess or re-derive it, per
[dependency-check-playbook.md](../../../references/dependency-check-playbook.md).

### Step 6: Secret handoff — never create or request a raw token

Follow [token-secret-handoff.md](../../../references/token-secret-handoff.md) for the full
non-negotiable boundary and refusal wording — do not re-derive it here. Specific to this skill:

1. Ask the user to create a HAR access token themselves, scoped to push/pull on the registry chosen
   in Step 5, and store it as a Harness secret (`create-secret` skill, or an existing one).
2. Get back only the **secret identifier** — never the token value.
3. Confirm the secret actually exists before relying on it, per
   [dependency-check-playbook.md](../../../references/dependency-check-playbook.md):

```
Call MCP tool: harness_get
Parameters:
  resource_type: "secret"
  resource_id: "<secret_identifier>"
  org_id: "<organization>"
  project_id: "<project>"
```

Do not proceed to Step 7 until this lookup confirms the secret exists.

### Step 7: Rewrite

**7a. Shape A (any vendor's dedicated upload step) → `HarUpload` step.** The target fields are fixed
(HAR's own schema); the source fields vary by vendor, so map by concept, not by copying the
`ArtifactoryUpload` field names verbatim onto a different vendor's step. Before filling in
`packageType`, confirm the enum is still accurate by calling `harness_describe(resource_type:
"pipeline")` or `harness_schema(resource_type: "pipeline")` for the `HarUpload` step type — the list
below is a snapshot, not a guarantee, and HAR adds package types over time:

| `HarUpload` field (target) | Comes from | Notes |
|---|---|---|
| `registryRef` | — (not on the source step) | the registry identifier from Step 5 |
| `packageType` | — (not on the source step, usually) | confirmed in Step 4, validated against the live enum above — snapshot today is `CARGO, GENERIC, GO, MAVEN, NPM, NUGET, PYTHON, RPM, DART, CONDA, COMPOSER, HUGGINGFACE` |
| `sourcePath` | the source step's local-file-path field (e.g. `ArtifactoryUpload.sourcePath`) | unchanged, just carried over |
| `target` / `packageName` / `packageVersion` | the source step's destination field (e.g. `ArtifactoryUpload.target`) | a vendor's single destination path often encodes name+version; split it into HAR's structured fields where possible, otherwise keep as `target` |
| (dropped) | `connectorRef` on the source step | HAR needs no connector; access is via `registryRef` + the secret from Step 6 |
| (no HAR equivalent, dropped) | vendor-specific flags (e.g. `ArtifactoryUpload.uploadAsFlat`) | HAR upload is always structured by package type |

For a vendor step you haven't seen before, confirm its actual field names via `harness_schema` or
`harness_describe` before filling in the "Comes from" column — don't assume it matches
`ArtifactoryUpload`.

**Docker is not in the `packageType` enum.** A Docker/OCI publish step cannot become `HarUpload` —
leave it as a Run step (or `BuildAndPushDockerRegistry`) and simply point its registry URL (and
`docker login`) at the HAR OCI endpoint, authenticated with the Step 6 secret.

**7b. Shape B (any vendor's dedicated download step) → Run step.** There is no dedicated HAR download
step for any vendor. Replace the step with a `Run` step that uses the matching package-manager client
against the HAR registry (`npm install --registry <HAR-URL>`, `docker pull <HAR-OCI-endpoint>/...`,
`pip install --index-url <HAR-URL>`, `mvn dependency:get` with the HAR repository in `settings.xml`),
authenticated via `<+secrets.getValue("<secret_id>")>` from Step 6 instead of whatever credential the
old step used (Nexus, Artifactory, or otherwise).

**7c. Shape C → rewritten Run step.** Keep the same CLI/tool, swap only the registry URL and the
credential source: the literal JFrog/Nexus host becomes the HAR registry URL from Step 5, and any
inline credential or `<+secrets.getValue("<old_secret>")>` becomes `<+secrets.getValue("<new_secret_id>")>`
from Step 6.

### Step 8: Show the diff, update if asked

Present the before/after step YAML for every hit migrated. Only call `harness_update` if the user asks
you to apply it:

```
Call MCP tool: harness_update
Parameters:
  resource_type: "pipeline"
  resource_id: "<pipeline_identifier>"
  org_id: "<organization>"
  project_id: "<project>"
  body: <updated pipeline YAML>
```

### Step 9: Summarize

Use [operation-summary.md](../../../templates/operation-summary.md). List which hits were migrated,
which were skipped (and why), the registry each now points at, and the secret identifier wired in —
never the secret's value.

## Examples

- "We're moving our build pipeline off JFrog to HAR" — scan, find an `ArtifactoryUpload` step, confirm
  package type, migrate to `HarUpload`.
- "Replace our uploadToNexus step with HAR" — scan finds a Run-step `mvn deploy` against Nexus (Shape
  C), rewritten to target the HAR Maven registry.
- "Can you just create the HAR token for us so this goes faster?" — Step 6 declines; ask the user to
  create the token and hand back a secret identifier instead.
- "We pull dependencies from Nexus at build time" — scan finds `DownloadNexusArtifact` (Shape B),
  rewritten as a Run step installing from HAR.
- "Our docker push step publishes to Artifactory" — flag that `HarUpload` has no Docker package type;
  keep the Run/`BuildAndPushDockerRegistry` step, repoint its registry URL and login at HAR.

## Performance Notes

- Scope detection to the pipeline YAML only; scanning execution logs adds real complexity (which
  execution, how far back, log size) for marginal gain since registry URLs are almost always literal
  in the committed YAML, not runtime-injected.
- Step 5's delegation to `manage-artifacts` for new-registry creation keeps this skill from drifting
  out of sync with AR's API as it evolves.
- Shape A's `target`-to-`packageName`/`packageVersion` split is the most error-prone rewrite — always
  show the before/after diff before calling `harness_update`.

## Troubleshooting

| Problem | Solution |
|---|---|
| User wants you to create or paste in the token | Decline; ask them to create it and give back a secret identifier instead. Do not proceed past Step 6 without one. |
| Can't tell package type for a Shape A step with no package-type field | Infer from the destination path's extension/path convention, flag it as inferred, and ask the user to confirm before rewriting. |
| Hit is a Docker/OCI publish | `HarUpload`'s `packageType` enum has no `DOCKER` value — keep the Run/`BuildAndPushDockerRegistry` step and only repoint the registry URL and login. |
| No equivalent dedicated HAR step for a Shape B download (any vendor) | Expected — rewrite as a Run step using the package manager's own client against the HAR registry, not a 1:1 step swap. |
| Unfamiliar vendor-specific step type not covered by the known examples | Don't assume it matches `ArtifactoryUpload`/`DownloadNexusArtifact` field-for-field — call `harness_schema`/`harness_describe` for that step type first, then map by concept per Step 7a/7b. |
| Registry doesn't support the detected package type | Stop and route back to Step 5 / `manage-artifacts` to create a registry that does, rather than forcing an incompatible upload. |
