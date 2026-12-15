---
name: migrate-hcli
description: >-
  Rewrite hcli commands in Harness pipeline YAML and shell scripts to harness CLI commands. Use
  when asked to migrate or replace hcli, or to update scripts and pipelines that call hcli.
metadata:
  author: Harness
  version: 1.0.0
  mcp-server: none
  summary: Rewrite hcli commands in pipelines and scripts to harness CLI commands
license: Apache-2.0
compatibility: Works on local files; no MCP server required
---

# Migrate hcli

Rewrite `hcli noun verb --flags` usage to `harness verb noun --flags` in pipeline YAML and shell
scripts. Rewrite what maps cleanly, and report the rest with a reason.

## Instructions

Load [commands.yaml](references/commands.yaml) (the command map) and
[rules.md](references/rules.md) (what is reported instead of rewritten, authentication, and the
map format) before editing anything.

### Step 1: Find hcli usages

Search the files the user pointed at (or the repo) for `hcli` used as a command:

- Pipeline YAML: `run` step commands, `script` blocks, templates, and step `command:` fields.
- Shell scripts, Makefiles, Dockerfiles `RUN` lines, and CI config in other formats.

Match `hcli` where it is executed: at the start of a command, after `|`, `&&`, `;`, `$(`, or a
path (`/usr/bin/hcli`, `hcli.exe`). Treat commented-out commands (`# hcli cov upload`) the same
way, so they are correct if uncommented. In prose comments, change `hcli` to `harness` when it
means the tool. Leave URLs, file names, image names, and history ("migrated from hcli") alone.
Keep the surrounding quoting, line continuations and `<+...>` expressions intact.

### Step 2: Rewrite each command

For each usage, find the longest matching `hcli` path in `commands.yaml`, then:

1. Replace it with the `harness` command.
2. Delete every flag in `remove_flags`, with its value.
3. Apply the command's `flags` (rename, remove, or manual) and `env` renames. Copy all other
   flags unchanged.

Flags appear as `--flag value` and `--flag=value`, so handle both forms in steps 2 and 3. Leave
other `HCLI`-named environment variables as they are and mention them in the report.
4. Apply `args` for positional changes.
5. Leave `status: error` commands and `manual` flags as they are, and record them.

Do not add `--profile`, credentials, or install steps (see rules.md).

### Optional: look up the CLI

If something is ambiguous or you need more detail (authentication, a flag, how a command
behaves) and `harness` is installed, run `harness` with no arguments or `harness <verb> <noun>
--help`. The map takes precedence over what the installed version prints.

### Step 3: Report

Summarize per file: what was rewritten, and a list of items needing attention, each with the file,
line, original text, and the reason:

- errors (not rewritten)
- manual flags and steps that pass their own access token
- uses of `hcli` you could not parse, and mentions in comments you were unsure about

Close with the `harness` on PATH note from rules.md.

## Examples

```
hcli cov upload --file coverage.out --endpoint $EP --api-key $KEY
-> harness push coverage --file coverage.out

hcli cov wait-until --gt 70 --timeout 10m
-> harness execute coverage:wait_until --gt 70 --wait-timeout 10m

hcli test-management flaky get --repo myrepo --account-id acc1
-> harness get flaky-test --repo myrepo

hcli test-reports upload a.xml b.xml
-> harness push test_report --files a.xml --files b.xml
```

## Performance Notes

- Prefer reporting over guessing. An unrewritten usage with a clear reason is better than a wrong
  rewrite.
- Rewrite all usages in a file in one pass so the report shows the whole file.

## Troubleshooting

- **A command is not in commands.yaml:** report it as unmapped. Do not invent a replacement.
- **Flag unknown to the map:** copy it unchanged and mention it in the report.
- **Command built from variables** (for example `hcli $SUBCMD`): report it as unparsed.
