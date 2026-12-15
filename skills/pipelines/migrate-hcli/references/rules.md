# Migration rules

## Commands that are reported, not rewritten

| hcli usage | Level | Message |
|---|---|---|
| `hcli htx print-hashes` | error | Deprecated. Not for use in production or scripts. No replacement. |
| `hcli htx` outside a pipeline (local `-p N` mode) | error | Unsupported in harness. |
| `hcli htx --enable-coverage`, `--disable-coverage` | manual | No harness equivalent yet. Leave unchanged. |
| `--api-key` with a user-supplied token | manual | See Authentication. |

## Authentication

Inside a pipeline step, credentials are injected, so remove these flags and add nothing:
`--endpoint`, `--api-key`, `--account-id`, `--org-id`, `--project-id`, `--legacy-endpoint`,
`--legacy-api-key`.

Do not add `--profile` or `HARNESS_PROFILE`. Either one turns off the injected pipeline
credentials.

A step that passes its own access token (for example `--api-key $PAT`, or a cross-scope
`--target-scope` upload) cannot use the injected credentials. It needs `HARNESS_API_KEY` and
`HARNESS_ACCOUNT`, or a profile. Report it as manual.

## Installation

Do not add or change install steps. Rewrite the command invocations only.

## A different `harness` on PATH

The rewrite assumes `harness` on PATH is the official Harness CLI. If the environment has its
own `harness` script or binary, it would run instead. End the report with a note saying so,
and suggest running `harness version` in a step to confirm.

## commands.yaml format

- `hcli`: command path as typed after `hcli`. Match the longest path.
- `harness`: replacement, written after `harness`.
- `flags`: `old: new` renames; `old: remove` deletes the flag and its value; `old: manual`
  leaves it in place and reports it. Unlisted flags are copied unchanged.
- `env`: `OLD: NEW` renames for environment variables.
- `args`: how positional arguments change, when they do.
- `status: error` with `message`: report and do not rewrite.
- `remove_flags` applies to every command. `global` maps root hcli flags and env vars.
