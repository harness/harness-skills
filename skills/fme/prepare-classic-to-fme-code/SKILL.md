---
name: prepare-classic-to-fme-code
description: >-
  Get an application's code ready to run on Harness FME as well as Harness
  Feature Flags (Classic) by building an app-owned flag wrapper. Interoperable
  mode gives the wrapper a Classic adapter and an FME adapter selected once at
  initialization by an explicit provider key set in every environment, so code
  ships first and each environment is switched later by configuration. Direct
  mode moves the wrapper straight to FME. Bridges Classic variation types and
  per-call defaults to FME treatments, configs and control. Does not copy or
  create flags and does not remove Classic. Use when migrating application code
  from Classic Feature Flags to FME, adding a Classic plus FME flag wrapper, or
  making a codebase switchable between the two. Trigger phrases: migrate
  Classic feature flags to FME, Classic and FME side by side, flag wrapper for
  FME, switch flag provider by config.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: harness-mcp
  summary: Build a flag wrapper so app code runs on Classic Feature Flags, FME, or both, switched by configuration
license: Apache-2.0
compatibility: Needs local access to the application code. Makes no Harness API calls, so no MCP server or CLI is required; guidance-only without code access
---

# Prepare Classic to FME Code

Make an application's flag evaluation work with Harness Feature Flags (Classic) and Harness FME through one app-owned wrapper, then hand the team a safe way to switch. The FME flags are assumed to exist already under the same names the code uses for Classic. This skill changes code and configuration only: it does not copy or create flags, and it does not remove Classic (customers do that separately, whenever they choose). For new FME flags use `/create-feature-flag` and `/instrument-feature-flag` once the wrapper exists.

## Tools

No Harness API calls. Skills that do touch FME state follow [tool-map.md](../../../references/fme/tool-map.md). Resolve SDK, Classic and migration documentation at run time through `https://developer.harness.io/llms.txt` (every page also has a `.md` version) and the links in [concept-mapping.md](references/concept-mapping.md); never rely on signatures or limits remembered from elsewhere.

## Instructions

### Phase 1: Detect before asking

