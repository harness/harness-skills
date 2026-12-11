# Review and Optimize an Existing Policy

Use this workflow when the user asks to optimize, review, or improve a policy, asks why a policy is not firing, or asks to make it faster.

## Workflow

1. **Fetch the policy.** `harness_get` with `resource_type: "policy"`. Keep `rego` and `rego_version`. Take the `type` from the policy set that uses the policy (`harness_list` with `resource_type: "policy_set"`), or ask the user. Keep the stored version unless the user asks to migrate (then hand off to `/migrate-policy-rego-v1`).
2. **Check correctness first.** Use the checklist below. A fast policy that never fires is still broken.
3. **Then performance**, then **readability**.
4. **Show a diff** with a one-line reason for each change.
5. **Prove the behaviour.** Dry run the current and the new Rego (see "Dry-Run Parity") and compare them per entity.
6. **Save** with the v1-then-fallback rule from SKILL.md Step 4. Never save over a policy whose dry run failed.

## Correctness Checklist

- **Undefined paths.** A rule stops silently when any path it reads is missing. `x.flag != true` is undefined, not true, when `flag` is absent. Use `object.get(obj, ["a", "b"], default)` or a default rule.
- **`not` over unbound variables.** `not input.x[_] == "a"` is a compile error in v1. Move the iteration into a helper and negate the helper.
- **Rules that can never match.** Contradictory conditions, wrong literal case (`"Approval"` vs `"HarnessApproval"`), or a type that is never sent.
- **Missed nesting.** Pipeline paths must cover step groups (`stepGroup.steps`), parallel steps and stages (`parallel`), and templates. Use the walk patterns in [entity-pipeline.md](entity-pipeline.md).
- **Wrong package or output contract.** Firewall policies build `deny` from `violations` ([entity-upstream-firewall.md](entity-upstream-firewall.md)). SBOM policies emit `deny_list_violations` and `allow_list_violations` ([entity-sbom.md](entity-sbom.md)).
- **Vague messages.** Each deny message names the item: stage, step, package, or resource.

## Performance Checklist

- Compute `walk(input)` or any other repeated traversal once, in a helper set, and iterate that set in each rule.
- Replace nested loops over two lists with a set and an `in` lookup.
- Use a direct path instead of `walk` when the location is fixed, for example `input.pipeline.stages[_].stage`.
- Use `startswith`, `endswith`, or `contains` instead of `regex.match` when no pattern is needed.
- Put cheap equality checks (`step.type == "ShellScript"`) before expensive ones (regex, `walk`, comprehensions).

## Readability Checklist

- v1 syntax: `deny contains msg if`, `some x in`, `if` on every body.
- Named sets for allow-lists and deny-lists, defined once at the top.
- Small helper functions with names that say what they check.
- Messages built with `sprintf`. Use `%v` for numbers.
- `deny` or `warn` chosen on purpose. Policy set `severity` (`error` or `warning`) also controls enforcement.

## Dry-Run Parity

Run the dry run twice, with the same `type` and `identifier`: once with the current `rego` from `harness_get`, once with the new Rego.

```
Call MCP tool: harness_execute
Parameters:
  resource_type: "policy"
  action: "dry_run"
  org_id: "<organization>"
  project_id: "<project>"
  body:
    rego: "<current rego, then the new rego>"
    type: "<policy set type, e.g. pipeline>"
    identifier: "<policy_id>"
```

- The dry run is read-only. It needs no confirmation and is allowed when the MCP server runs with `HARNESS_READ_ONLY`.
- With `identifier` set and no `rego_version`, the server parses both drafts as the stored version. A stored v0 policy still accepts v1 syntax when the source has `import rego.v1`.
- The response is `{summary: {total, passed, failed, errors}, results: [{entity, status, deny_messages, error, source, source_evaluation_id}]}`.
- Compare `status` and `deny_messages` per `entity`. They must match. If the change is a bug fix, list the entities whose result changes and why.
- Any `error` result, or a response like `invalid rego: ...`, fails the check. Fix the Rego before saving. Save only parses the Rego; compile errors such as deprecated builtins surface here.
- `source` is `history` (recent real evaluations) or `sample_payload` (built-in samples when there is no history). `total: 0` means neither exists; say parity is unproven.
- If `harness_execute` rejects `dry_run`, tell the user parity cannot be proven in this session and ask before saving.

