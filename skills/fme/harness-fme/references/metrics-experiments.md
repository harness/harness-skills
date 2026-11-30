# FME Metrics, Experiments, and Statistical Verdicts

## 1. Metric Selection and Creation (`fme_metric`, `fme_event_type`)

1. **Selecting metrics:** Clarify the hypothesis or guardrail goal, check the flag's `trafficType`, and paginate `harness_list(resource_type="fme_metric")`.
   - Primary (`keyMetrics`) **must** use `spread: "PER"`; `ACROSS` metrics are not significance-tested (`supportingMetrics` / monitoring only).
   - Verify base/filter/trigger events via `harness_get(resource_type="fme_event_type")` (`event_type_id` = exact event name) and matching `trafficTypes`. A `200` proves 30-day project visibility only — **not** current flow or per-env delivery.
2. **Creating a metric (`harness_create(resource_type="fme_metric")`):**
   - Intent: count/unit -> `COUNT`; units doing action once -> `RATE` + `PERCENTAGE`; sum/mean -> `TOTAL` / `AVERAGE` (confirm units and `propertyForValue` vs positional value).
   - **Omit `spread` on create** (defaults to `PER`), confirm `isPositive` and `owners` (`{type: "USER", id|email}` or `{type: "GROUP", identifier}`), read back via `harness_get(resource_type="fme_metric")`, and **never** auto-attach to an experiment.

## 2. Experiment Lifecycle (`fme_experiment`)

1. **Parent check (`FEATURE_FLAG` vs `AI_CONFIG`):** For `parent.type: "FEATURE_FLAG"`, verify live `fme_feature_flag_definition` in `environment_id` (`baselineTreatment` + `comparisonTreatments`, unkilled, positive buckets, and `fme_experiment` rows with `filters={"parent_type": "FEATURE_FLAG", "status": ["ACTIVE", "PAUSED"]}`). For `parent.type: "AI_CONFIG"`, never validate via feature-flag endpoints or guess variations — require verified AI Config variation IDs.
2. Omit `assignmentSource`; status transitions (`ACTIVE`, `PAUSED`, `COMPLETED`, `ARCHIVED`) use `harness_update`, not `harness_execute`.

## 3. Reconciling Results (`fme_experiment_result`, `fme_experiment_settings`)

1. Fetch `harness_get(resource_type="fme_experiment")`, `harness_get(resource_type="fme_experiment_settings")` (never hardcode `p < 0.05`), `harness_list(resource_type="fme_experiment_result")` (`experiment_id`), and `harness_execute(resource_type="fme_experiment_result", action="summary")`. Verify `list` and `summary` return non-null **matching** `calculatedAt` timestamps (re-fetch on mismatch).
2. **Completeness & SRM short-circuit (before any directional verdict):** Reconcile `(keyMetrics ∪ supportingMetrics) × comparisons` and `summary.sampleCounts[].srmState` per comparison:
   - Any SRM mismatch (`srmState` failure) compromises observed impact for that comparison — return **`DATA_QUALITY_CONCERN`** (`INVALID_SRM`) immediately and **do not** enter directional verdicts (`MIXED`, `WINNER`, or `REGRESSION`).
   - Missing/duplicate/mismatched pairs, `calculatedAt == null`, or `srmState == "INSUFFICIENT_DATA"` short-circuit to **`NEED_MORE_DATA` + `DATA_QUALITY_CONCERN`** (still surfacing raw guardrail alerts as untrusted/incomplete). Empty `keyMetrics` (`supportingMetrics`-only) has no winner criterion.
3. **Verdict order (only after completeness & SRM pass):** `MIXED` (`KEY` `SUCCESS` + in-scope `FAILURE`) -> `WINNER` (**non-empty** `keyMetrics`, all `KEY` `SUCCESS`) -> `REGRESSION` (`KEY` `FAILURE`) -> `NEED_MORE_DATA` (`WAITING_NORMALITY` / `NO_DATA_*` / `FAILED_METRIC`) -> `NO_WINNER`. Flag `GUARDRAIL_BREACH` on `GUARDRAIL` `FAILURE`; mark `FIXED_HORIZON` wins before `reviewPeriod` preliminary.
