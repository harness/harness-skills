# FME Feature Flags: Creation, Targeting, Audits, and Lifecycle

## 1. Explanation, Stale Audits, and Promotion Reports (Read-Only)

1. List environments via `harness_list(resource_type="fme_environment")` (`isProduction` marks critical envs; `fme_rollout_status` is metadata only).
2. **Single-flag explanation:** Fetch `harness_get(resource_type="fme_feature_flag")` and `harness_list(resource_type="fme_feature_flag_definition")` (`compact=false`). When **killed**, FME configures the flag to serve `defaultTreatment` regardless of `defaultRule` (polling SDKs evaluate cached definitions until refresh, so a definition read does not prove live rollback); missing definitions return SDK `control`.
3. **Promotion reports:** Require confirmed **environment order** (`>= 2` envs), **intended treatment**, and **intended exceptions** before classifying `potentially stalled` or `ahead` — else report neutral differences only. Compare default-rule shares only when both are unkilled, `trafficAllocation == 100`, and neither has rules or targets.
4. **Stale audits:** Default threshold 30 days (`lastImpressionAt == null` = never evaluated; absent = `unknown`, never stale).

## 2. Creating a Flag (`fme_feature_flag` -> `fme_feature_flag_definition`)

1. Verify `trafficType` via `harness_list(resource_type="fme_traffic_type")`, check collisions via `harness_get(resource_type="fme_feature_flag")`, and inspect `harness_describe(resource_type="fme_feature_flag", operation="create")`.
2. Pass `owners` write shape (`{type: "USER", id|email}` or `{type: "GROUP", identifier}`) — never paste read-response objects or guess.
3. Create `fme_feature_flag` via `harness_create`, then sequentially create `fme_feature_flag_definition` at **`100%` safe default** (no rules) in **non-prod only** — or strictly the caller's single specified env (never expand).

## 3. Targeting Updates, Kill/Restore, and Reallocate

1. Fetch `harness_get(resource_type="fme_feature_flag_definition")` (`compact=false`) and paginate `harness_list(resource_type="fme_experiment", filters={"parent_type": "FEATURE_FLAG", "parent_name": "<flag>", "status": ["ACTIVE", "PAUSED"]})`. Verify referenced segments and `IN_SPLIT` parents in the target env.
2. Array fields (`treatments`, `rules`, `defaultRule`) replace the whole array; bucket shares sum to `100`.
3. **Killed flags:** Update `fme_feature_flag_definition` **while killed**, read back via `harness_get`, and require **separate** confirmation before `harness_execute(resource_type="fme_feature_flag", action="restore")`. Disclose up front if `defaultTreatment` or its config changes, as that alters killed traffic once SDKs refresh.
4. **`reallocate`:** Reassigns bucketing salt without changing shares; rejected while killed and re-buckets active experiments.

## 4. Archive Readiness and Deletion Gates

- Check prod definitions, `IN_SPLIT` dependents, and `fme_experiment` (`filters={"parent_type": "FEATURE_FLAG", "parent_name": "<flag>", "status": ["ACTIVE", "PAUSED"]}`) before `harness_execute(resource_type="fme_feature_flag", action="archive")` or `harness_delete`.
- **`ACTIVE` experiments hard-block archive and deletion** (`blocked` — never waive or auto-pause). Prefer `archive` before `harness_delete` under separate confirmations.
