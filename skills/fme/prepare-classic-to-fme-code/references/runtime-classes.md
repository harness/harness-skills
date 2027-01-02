# Runtime Classes

Choose SDKs by runtime class, not by language alone. An app can span several classes (a server-rendered web app is a server plus a browser). Confirm SDK specifics in the current docs linked from [concept-mapping.md](concept-mapping.md).

## Long-lived server

- One SDK client or factory per configured environment, created at startup and shut down with the application. Never one per request.
- Server-side SDK key. Pass the subject (key, traffic type, attributes) on each evaluation; do not keep request identity on the shared client.
- Bounded startup wait: wait for ready up to a limit, then serve call-site defaults and record them rather than blocking the process forever.
- Evaluate at the point of use, not for every flag at the start of a request.

## Serverless and short-lived

- Initialization cost recurs per cold start: create the client outside the handler, reuse it across invocations, and keep the bounded ready wait short.
- Make sure pending impressions and events are flushed before the runtime freezes, if the SDK requires it.
- The provider key is read at cold start; a flip takes effect as instances recycle, so plan rollback latency accordingly.

## Browser, with or without server rendering

- Client-side SDK key only. A server key never appears in a bundle or a server-rendered payload.
- Inspect both halves of a server-rendered app. The provider must come from server-supplied runtime config so the server-rendered output and the hydrated client use the same provider.
- Bind the SDK to the intended identity. On login, logout or account switch use the SDK's supported identity transition or replace the client; never render the previous identity's result while waiting. Subscribe to readiness and updates as needed and clean up clients and listeners at the right lifecycle boundary.
- Client-side flags are not authorization: enforce access on the server. Do not send sensitive attributes to a public client.
- Lazy-load the unselected SDK so it stays out of the initial bundle and makes no requests unless selected.

## Mobile

- Client-side SDK key. The binary ships both adapters in interoperable mode, so account for binary size.
- A server-side flip does not reach installed apps. Read the provider from remote configuration before SDK initialization, or gate the change on a release. Old versions keep using Classic.
- Identity changes follow the same rules as browsers.

## Any class

- Use the application's configuration and secret mechanisms. Never print, request or hardcode a key.
- Test identity switches and the readiness gap on clients, and identity isolation under concurrency on servers.
