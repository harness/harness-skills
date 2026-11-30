# FME Metrics, Experiments, and Statistical Verdicts

## 1. Metric Selection and Creation (`fme_metric`, `fme_event_type`)

1. **Selecting existing metrics:** Clarify the hypothesis or guardrail goal first, check the flag's `trafficType`, and paginate `harness_list(resource_type="fme_metric")`.
   - An experiment primary (`keyMetrics`) **must** use `spread: "PER"`; `ACROSS` metrics are not significance-tested (`supportingMetrics` / monitoring only).
   - Verify every recommended metric's base/filter/trigger event via `harness_get(resource_type="fme_event_type")` (`event_type_id` = exact event name) and confirm `trafficTypes` includes the flag's traffic type. A `200` proves 30-day project-wide visibility only — **not** current flow or per-environment delivery.
2. **Creating a metric (`harness_create(resource_type="fme_metric")`):**
   - Intent mapping: count per unit -> `COUNT`; units doing action at least once -> `RATE` + `PERCENTAGE`; sum/mean per unit -> `TOTAL` / `AVERAGE` (confirm units and `propertyForValue` vs positional value).
   - **Omit `spread` on create** (defaults to `PER`), confirm `isPositive` and `owners` (`{type: "USER", id|email}` or `{type: "GROUP", identifier}`), read back via `harness_get(resource_type="fme_metric")`, and **never** auto-attach to an experiment.

## 2. Experiment Lifecycle (`fme_experiment`)

1. **Parent boundary:** Mutations (`harness_create`, `harness_update`, `harness_delete` on `fme_experiment`) support `parent.type: "FEATURE_FLAG"` **only**. `AI_CONFIG` experiment mutations are unsupported — never validate `AI_CONFIG` parents via flag endpoints or guessed treatments (read-only results are allowed).
2. Verify the live `fme_feature_flag_definition` in `environment_id` (case-sensitive `baselineTreatment` + `comparisonTreatments`, not killed, positive buckets, overlapping `ACTIVE`/`PAUSED` experiments). Omit `assignmentSource`; status transitions (`ACTIVE`, `PAUSED`, `COMPLETED`, `ARCHIVED`) use `harness_update`, not `harness_execute`.

## 3. Reconciling Experiment Results (`fme_experiment_result`, `fme_experiment_settings`)

1. Fetch `harness_get(resource_type="fme_experiment")`, `harness_get(resource_type="fme_experiment_settings")` (never hardcode `p < 0.05`), `harness_list(resource_type="fme_experiment_result")` (`experiment_id`), and `harness_execute(resource_type="fme_experiment_result", action="summary")` (`{sampleCounts, calculatedAt}` with `srmState`).
2. **Completeness first:** Reconcile `(keyMetrics ∪ supportingMetrics) × comparisons`. Missing, duplicate, or category-mismatched pairs — or `calculatedAt == null` — force **`NEED_MORE_DATA` + `DATA_QUALITY_CONCERN`** (never `WINNER`), while still surfacing guardrail breaches.
3. **Verdict order:** `MIXED` (`KEY` `SUCCESS` + in-scope `FAILURE`) -> `WINNER` (all `KEY` `SUCCESS`) -> `REGRESSION` (`KEY` `FAILURE`) -> `NEED_MORE_DATA` (`WAITING_NORMALITY` / `NO_DATA_*` / `FAILED_METRIC`) -> `NO_WINNER`. Flag `GUARDRAIL_BREACH` on `GUARDRAIL` `FAILURE`; label `FIXED_HORIZON` wins before `reviewPeriod` preliminary.