## Worked Example 1: Repeated walk

Source: policy-mgmt `unit_tests/pipeline_tests/pipeline_connector_ref.rego`. Both deny rules walk the whole pipeline.

Before (stored v0):

```rego v0
package pipeline

#policy that ensures that none of the connectors in my pipeline have a runtime input in them
deny[msg] {
    [path, value] = walk(input.pipeline)
    path[count(path) - 1] == "connectorRef"
    value == "<+input>"
    fmt_path := concat(".", [format_elem(p) | p := path[_]])
    msg := sprintf("Runtime input '<+input>' is not allowed for connectorRef at path '%s'", [fmt_path])
}

deny[msg] {
    [path, value] = walk(input.pipeline)
    path[count(path) - 1] == "connectorRef"
    contains(value, "<+input>")
    value != "<+input>"
    fmt_path := concat(".", [format_elem(p) | p := path[_]])
    msg := sprintf("Runtime input expression found in connectorRef '%s' at path '%s'", [value, fmt_path])
}

format_elem(elem) = format_int(elem, 10) { is_number(elem) }
format_elem(elem) = elem { not is_number(elem) }
```

After:

```rego
package pipeline

import rego.v1

# One walk collects every connectorRef that holds a runtime input.
runtime_input_refs contains [fmt_path, value] if {
	walk(input.pipeline, [path, value])
	path[count(path) - 1] == "connectorRef"
	contains(value, "<+input>")
	fmt_path := concat(".", [format_elem(p) | some p in path])
}

deny contains msg if {
	some [fmt_path, value] in runtime_input_refs
	value == "<+input>"
	msg := sprintf("Runtime input '<+input>' is not allowed for connectorRef at path '%s'", [fmt_path])
}

deny contains msg if {
	some [fmt_path, value] in runtime_input_refs
	value != "<+input>"
	msg := sprintf("Runtime input expression found in connectorRef '%s' at path '%s'", [value, fmt_path])
}

format_elem(elem) := format_int(elem, 10) if is_number(elem)

format_elem(elem) := elem if not is_number(elem)
```

Changes:
- `runtime_input_refs`: walk the pipeline once and filter `connectorRef` values once; both rules read the set.
- `contains(value, "<+input>")` moves into the helper. `"<+input>"` contains itself, so the first rule keeps its matches.
- v1 syntax, with `import rego.v1` so the policy also runs if it stays stored as v0.

Parity: the same deny messages as the original on the policy-mgmt sample payloads, and on an input with a partial expression inside a step group's parallel step.

## Worked Example 2: Undefined path

Source: policy-mgmt `unit_tests/pipeline_tests/pipeline_approval_disallow_pipeline_executor.rego`.

Before (stored v0):

```rego v0
package pipeline

# Deny pipelines where any HarnessApproval step allows the pipeline executor to approve
deny[msg] {
    [_, step] = walk(input.pipeline)
    step.type == "HarnessApproval"
    step.spec.approvers.disallowPipelineExecutor != true
    msg := sprintf("approval step '%s' must set disallowPipelineExecutor to true", [step.name])
}
```

Bug: when an approval step omits `disallowPipelineExecutor`, the comparison is undefined and the rule does not fire. The executor can approve, and the policy passes.

After:

```rego
package pipeline

import rego.v1

# Deny pipelines where any HarnessApproval step allows the pipeline executor to approve
deny contains msg if {
	[_, step] := walk(input.pipeline)
	step.type == "HarnessApproval"
	object.get(step, ["spec", "approvers", "disallowPipelineExecutor"], false) != true
	msg := sprintf("approval step '%s' must set disallowPipelineExecutor to true", [step.name])
}
```

Changes:
- `object.get(..., false)`: a missing field counts as `false`, the Harness default.
- The cheap `step.type` check stays before the lookup.
- v1 syntax, with `import rego.v1`.

Parity: the same results on the policy-mgmt sample payloads with the field set to `true` and to `false`. This is a bug fix, so the result changes on purpose for pipelines whose approval steps omit the field. Name those entities to the user before saving.
