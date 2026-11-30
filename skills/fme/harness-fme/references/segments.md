# FME Segments (`fme_segment`, `fme_segment_definition`)

## 1. Segment Types and Supported Operations

Resolve both exact `segment_name` **and** `segmentType` (`STANDARD`, `LARGE`, or `RULE_BASED` — names can collide across types; `segmentType` is immutable) via `harness_list(resource_type="fme_segment")` / `harness_get(resource_type="fme_segment")`:

- **`STANDARD`:** Metadata on `fme_segment`; environment definitions on `fme_segment_definition`; membership keys via `harness_execute(resource_type="fme_segment_definition", action="list_keys" | "add_keys" | "remove_keys")` (`params`: `segment_name`, `environment_id`).
- **`LARGE`:** Metadata on `fme_segment` only; bulk key uploads are not automated over MCP.
- **`RULE_BASED`:** Metadata on `fme_segment` (`org_id` + `project_id`); never route `RULE_BASED` rules through legacy `workspace_id` endpoints (`fme_rule_based_segment_definition`) or `STANDARD` key actions — hand rule/exclusion edits to the authorized Harness rule editor and verify saved configuration.

## 2. Mandatory Pre-Write Usage Gate

| Mutation | Required Dependency Scan |
|---|---|
| Create metadata, update `description`/`tags`/`owners`, or create empty `fme_segment_definition` | None (cannot alter live targeting) |
| Membership edits (`add_keys`, `remove_keys`, `replace=true`) | **Full scan:** paginate all `ACTIVE` flags returned by `harness_list(resource_type="fme_feature_flag")` (note native list returns `ACTIVE` flags only — disclose residual risk if an `ARCHIVED` flag later unarchives) and every `fme_feature_flag_definition` (matchers, negations, `treatments[].segments` / `largeSegments` / `ruleBasedSegments`), trace indirect `RULE_BASED` chains, and check `fme_experiment` (`filters={"parent_type": "FEATURE_FLAG", "status": ["ACTIVE", "PAUSED"]}`) on referenced flags. **Incomplete or unparsed coverage blocks the write** even if the user accepts the risk (ask read-cost approval first when `> 50` flags, never narrow). |
| Delete `fme_segment` or `fme_segment_definition` | Complete the full flag/`RULE_BASED`/experiment reference scan **and** list `fme_segment_definition` across all environments **before** mutating keys; stop if any flag or segment still references it. Only after confirming zero dependents, clear remaining `STANDARD` keys via a separate reviewed `remove_keys` call, then invoke `harness_delete` (keeping `400 hasDependents` as a final server backstop). |

## 3. Safe Key Mutation Rules

- **Full replacement** is destructive: inventory the complete old key set via paginated `list_keys` (`limit: 100`), preview removal count, and send **one** `add_keys` call with `params.replace=true` (`<= 10,000` keys; never chunk replacements or silently remove-then-add).
- Treat user keys as sensitive: report counts and redacted samples rather than dumping raw member lists, then paginate `list_keys` completely to verify exact set equality.
