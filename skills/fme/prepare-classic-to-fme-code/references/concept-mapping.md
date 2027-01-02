# Concept Mapping: Classic vs FME, as it affects code

Only the differences the wrapper or its tests must account for. Flag-side differences (targeting rules, segments, prerequisites, operators) belong to whoever manages the FME flags; this skill does not translate them. Items were checked against the docs and SDK sources at authoring time and docs move, so confirm against the installed SDK versions and the pages below before relying on a detail.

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
| Bucketing | Hash inputs differ from FME | Per-flag seed | Users in a partial rollout can change treatment at cutover; see the runbook |
| Flag naming | Identifiers may start with an underscore or contain a dollar sign | Must start with a letter and use a restricted character set, plus reserved words | Detect invalid names during inventory; report, do not rename |
| SDK keys | Server and client keys per environment | Server and client SDK keys per environment; not interchangeable with Classic keys | Separate key per provider and environment |
| Readiness | Server SDKs cache and evaluate locally; client SDKs receive results evaluated on the server (Node calls are asynchronous) | `control` before ready; synchronous evaluation after ready; standard client SDKs download rules, thin clients evaluate remotely | Wrapper owns readiness and a bounded wait |
| Offline and test | Check the installed SDK docs; some setups use the Relay Proxy | Localhost mode | Adapter tests use each SDK's offline mode, or a stub if none exists |
| Events | Analytics are sent automatically | Impressions plus explicit `track()` events | Out of scope here; hand metrics to `/instrument-metric` |
| Versions | n/a | Older SDKs ignore newer features (prerequisites, fallback treatments) or return `control` for unsupported matchers | Pin FME SDK versions at or above what the flags need; ask the flag owner |
| Unsupported platforms | n/a | No FME SDK for some platforms | Check the supported SDK list before choosing an adapter |

## OpenFeature branch

If the app already evaluates through OpenFeature, the wrapper may not be needed: the migration is mostly swapping the provider. FME publishes official OpenFeature providers for many languages (see the [OpenFeature providers page](https://developer.harness.io/feature-management-experimentation/new-to-fme/sdks-and-customer-deployed-components/openfeature-providers)); a Classic provider was found only as a community or alpha project, so verify what the app actually uses. Check how the FME provider maps treatments to boolean, string and object values, since booleans accept only specific treatment names and config can live in flag metadata. Keep the provider key and the evaluation contract; the adapter becomes a provider selection.

Do not adopt OpenFeature as the wrapper for apps that do not already use it: a Classic provider would have to be written and maintained per language.
