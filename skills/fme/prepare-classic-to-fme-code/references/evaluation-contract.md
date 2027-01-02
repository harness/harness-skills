# Evaluation Contract

How the wrapper turns an SDK answer into the typed value the app asked for. The contract is the same for both adapters, so the app sees identical behavior whichever provider is selected. Verify every SDK method, signature and result shape against the installed version's docs before writing code.

## Principles

1. The caller supplies a typed default, as Classic call sites already do. The default is the app's failure fallback.
2. A provider failure never becomes a valid variation. `control`, unknown treatments, unmapped values, not-ready, errors and malformed config all return the call-site default.
3. Valid falsy values survive: `false`, `0` and an empty string are real answers when the contract allows them.
4. Never use string truthiness. A non-empty treatment string is not "on".
5. Keep the FME default treatment separate from the app's default. The FME adapter must not configure SDK-level fallback treatments: the SDK would then return a treatment instead of `control`, and the wrapper could not tell a failure from a live evaluation.

## Mapping by Classic variation type

| Classic call | FME adapter does | Failure handling |
|---|---|---|
| Boolean | Evaluate the treatment; map the confirmed on and off names to `true` and `false` explicitly | Any other treatment, including `control`: call-site default |
| String or multivariate | Map each known treatment name to the existing value. A treatment name is not necessarily the value | Unmapped name or `control`: call-site default |
| Number | Treatment name map, or a number carried in the treatment config; validate type and range | Missing or non-numeric: call-site default |
| JSON or structured | Evaluate with the config-returning call; parse and validate the config against the app's schema | Missing, unparsable or invalid: call-site default |

The treatment-to-value map lives in the per-flag contract module described in [wrapper-design.md](wrapper-design.md). Treatment names are case-sensitive; read them from the owner or the tests, never guess. Classic returns the call default on a type mismatch; the FME adapter must do the same on a mismatch between the mapped value and the requested type.

## Recording degraded evaluations

Every default served because of `control`, an unmapped value, not-ready, an error or bad config is recorded with the app's existing logging or metrics: flag name, provider, reason. Never record SDK keys, subject identifiers or attribute values. Track the rate; it is the main cutover health signal.

## Details that differ per SDK

Confirm in the installed SDK docs rather than assuming: whether evaluation is synchronous or asynchronous and when it becomes ready, how a bounded startup wait is expressed, whether fallback treatments are configurable and from which version, how the config-returning call is named, and how evaluation with attributes is passed. See [concept-mapping.md](concept-mapping.md) for the documentation links.
