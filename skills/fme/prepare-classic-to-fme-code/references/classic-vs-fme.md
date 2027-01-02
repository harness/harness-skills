# Classic vs FME, and Cutover

What differs between the two systems where it reaches the wrapper or its tests, the live documentation to read, and what the team does after the wrapper ships. Flag-side differences (targeting rules, segments, prerequisites, operators) belong to whoever manages the FME flags; this skill does not translate them. Items were checked against docs and SDK sources at authoring time and docs move, so confirm against the installed SDK versions and the pages below before relying on a detail.

## Documentation to read at run time

Resolve pages through `https://developer.harness.io/llms.txt`; each page also has a `.md` version. Do not rely on older paths that include a `/docs/` prefix, which may 404.

- [Classic to FME migration guide](https://developer.harness.io/feature-flags-classic/new-to-feature-flags-classic/migrate-to-fme)
- [Install the FME SDK](https://developer.harness.io/feature-management-experimentation/new-to-fme/get-started/install-the-sdk)
- [Build a resilient integration](https://developer.harness.io/feature-management-experimentation/new-to-fme/get-started/build-a-resilient-integration)
- [Validate SDK setup](https://developer.harness.io/feature-management-experimentation/new-to-fme/sdks-and-customer-deployed-components/validate-sdk-setup)
- [FME server-side SDKs](https://developer.harness.io/feature-management-experimentation/new-to-fme/sdks-and-customer-deployed-components/server-side-sdks) and [client-side SDKs](https://developer.harness.io/feature-management-experimentation/new-to-fme/sdks-and-customer-deployed-components/client-side-sdks)
- [Fallback treatment](https://developer.harness.io/feature-management-experimentation/use-fme/feature-management/setup/fallback-treatment) and [control treatment](https://developer.harness.io/feature-management-experimentation/use-fme/feature-management/setup/control-treatment)
- [Maintaining consistent treatments](https://developer.harness.io/feature-management-experimentation/use-fme/feature-management/manage-feature-flags/maintaining-consistent-treatments)
- [Classic client-side and server-side SDKs](https://developer.harness.io/feature-flags-classic/use-feature-flags-classic/use-ff-classic/ff-sdks/sdk-overview/client-side-and-server-side-sdks)

## Differences that reach the wrapper

| Area | Classic | FME | Effect on the wrapper |
|---|---|---|---|
| Value types | Boolean, string, number, JSON variations | String treatment plus an optional config string | Per-flag treatment-to-value map; JSON and numbers via config |
| Default | Default passed on each call; also returned on a type mismatch | `control` when it cannot evaluate; optional SDK-level fallback treatments with minimum SDK versions | Keep the call-site default; treat `control` as failure; do not configure SDK-level fallback treatments in the adapter |
| Identity | Target with identifier and attributes | Key, traffic type and attributes passed at evaluation; matching and bucketing keys can differ; traffic type cannot change on a flag | Resolve identity once; confirm traffic type with the owner |
| Bucketing | Hash inputs differ from FME | Per-flag seed | Users in a partial rollout can change treatment at cutover; see the cutover runbook below |
| Flag naming | Identifiers may start with an underscore or contain a dollar sign | Must start with a letter and use a restricted character set, plus reserved words | Detect invalid names during inventory; report, do not rename |
| SDK keys | Server and client keys per environment | Server and client SDK keys per environment; not interchangeable with Classic keys | Separate key per provider and environment |
| Readiness | Server SDKs cache and evaluate locally; client SDKs receive results evaluated on the server (Node calls are asynchronous) | `control` before ready; synchronous evaluation after ready; standard client SDKs download rules, thin clients evaluate remotely | Wrapper owns readiness and a bounded wait |
| Offline and test | Check the installed SDK docs; some setups use the Relay Proxy | Localhost mode | Adapter tests use each SDK's offline mode, or a stub if none exists |
| Events | Analytics are sent automatically | Impressions plus explicit `track()` events | Out of scope here; hand metrics to `/instrument-metric` |
| Versions | n/a | Older SDKs ignore newer features (prerequisites, fallback treatments) or return `control` for unsupported matchers | Pin FME SDK versions at or above what the flags need; ask the flag owner |
| Unsupported platforms | n/a | No FME SDK for some platforms | Check the supported SDK list before choosing an adapter |

## OpenFeature branch

Classic Feature Flags has little OpenFeature support: the only Classic provider found is a community or alpha project (Go), so do not plan around one. FME publishes official OpenFeature providers for many languages (see the [OpenFeature providers page](https://developer.harness.io/feature-management-experimentation/new-to-fme/sdks-and-customer-deployed-components/openfeature-providers)).

Use this branch only if the app already evaluates through OpenFeature. Then the wrapper may not be needed: verify which provider the app actually uses and what it targets, and the change is mostly a provider swap driven by the provider key. Check how the FME provider maps treatments to boolean, string and object values, since booleans accept only specific treatment names and config can live in flag metadata. Keep the provider key and the evaluation contract.

Do not adopt OpenFeature as the wrapper for apps that do not already use it: a Classic provider would have to be written and maintained per language.

## Cutover runbook (interoperable mode)

What the team does after the wrapper ships, to move each environment from Classic to FME by configuration. Adapt it to the app and hand it over; this skill never flips an environment. Removing Classic afterwards is a separate item customers do whenever they choose and is not covered here.

### Preconditions the owner confirms

- The provider key is set explicitly in every environment, currently to Classic, and the release carrying the wrapper is deployed everywhere.
- The FME flags used by the code exist in the target FME environment under the same names, with the intended treatments. This skill does not check or create them.
- An FME SDK key of the right type exists for the target environment in the app's secret store.
- The FME SDK versions in use meet the minimums the flags rely on.
- Flags that are mid-rollout (partial percentages) are listed. Bucketing differs between systems, so their users can change treatment at the flip. Decide per flag: move to 0 or 100 first, target explicit cohorts, or accept and announce.

### Gate before flipping an environment

1. The shared contract suite and both adapter suites pass in CI.
2. Non-production dark run: a throwaway script or test outside the wrapper and the request path (the wrapper itself never evaluates both providers) evaluates a fixed corpus of subjects and flags against both providers and compares typed decisions. Differences are explained or accepted by the owner. Do not shadow-evaluate with real keys in production: it creates impressions for exposures users never had.
3. The guide's no-op flag check passes in the target environment: the SDK key is valid, the SDK reaches ready in acceptable time, and streaming or polling works through any proxy. See the validate SDK setup page linked above.
4. Rollback has been drilled in a non-production environment and its real latency is known.

### Flip

- Lowest environment first, then each higher one. Within an environment with many instances, flip by ring (canary, partial, all); allow the mixed state only for flags where the two providers are known to agree.
- The flip is a configuration change to the provider key followed by a restart, because the choice is made at initialization.
- Watch, for an agreed bake time: SDK ready time, degraded-evaluation rate (`control`, unmapped, fallback), error rates and the app's own KPIs. A rising degraded rate is the signal to roll back.

### Rollback

Set the provider key back to Classic and restart. State the expected duration up front; it is not instant. Keep Classic keys and configuration valid for as long as rollback must remain possible.

### Browser and mobile

- Browsers read the provider from server-supplied runtime config, never from a build-time constant, so client and server cannot disagree.
- A mobile binary cannot be flipped by server config alone. Read the provider from remote configuration before SDK initialization, or accept a release-gated flip. Old app versions stay on Classic, so keep Classic working until the minimum supported app version has moved on.
- Long-lived client sessions keep their provider until restart.

### Report back

Per environment: date flipped, ring order, bake time, degraded-evaluation rate before and after, any flags handled specially, and the rollback drill result.
