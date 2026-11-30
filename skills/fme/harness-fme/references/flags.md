# FME Feature Flags: Creation, Targeting, Audits, and Lifecycle

## 1. Flag Explanation, Stale Audits, and Promotion Reports (Read-Only)

1. List environments via `harness_list(resource_type="fme_environment")` (`isProduction` marks critical envs; `fme_rollout_status` is metadata only).
2. **Single-flag explanation:** Fetch `harness_get(resource_type="fme_feature_flag")` and `harness_list(resource_type="fme_feature_flag_definition")` (`compact=false`). When **killed**, FME serves `defaultTreatment` immediately regardless of `defaultRule`; a missing definition returns SDK `control`.
3. **Promotion reports:** Never classify differences as `potentially stalled` or `ahead` unless the user confirms **environment order** (`>= 2` envs), **intended treatment**, and **intended exceptions** — else report neutral differences only. Compare default-rule shares only when both are unkilled, `trafficAllocation == 100`, and neither has rules or individual targets.
4. **Stale audits:** Default threshold is 30 days (`lastImpressionAt == null` = never evaluated; absent = `unknown`, never stale).

## 2. Creating a Flag (`fme_feature_flag` -> `fme_feature_flag_definition`)

1. Verify `trafficType` via `harness_list(resource_type="fme_traffic_type")`, check name collisions via `harness_get(resource_type="fme_feature_flag")`, and inspect `harness_describe(resource_type="fme_feature_flag", operation="create")`.
2. Pass `owners` in write shape (`{type: "USER", id|email}` or `{type: "GROUP", identifier}`) — never paste read-response objects or guess.
3. Create metadata via `harness_create(resource_type="fme_feature_flag")`, then sequentially create `harness_create(resource_type="fme_feature_flag_definition")` at **`100%` safe default** (no rules) in **non-prod only** — or strictly the caller's single specified env (never expand).

## 3. Targeting Updates, Kill/Restore, and Reallocate

1. Fetch `harness_get(resource_type="fme_feature_flag_definition")` (`compact=false`) and complete `harness_list(resource_type="fme_experiment")` (`ACTIVE`/`PAUSED`). Verify referenced segments and `IN_SPLIT` parent flag definitions in the target env.
2. Array fields (`treatments`, `rules`, `defaultRule`) replace the whole array; bucket shares sum to `100`.
3. **Killed flags:** Update `fme_feature_flag_definition` **while killed**, read back the definition via `harness_get`, and require **separate** confirmation before `harness_execute(resource_type="fme_feature_flag", action="restore")`.
4. **`reallocate`:** Reassigns bucketing salt without changing shares; rejected while killed and re-buckets active experiments.

## 4. Archive Readiness and Deletion Gates

- Check production definitions, `IN_SPLIT` dependents, and `ACTIVE`/`PAUSED` `fme_experiment` rows before `harness_execute(resource_type="fme_feature_flag", action="archive")` or `harness_delete`.
- **`ACTIVE` experiments hard-block archive and flag/definition deletion** (`blocked` — never waive via acknowledgement or auto-pause). Prefer `archive` before `harness_delete` under separate confirmations.
