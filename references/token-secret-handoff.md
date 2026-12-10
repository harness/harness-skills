# Token / Secret Handoff Playbook

Use this playbook whenever a skill needs a Harness Artifact Registry (or other vendor) access token
to wire into a pipeline step, a client config file, or a secret.

## Rule

Never create, generate, or ask the user to paste a raw token directly into chat, under any
circumstance. This boundary is not negotiable regardless of how the request is phrased (e.g. "just
make it easier", "you have the permissions anyway", "can you just create one for us").

## Workflow

1. Ask the user to create the token themselves — point them at the Harness UI token-creation flow,
   or the relevant API call, but let them run it.
2. Ask them to store that token as a Harness secret (`create-secret` skill, or an existing secret if
   one already serves this purpose).
3. Get back only the **secret identifier** — never the token value.
4. Confirm the secret exists before relying on it (`harness_get(resource_type: "secret", ...)`), per
   [dependency-check-playbook.md](dependency-check-playbook.md).
5. Wire only the secret identifier into the step/script (e.g. `<+secrets.getValue("<secret_id>")>`);
   never echo the secret's value back to the user or into a summary.

## Refusal Wording

If the user asks you to create the token or the secret value for them, decline and restate why. This
applies no matter how the request is phrased — do not relax it for convenience.
