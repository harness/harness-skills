---
name: harness-fme
description: >-
  Orchestrate Harness FME (Feature Management & Experimentation) flags,
  targeting rules, segments, metrics, and experiments over MCP or CLI. Use when
  discovering or explaining feature flags, creating safe-default flags,
  updating targeting or killed definitions, checking archive readiness,
  managing STANDARD or RULE_BASED segments, choosing or creating metrics, or
  managing and interpreting A/B experiments. Do not use for application code
  edits (instrument-feature-flag, instrument-metric, cleanup-feature-flags) or
  rollout pipelines (fme-pipeline).
license: Apache-2.0
compatibility: Requires the Harness MCP server or the Harness CLI
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp
  summary: Consolidated FME flag targeting, lifecycle, segment, metric, and experiment router
---

# Harness FME Router

Consolidates Harness FME platform workflows over MCP and CLI (canonical resource names and CLI flags live in [tool-map.md](../../../references/fme/tool-map.md); safety rules live in [write-safety.md](../../../references/fme/write-safety.md)). For application code edits use `/instrument-feature-flag`, `/instrument-metric`, or `/cleanup-feature-flags`; for v0 FME rollout pipelines use `/fme-pipeline`.

## Instructions

1. **Establish scope first:** Follow [scope-establishment.md](../../../references/scope-establishment.md) to confirm Harness `org_id` and `project_id` (never invent legacy Split `workspace_id` values) and list environments (`fme_environment`) + traffic types (`fme_traffic_type`) with `compact: false` and complete pagination.
2. **Load the matching capability reference** before drafting a plan or executing writes:

| Capability | Reference |
|---|---|
| Inventory/stale/promotion audits, single-flag explanation, safe-default creation, targeting/kill/restore/reallocate, archive readiness, or deletion | [references/flags.md](references/flags.md) |
| `STANDARD`, `LARGE`, or `RULE_BASED` segment metadata, key mutations, and mandatory pre-write dependency scans | [references/segments.md](references/segments.md) |
| Metric selection (`spread: "PER"`), metric creation, `FEATURE_FLAG` or `AI_CONFIG` experiment lifecycle, and completeness-first result verdicts | [references/metrics-experiments.md](references/metrics-experiments.md) |

3. **Enforce cross-workflow invariants:**
   - Complete pagination (`compact: false`) is mandatory; partial pages cannot establish absence, staleness, or experiment/segment safety, and user risk acknowledgement never waives incomplete coverage.
   - Configured definitions and `fme_event_type` `200` responses prove configured state or 30-day project-wide visibility only — never claim live SDK propagation or per-environment event delivery without runtime evidence.
   - Confirm every mutation plan before writing, include an audit comment where supported, and read back every mutated `fme_feature_flag`, `fme_feature_flag_definition`, `fme_segment`, `fme_metric`, or `fme_experiment` via `harness_get`.

## Examples

- "Create a safe-default `checkout_v2` flag in `qa_env`" — Read [references/flags.md](references/flags.md), verify `trafficType` and name uniqueness, confirm `owners` write shape (`{type: "USER", id|email}` or `{type: "GROUP", identifier}`), create `fme_feature_flag`, then initialize `fme_feature_flag_definition` at `100%` safe default in `qa_env` only.
- "Can we archive `legacy_banner`?" — Read [references/flags.md](references/flags.md), paginate production definitions, `IN_SPLIT` dependents, and `ACTIVE`/`PAUSED` `fme_experiment` rows; return `blocked` if any `ACTIVE` experiment exists.
- "Interpret experiment `exp_123` results" — Read [references/metrics-experiments.md](references/metrics-experiments.md), reconcile `(keyMetrics ∪ supportingMetrics) × comparisons` before giving a verdict (`NEED_MORE_DATA` + `DATA_QUALITY_CONCERN` if any expected pair is missing).

## Performance Notes

- Prefer direct `harness_get` when the exact flag, segment, metric, or experiment ID is known; paginate `harness_list` (`compact: false`) completely before any absence, staleness, or dependency claim (ask read-cost approval above 50 flags).

## Troubleshooting

| Problem | Solution |
|---|---|
| `400 Invalid json structure` on `owners` | Use write shape `{type: "GROUP", identifier}` or `{type: "USER", id or email}` — never paste `owners` from a read response |
| `409` or `400 hasDependents` on archive/delete | Stop and surface active experiments or dependent flags/segments; never auto-pause experiments or delete to bypass |
| `reallocate` rejected on a flag definition | Restore the killed flag definition under separate confirmation before calling `reallocate` |