Follow [sdk-patterns.md](../../../references/fme/sdk-patterns.md) and [language-guidance.md](../../../references/fme/language-guidance.md#phase-1-detect-before-asking). Establish: language, runtime class (long-lived server, serverless, browser with or without server rendering, mobile), package manager, installed Classic SDK and version, any FME or OpenFeature SDK already present, and any existing flag wrapper. Read [runtime-classes.md](references/runtime-classes.md) for the classes found. Summarize in 3-5 bullets before asking anything. Monorepo with several plausible apps: ask which. No code access: stop at guidance and label everything unverified.

### Phase 2: Choose the mode

Ask once, leading with the recommendation:

| Mode | What you get | Trade-off |
|---|---|---|
| Interoperable (recommended) | Wrapper with a Classic adapter and an FME adapter. Provider chosen once at init by an explicit provider key. Ship with the key set to Classic, switch environments later by config | Carries both SDKs until the team removes Classic on its own schedule |
| Direct move | Wrapper with an FME adapter only; call sites move to FME in the same change | Code and migration ship together; rollback is a redeploy |

Say the trade-off plainly, then follow the choice. Both modes use a wrapper: call sites never import a flag SDK. If the app already has a wrapper, put the change behind it and do not add a second. If it already uses OpenFeature, follow the OpenFeature branch in [concept-mapping.md](references/concept-mapping.md#openfeature-branch).

### Phase 3: Inventory call sites and flag contracts

List every evaluation call site, including tests and dynamically built names (dynamic names need human review). For each flag record: the name used in code (assumed identical in FME), Classic variation type, the call-site default, the identity used (user, account, device), and how callers use the result. Identity and traffic type ambiguity: ask, never default to an anonymous key. Check each name against FME's current naming rules; a name Classic allows but FME rejects is reported and that flag stops, never renamed. Read [evaluation-contract.md](references/evaluation-contract.md) and record, per non-boolean flag, the treatment-to-value map and config shape. Every treatment name must be confirmed from code, tests or the flag owner; there are no defaults, and an unconfirmed mapping stays a flagged open item.

### Phase 4: Design the wrapper and get approval

Follow [wrapper-design.md](references/wrapper-design.md). Present: interface and file locations, the per-flag contract module, provider key name and where each environment supplies it, adapter layout, dependency and lockfile changes, call-site edits, and the test plan. **STOP and wait for explicit approval** of the design and any dependency or config changes. Reconfirm if the plan changes.

### Phase 5: Implement

Make the smallest set of edits that realises the approved design.
- Interoperable: add the provider key with the value Classic to every environment's configuration in the same change. A missing or unknown key fails at startup, so the release is only safe once every environment carries it, including local development, CI and test environments; list them in the approval plan. Only the selected adapter is initialized; the other SDK is not loaded.
- Move call sites onto the wrapper. Keep the call shape the app already uses, and keep defaults at the call site as Classic did.
- Apply the evaluation contract exactly: `control`, unknown treatments and unmapped values return the call-site default and are recorded as degraded evaluations, never as off. No string truthiness. Preserve valid `false`, `0` and empty strings.
- Credentials: reuse the existing secret or configuration mechanism. Never print, request or hardcode an SDK key; server keys never reach a browser or mobile bundle. Provider choice for browsers comes from server-supplied runtime config, not a build-time constant.
- No failover between providers, no evaluating every flag at startup, no shadow evaluation in production.

### Phase 6: Test

In the app's existing framework, add one shared contract suite that runs against a fake implementation of the wrapper interface and against each adapter in its SDK's offline or local mode, plus init tests for missing and unknown provider keys. Cover `control`, unknown treatments, not-ready, valid and malformed config, identity isolation and, on clients, identity switches including the readiness gap. Assert the app's typed decisions, not SDK method calls. Run what is safe; anything not run is marked **not run**. Mocks prove code behavior, not live evaluation.

### Phase 7: Hand off

Interoperable mode: give the team [cutover-runbook.md](references/cutover-runbook.md) adapted to the app: per-environment checks, ring order, rollback and who owns each step. Direct mode: before deploy, verify that the FME flags exist under the same names with the mapped treatments, that the FME SDK key is present in every environment, and that partial-rollout flags were handled as in the runbook preconditions; state that rollback is a redeploy, and ask whether the Classic SDK dependency stays in the manifest or is removed with the approved change. Report the mode, runtime classes, files changed, flags covered, flags stopped (invalid names, unconfirmed mappings), dependency and config changes, tests (passed, failed, not run) and what remains unverified. Never commit, push, deploy or flip an environment as part of this skill.

## Examples

- "Our Node service uses the Harness FF SDK directly; get it ready for FME" - detect, recommend interoperable mode, design the wrapper and approve it, implement with the provider key set to Classic everywhere, hand off the runbook.
- "We want to go straight to FME, no interim" - direct mode: FME adapter behind a wrapper, call sites migrated, redeploy is the rollback.
- "We already have a FeatureFlags service class" - add the provider switch and the second adapter behind it; no second wrapper.
- "A React app renders on the server first" - provider choice comes from server runtime config; never a server key in the bundle. See [runtime-classes.md](references/runtime-classes.md).
- "Copy our Classic flags into FME" - out of scope; say so and point to the official migration guide linked in [concept-mapping.md](references/concept-mapping.md).

## Performance Notes

- Detection answers most questions; stop inspecting once call sites, SDKs and the wrapper question are settled.
- Read only the reference files for the runtime classes in scope.
- The wrapper is the product: spend the effort on its contract and tests, not on documentation of every SDK.

## Troubleshooting

| Problem | Solution |
|---|---|
| Flag name is valid in Classic but not in FME | Report it, stop for that flag, ask the owner; never rename silently |
| Evaluation returns `control` after the switch | Treat as degraded and return the call-site default; check SDK key and environment, readiness, and that the flag exists in that FME environment (owner's prerequisite) |
| Users change treatment at cutover | Bucketing differs between systems; see [cutover-runbook.md](references/cutover-runbook.md) on mid-rollout flags |
| Startup fails on the provider key | Working as designed: set the key explicitly in that environment |
| Cannot find an offline mode for an SDK | Check its current docs; if none, test that adapter against a stubbed SDK and mark live behavior unverified |
| Browser and server disagree on provider | The browser must read the provider from server-supplied runtime config |

## References

- [evaluation-contract.md](references/evaluation-contract.md) - type mapping, defaults, `control`, degraded-evaluation recording
- [wrapper-design.md](references/wrapper-design.md) - interface, adapters, provider key, lifecycle, extension rules
- [concept-mapping.md](references/concept-mapping.md) - Classic vs FME differences that affect code, live doc links, OpenFeature branch
- [cutover-runbook.md](references/cutover-runbook.md) - verification gate, ring order, monitoring, rollback
- [runtime-classes.md](references/runtime-classes.md) - server, serverless, browser with SSR, mobile
- [concepts.md](../../../references/fme/concepts.md) - treatments, `control`, killed state
