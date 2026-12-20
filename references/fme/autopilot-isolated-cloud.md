# FME Autopilot isolated cloud environment

Use this runbook to validate FME Autopilot changes without modifying the shared daemon, its settings, active sessions, or non-FME workloads.

## Safety model

- Use a separate base-image environment with user-only visibility during validation.
- Use a separate Expert with no production trigger.
- Keep all test sessions on the base-image environment. A daemon or pool route is a failed test.
- Do not change shared `settings.json`, restart a shared daemon, or migrate existing sessions.
- Add a Slack trigger only for a private test channel containing the authorized tester and bot.
- Production cutover requires separate approval after every release gate passes.

## Architecture

Each top-level cloud session receives its own VM snapshot. Repository indexes, processes, watchers, uncommitted files, and session-local settings stay inside that VM. A second session must have different kernel and CLI boot identities and must not contain the first session's sentinel or processes.

The isolated test Expert uses:

```yaml
spec:
  expert:
    visibility: user
    environment:
      type: base_image
      id: <isolated-environment-id>
  triggers: []
```

The environment starts with no repository collection. Add only the repository required for the validation scenario.

## Repository-scoped indexing

The cloud startup default can permit the whole `/workspace` parent. Before adding repository content, replace the session image's indexing setting with the exact repository path:

```json
{
  "indexingAllowDirs": [
    "/workspace/repos/<repository>"
  ],
  "indexingDenyDirs": []
}
```

Do not add a deny rule for `/workspace` or another parent. Runtime evaluation checks deny matches before allow matches, so a parent deny also blocks an allowed child repository. With only the exact allow entry, unrelated paths remain unapproved and non-interactive startup leaves them unindexed.

Verify all of the following in a fresh session:

1. The exact repository is the only allowed workspace.
2. Semantic retrieval against that repository returns real source or document evidence.
3. Retrieval against `/workspace` reports `Unknown workspace` and lists only the exact repository as valid.
4. Indexer logs name the exact repository, not a multi-repository parent.
5. Process and watcher logs contain no other session's agent ID.

## Cross-session isolation test

1. In session A, record kernel and CLI boot IDs and create a sentinel outside the repository.
2. Start session B from the same environment.
3. Require different kernel and CLI boot IDs.
4. Require session A's sentinel to be absent from session B.
5. Require no process, lock file, or watcher log owned by session A in session B.
6. Exercise semantic retrieval in both sessions and record watcher roots and counts.

Do not infer idle-watcher release from a second session starting. Measure old PIDs and watcher roots again after session A pauses or resumes. If procfs does not expose per-watch records, report that limitation instead of claiming zero watchers.

## Continuity state

Keep isolated validation state separate from the live ledger:

```text
fme/experts/fme-autopilot-isolated-test/state/
  claims/<jira-key>.json
  roots/<root-timestamp>.json
```

Create Jira claims with `auggie cloud vfs put` and no `--overwrite` or `--base-seq`. The default create-only behavior rejects an existing claim. Read the claim after a duplicate attempt and require the original owner to remain unchanged.

Update root records with the latest `--base-seq`. Unrelated roots use different files and do not contend. A stale sequence must fail with `409 Conflict`; reread before merging only that root's changes.

Create-only claims prevent duplicate work after an Expert session starts. They do not prove pre-session deduplication or durable queueing.

## Event and response validation

Use real events owned by the isolated session:

- A one-time scheduled event for lifecycle testing.
- A private Slack channel with a human root and threaded reply.
- A real PR with current-head check and comment events.

For each event, record the delivering agent ID, subscription ID, event timestamp, and resulting external effects. Require one canonical response and no duplicate branch, PR, subscription, or Slack message after replay or recovery.

Set `final_response_pending` before waiting for checks or evidence. Clear it only after the final Slack response or precise blocker is posted and verified by thread readback.

## Capacity boundary

Per-session VMs isolate host resources, but they do not provide durable pre-session admission. Trigger rate limits, provider startup waits, daemon `maxAgents`, and an in-VM heavy-work lock are not durable ticket queues.

Do not run a production batch or claim queueing until the platform provides an atomic pre-session admission mechanism with durable queued state and no process or index creation for excess tickets.

## Rollback

- Disable the isolated test trigger.
- Do not route any new session to the test Expert.
- Restore the test Expert's previous environment bundle with its exported `resourceVersion` if only test routing changed.
- Keep existing sessions on their original environments.
- Reconcile test events before deleting any test subscription.
- Never roll back by changing the shared daemon or enabling both old and new root triggers for the same channel.

## Release evidence

Record actual session URLs, environment IDs, boot IDs, retrieval results, watcher logs, VFS sequence results, event deliveries, and response readbacks. Static configuration inspection alone is not proof of lifecycle reliability. Any unsupported or unverified scenario remains an explicit release blocker.
