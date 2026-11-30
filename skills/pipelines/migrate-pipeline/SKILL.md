---
name: migrate-pipeline
description: >-
  Migrate Harness pipelines from v0 to v1 simplified format via MCP tools. Converts expressions from
  angle-bracket to ${{ }} syntax, lowercases type names, simplifies structure, and preserves variables,
  failure strategies, and conditional logic. Use when asked to migrate a pipeline, convert v0 to v1,
  upgrade pipeline format, modernize pipeline syntax, or compare v0 vs v1. Trigger phrases: migrate
  pipeline, convert to v1, upgrade pipeline, v0 to v1, modernize pipeline, simplified format.
metadata:
  author: Harness
  version: 2.0.0
  mcp-server: harness-mcp-v2
  summary: Convert v0 pipelines to v1 format
license: Apache-2.0
compatibility: Requires Harness MCP v2 server (harness-mcp-v2)
---

# Migrate Pipeline

Convert Harness pipelines from v0 to v1 simplified format via MCP.

## Instructions

### Step 1: Fetch Current v0 Pipeline

```
Call MCP tool: harness_get
Parameters:
  resource_type: "pipeline"
  resource_id: "<pipeline_identifier>"
  org_id: "<organization>"
  project_id: "<project>"
```

### Step 2: Convert v0 to v1

Apply these transformations:

### Expression Mapping

| v0 Expression | v1 Expression |
|--------------|---------------|
| `<+pipeline.variables.x>` | `${{ pipeline.variables.x }}` |
| `<+stage.variables.x>` | `${{ stage.variables.x }}` |
| `<+steps.id.output.outputVariables.x>` | `${{ steps.id.output.x }}` |
| `<+trigger.branch>` | `${{ trigger.branch }}` |
| `<+secrets.getValue("x")>` | `${{ secrets.x }}` |
| `<+pipeline.sequenceId>` | `${{ pipeline.sequenceId }}` |
| `<+input>` | `${{ input }}` |

### Structure Changes

**v0 CI Stage:**
```yaml
stages:
  - stage:
      identifier: build
      type: CI
      spec:
        cloneCodebase: true
        platform:
          os: Linux
          arch: Amd64
        runtime:
          type: Cloud
          spec: {}
        execution:
          steps:
            - step:
                identifier: run
                type: Run
                spec:
                  shell: Bash
                  command: npm test
```

**v1 Equivalent (`pipeline_v1`):**
```yaml
pipeline:
  id: build_pipeline
  name: Build Pipeline
  clone:
    enabled: true
  stages:
    - id: build
      name: Build
      runtime: cloud
      steps:
        - id: run_tests
          name: Run Tests
          run:
            shell: bash
            script: npm test
```

**Key v1 differences (always verify exact properties with `harness_schema(resource_type="pipeline_v1")`):**
- Root `pipeline:` uses `id:` and `name:` with flat `stages:` items (no `stage:` wrapper, no `type: CI`, and no `spec:` wrapper)
- Stage execution uses `runtime: cloud` (or `runtime: { cloud: { size: medium } }` / `runtime: { kubernetes: ... }`) instead of `platform` + `runtime.type`
- Shell commands use `run: { script: ..., shell: bash }` (or `run-test:`) instead of `type: Run` / `spec.command`
- `failureStrategies` becomes `on-failure:` on the stage or step
- `cloneCodebase` becomes top-level `pipeline.clone` (`clone: { enabled: true }` or explicit `connector` + `repo` + `ref`)

### Step 3: Show Converted Pipeline

Validate the converted YAML structure against `harness_schema(resource_type="pipeline_v1")` and present both v0 and v1 side-by-side for review.

### Step 4: Create as a Separate v1 Pipeline in Harness (Optional)

Never overwrite an existing v0 pipeline in-place via `harness_update(resource_type="pipeline")` or `harness_update(resource_type="pipeline_v1")`. Create the migrated pipeline under a new v1 identifier via `resource_type: "pipeline_v1"`:

```
Call MCP tool: harness_create
Parameters:
  resource_type: "pipeline_v1"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    identifier: "<new_v1_pipeline_id>"
    name: "<Pipeline Name (v1)>"
    pipeline_yaml: "<v1 pipeline YAML>"
```

## Migration Checklist

- [ ] Expressions converted from `<+...>` to `${{ ... }}`
- [ ] Flat `stages:` and `steps:` shapes verified via `harness_schema(resource_type="pipeline_v1")` (no `type:` or `spec:` wrappers)
- [ ] `Run` steps converted to `run:` / `run-test:` or verified `template_v1` `uses:` steps
- [ ] `runtime:` and `clone:` simplified to v1 format
- [ ] `pipeline.inputs` preserved
- [ ] `failureStrategies` mapped to `on-failure:`
- [ ] Created as a new `pipeline_v1` resource rather than overwriting the v0 `pipeline` in place

## Examples

- "Migrate the build-and-deploy pipeline to v1" - Fetch, convert, show diff
- "Show me what ci-pipeline would look like in v1" - Fetch, convert, display only
- "Convert all pipelines in the project" - List all, convert each

## Performance Notes

- Read the complete v0 pipeline before starting migration. Missing stages or steps will produce an incomplete v1 pipeline.
- Verify all expressions are converted from `<+...>` to `${{ }}` format.
- Compare the v0 and v1 outputs to confirm no functionality was lost in translation.

## Troubleshooting

### Unsupported v0 Features
- Some v0-specific step types may not have v1 equivalents yet
- Complex failure strategies may need manual adjustment
- Custom stage types require careful mapping

### Validation Errors After Migration
- Re-validate expression syntax
- Check all resource references still resolve
- Verify variable types are compatible
