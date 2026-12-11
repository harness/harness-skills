# Rego v0 to v1 Conversion

Use this playbook to convert Harness OPA policy source from Rego v0 syntax to Rego v1. It is shared by the skills that write or migrate policies. The conversion is syntax only: the converted policy must deny and warn on exactly the same inputs as the original.

## Pattern Table

| v0 | v1 | Notes |
|----|----|-------|
| `package x` (no import) | `package x` then `import rego.v1` | Put the import on the line after `package`. |
| `import future.keywords.in` (or `.if`, `.contains`, `.every`, or bare `future.keywords`) | removed | v1 has these keywords built in. |
| `deny[msg] { ... }` | `deny contains msg if { ... }` | Same for `warn`. |
| `deny[sprintf("...", [x])] { ... }` | `deny contains sprintf("...", [x]) if { ... }` | Computed set members keep their expression. |
| `names[x] { ... }` | `names contains x if { ... }` | Any partial set rule. |
| `obj[k] = v { ... }` | `obj[k] := v if { ... }` | Partial object rule. Never turn it into `contains`. |
| `is_ok { ... }` | `is_ok if { ... }` | Boolean complete rule. |
| `threshold = 3 { cond }` | `threshold := 3 if { cond }` | Complete rule with a value. |
| `f(x) { ... }` | `f(x) if { ... }` | Function. |
| `f(x) = y { ... }` | `f(x) := y if { ... }` | Function with a value. |
| `} else = v { ... }` | `} else := v if { ... }` | Every `else` with a body needs `if`. |
| `} else { ... }` | `} else if { ... }` | Boolean `else`. |
| `} else = v` | `} else := v` | `else` without a body is unchanged apart from `:=`. |
| `x = [1, 2]` | `x := [1, 2]` | Constants. v1 still accepts `=`, but `:=` is the convention. |
| `default x = false` | `default x := false` | Defaults. |
| `contains(arr, elem) { arr[_] = elem }` | `list_contains(arr, elem) if { arr[_] = elem }` | `contains` cannot be a rule name in v1. Rename the definition and every call. |
| `every x in xs { ... }` | unchanged | `every` takes no `if`. `every x in xs if { ... }` does not parse. |
| `some x in xs` | unchanged | |
| `re_match(p, s)` | `regex.match(p, s)` | Deprecated builtins fail to compile in v1. |
| `any(bools)` | `true in bools` | |
| `all(bools)` | `every b in bools { b }` | |
| `set_diff(a, b)` | `a - b` | |
| `net.cidr_overlap(cidr, ip)` | `net.cidr_contains(cidr, ip)` | |
| `cast_array(s)`, `cast_set(a)` | `[x \| some x in s]`, `{x \| some x in a}` | Other `cast_*` builtins: use the value directly or a type check such as `is_string`. |

## Procedure

Apply the steps in order. Each step was checked against the OPA v1 parser and compiler.

1. Add `import rego.v1` on the line after `package`. Remove every `import future.keywords...` line. Keep all other imports.
2. Convert `deny[msg] { ... }` and `warn[msg] { ... }` to `deny contains msg if { ... }` and `warn contains msg if { ... }`. If the head is a computed value such as `deny[sprintf(...)]`, keep the expression: `deny contains sprintf(...) if { ... }`.
3. Convert every other partial set rule: `name[x] { ... }` becomes `name contains x if { ... }`.
4. Convert partial object rules: `obj[k] = v { ... }` becomes `obj[k] := v if { ... }`. Do not use `contains` here; that changes an object into a set.
5. Add `if` before the body of every other rule and function: `is_ok { ... }` becomes `is_ok if { ... }`, `f(x) { ... }` becomes `f(x) if { ... }`, and `f(x) = y { ... }` becomes `f(x) := y if { ... }`. Change `=` to `:=` in rule heads, constants, and `default` lines.
6. Add `if` to every `else` that has a body: `else = v { ... }` becomes `else := v if { ... }`, and `else { ... }` becomes `else if { ... }`. An `else = v` with no body becomes `else := v`.
7. Leave `every x in xs { ... }` and `some x in xs` unchanged. Never add `if` after `every`.
8. Rename a rule or function named `contains` to `list_contains`, in its definition and at every call site. Calls to the string builtin `contains(string, substring)` stay as they are. If `list_contains` is already taken, pick another unused name.
9. Replace deprecated builtins using the table above.
10. Rename any rule, function, argument, or local variable named `input` or `data`. v1 rejects them with `rules must not shadow input` (or `data`).
11. Change nothing else. Keep the package, rule names, messages, comments, and logic. If the original has a bug, keep it and tell the user, unless they ask for a fix.

## Check the Result

- No line starts with `deny[`, `warn[`, or `name[x] {`.
- Every rule, function, and `else` body has `if`. `every` bodies do not.
- No rule or function is named `contains`, and nothing is named `input` or `data`.
- No `import future.keywords` line and no deprecated builtin remains.
- `import rego.v1` appears exactly once, after `package`. A duplicate import fails to compile.
- The `package` line is unchanged.

## Semantics

- The conversion does not change results. v0 and v1 evaluate the same rule bodies; only the syntax of rule heads, imports, and keywords differs.
- A policy saved as v0 whose source starts with `import rego.v1` is parsed with v1 syntax and evaluates exactly like the same policy saved as v1.
- v0 and v1 policies can be in the same policy set.
