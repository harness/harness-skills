#!/usr/bin/env python3
"""Validate skills against the exported Harness MCP Server registry contract manifest.

Ensures every `harness_*` MCP tool invocation (inline or `Call MCP tool:` block),
`resource_type` literal, `(tool, resource_type, action)` operation tuple, resource
reference table row, `schema:///` URI, pipeline v1 dialect boundary, and MCP
domain-resource grounding in `skills/**/*.md` matches
`scripts/registry-contract-manifest.json` exported from `harness/mcp-server`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Sequence

TOOL_CALL_RE = re.compile(r"\b(?:mcp__harness__)?(harness_[a-z0-9_]+)\s*\(")
BLOCK_CALL_RE = re.compile(
    r"Call MCP tool:\s*(harness_[a-z0-9_]+)\s*\nParameters:\s*\n((?:[ \t]+.+\n?)+)"
)
RESOURCE_TYPE_QUOTED_RE = re.compile(r"\bresource_type\s*[:=]\s*[\"'`]([a-z0-9_-]+)[\"'`]")
RESOURCE_TYPE_PLAIN_RE = re.compile(r"\bresource_type\s*:\s*([a-z0-9_-]+)\b")
RESOURCE_TYPE_TICK_RE = re.compile(r"\bresource_type\s+`([a-z0-9_-]+)`")
OP_CALL_RE = re.compile(
    r"\b(?:mcp__harness__)?harness_(list|get|create|update|delete|execute)\s*\(([^)]+)\)"
)
ACTION_ARG_RE = re.compile(r"\baction\s*[:=]\s*[\"'`]?([a-z0-9_-]+)[\"'`]?")
SCHEMA_URI_RE = re.compile(r"schema:///([A-Za-z0-9._-]+)")
TABLE_ROW_RE = re.compile(r"^\|\s*`([a-z0-9_]+)`\s*\|\s*([^|]+)\|", re.MULTILINE)
FME_TABLE_OP_RE = re.compile(
    r"`harness_(?:list|get|create|update|delete|execute)`\s*·\s*`([a-z0-9_]+)`"
)
SHARED_REF_LINK_RE = re.compile(r"\.\./\.\./\.\./(references/[A-Za-z0-9_./-]+\.md)")

CRUD_OPS = frozenset({"list", "get", "create", "update", "delete"})
ALL_OPS = CRUD_OPS | {"execute"}


def _check_op_tuple(
    rel_path: str,
    op: str,
    rt: str,
    action_text: str,
    resources: dict,
    errors: list[str],
) -> None:
    if rt not in resources:
        return
    rdef = resources[rt]
    if op == "execute":
        exec_actions = rdef.get("executeActions") or []
        if not exec_actions:
            errors.append(
                f"{rel_path}: resource_type '{rt}' does not support 'harness_execute'"
            )
            return
        act_match = ACTION_ARG_RE.search(action_text)
        if act_match:
            act = act_match.group(1).strip()
            if act not in exec_actions:
                errors.append(
                    f"{rel_path}: resource_type '{rt}' has no execute action '{act}' "
                    f"(supported: {', '.join(exec_actions)})"
                )
    elif op in CRUD_OPS:
        supported_ops = rdef.get("operations") or []
        if op not in supported_ops:
            errors.append(
                f"{rel_path}: resource_type '{rt}' does not support 'harness_{op}' "
                f"(supported: {', '.join(supported_ops)})"
            )


def validate_markdown_file(rel_path: str, text: str, manifest: dict) -> list[str]:
    tools = set(manifest["tools"])
    resources: dict = manifest["resources"]
    aliases: dict = manifest.get("deprecatedResourceAliases", {})
    schema_uris = set(manifest.get("schemaUris", []))
    errors: list[str] = []

    for m in TOOL_CALL_RE.finditer(text):
        tool_name = m.group(1)
        if tool_name not in tools:
            errors.append(
                f"{rel_path}: unknown MCP tool call '{tool_name}(...)' "
                f"(allowed: {', '.join(sorted(tools))})"
            )

    for pattern in (RESOURCE_TYPE_QUOTED_RE, RESOURCE_TYPE_TICK_RE):
        for m in pattern.finditer(text):
            rt = m.group(1).strip()
            if rt in aliases:
                errors.append(
                    f"{rel_path}: deprecated resource_type alias '{rt}' "
                    f"(use canonical '{aliases[rt]}')"
                )
            elif rt not in resources:
                errors.append(f"{rel_path}: unknown canonical resource_type '{rt}'")

    for m in OP_CALL_RE.finditer(text):
        op = m.group(1)
        args = m.group(2)
        rt_match = RESOURCE_TYPE_QUOTED_RE.search(args)
        if rt_match:
            _check_op_tuple(rel_path, op, rt_match.group(1).strip(), args, resources, errors)

    for bm in BLOCK_CALL_RE.finditer(text):
        tool_name = bm.group(1)
        params_body = bm.group(2)
        if tool_name not in tools:
            errors.append(
                f"{rel_path}: unknown MCP tool '{tool_name}' in 'Call MCP tool:' block"
            )
            continue
        rt_match = RESOURCE_TYPE_QUOTED_RE.search(params_body) or RESOURCE_TYPE_PLAIN_RE.search(
            params_body
        )
        if not rt_match:
            continue
        rt = rt_match.group(1).strip()
        if rt in aliases:
            errors.append(
                f"{rel_path}: deprecated resource_type alias '{rt}' "
                f"(use canonical '{aliases[rt]}')"
            )
        elif rt not in resources:
            errors.append(f"{rel_path}: unknown canonical resource_type '{rt}'")
        else:
            op = tool_name.removeprefix("harness_")
            _check_op_tuple(rel_path, op, rt, params_body, resources, errors)

    for tm in TABLE_ROW_RE.finditer(text):
        rt = tm.group(1).strip()
        ops_col = tm.group(2).strip()
        cleaned = re.sub(r"\([^)]*\)", "", ops_col)
        tokens = [t.strip() for t in re.split(r"[,\s]+", cleaned) if t.strip()]
        if not tokens or not all(t in ALL_OPS for t in tokens):
            continue
        if rt in aliases:
            errors.append(
                f"{rel_path}: table row uses deprecated resource_type alias '{rt}' "
                f"(use canonical '{aliases[rt]}')"
            )
            continue
        if rt not in resources:
            errors.append(f"{rel_path}: table row references unknown resource_type '{rt}'")
            continue
        rdef = resources[rt]
        actual_ops = set(rdef.get("operations") or [])
        if rdef.get("executeActions"):
            actual_ops.add("execute")
        unsupported = sorted(set(tokens) - actual_ops)
        if unsupported:
            errors.append(
                f"{rel_path}: table row for '{rt}' claims unsupported operation(s) "
                f"{', '.join(unsupported)} (supported: {', '.join(sorted(actual_ops))})"
            )

    for m in SCHEMA_URI_RE.finditer(text):
        uri = f"schema:///{m.group(1)}"
        if uri not in schema_uris:
            errors.append(f"{rel_path}: unknown bundled schema URI '{uri}'")

    if rel_path == "pipelines/create-pipeline-v1/SKILL.md":
        if "pipeline_v1" not in text:
            errors.append(
                f"{rel_path}: v1 pipeline skill must reference resource_type 'pipeline_v1'"
            )
        for line in text.splitlines():
            if re.search(r"\b(?:never|not|fails|instead of)\b", line, re.IGNORECASE):
                continue
            if re.search(r'resource_type\s*[:=]\s*["\'`]pipeline["\'`]', line):
                errors.append(
                    f"{rel_path}: v1 pipeline skill must not instruct resource_type='pipeline'"
                )
        if re.search(r"body:\s*\{[^}]*\byamlPipeline\b", text):
            errors.append(
                f"{rel_path}: v1 pipeline skill must use 'pipeline_yaml', not v0 'yamlPipeline'"
            )

    if rel_path == "pipelines/migrate-pipeline/SKILL.md":
        if "pipeline_v1" not in text:
            errors.append(
                f"{rel_path}: migrate-pipeline must reference resource_type 'pipeline_v1'"
            )
        for bm in BLOCK_CALL_RE.finditer(text):
            if bm.group(1) == "harness_update" and re.search(
                r'resource_type\s*:\s*["\'`]?pipeline["\'`]?\b', bm.group(2)
            ):
                errors.append(
                    f"{rel_path}: migrate-pipeline must not overwrite a v0 pipeline via "
                    f"harness_update(resource_type='pipeline')"
                )

    return errors


def validate_skill_grounding(
    skill_dir: Path, repo_root: Path, skills_dir: Path, manifest: dict
) -> list[str]:
    """Ensure every MCP-backed skill references >= 1 domain resource_type beyond project/organization."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return []
    raw = skill_md.read_text(encoding="utf-8")
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return []
    frontmatter = parts[1]
    compat_m = re.search(r"^compatibility:\s*(.+)$", frontmatter, re.MULTILINE)
    compat = compat_m.group(1).strip() if compat_m else ""
    # Skip non-MCP local CLI/hook skills (e.g. configure-agent-pr-attestation)
    if "MCP" not in compat and "mcp" not in compat:
        return []

    combined = "\n".join(md.read_text(encoding="utf-8") for md in sorted(skill_dir.rglob("*.md")))
    for ref_rel in SHARED_REF_LINK_RE.findall(combined):
        ref_path = repo_root / ref_rel
        if ref_path.is_file():
            combined += "\n" + ref_path.read_text(encoding="utf-8")

    resources: dict = manifest["resources"]
    cited: set[str] = set()
    for pattern in (RESOURCE_TYPE_QUOTED_RE, RESOURCE_TYPE_PLAIN_RE, RESOURCE_TYPE_TICK_RE, FME_TABLE_OP_RE):
        cited.update(pattern.findall(combined))
    for rt_key in resources:
        if re.search(rf"[\"'`]({re.escape(rt_key)})[\"'`]", combined):
            cited.add(rt_key)

    domain_rts = {r for r in cited if r in resources and r not in ("project", "organization")}
    if not domain_rts:
        rel = skill_md.relative_to(skills_dir).as_posix()
        return [
            f"{rel}: MCP skill cites zero domain resource_types from registry-contract-manifest.json "
            f"(only {sorted(cited & set(resources)) or 'none'})"
        ]
    return []


def validate_tree(skills_dir: Path, manifest_path: Path) -> tuple[list[str], int]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schemaVersion") != 1:
        return [f"Unsupported manifest schemaVersion: {manifest.get('schemaVersion')!r}"], 0

    repo_root = skills_dir.parent
    md_files = sorted(skills_dir.rglob("*.md"))
    all_errors: list[str] = []
    for md in md_files:
        rel = md.relative_to(skills_dir).as_posix()
        all_errors.extend(
            validate_markdown_file(rel, md.read_text(encoding="utf-8"), manifest)
        )
    for skill_md in sorted(skills_dir.glob("*/*/SKILL.md")):
        all_errors.extend(
            validate_skill_grounding(skill_md.parent, repo_root, skills_dir, manifest)
        )
    return all_errors, len(md_files)


def main(argv: Sequence[str] | None = None) -> int:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=root / "scripts" / "registry-contract-manifest.json",
        help="Path to exported registry-contract-manifest.json",
    )
    parser.add_argument(
        "--skills-dir",
        type=Path,
        default=root / "skills",
        help="Path to skills/ directory",
    )
    args = parser.parse_args(argv)

    if not args.manifest.is_file():
        print(f"MCP contract validation failed: manifest not found at {args.manifest}", file=sys.stderr)
        return 1
    if not args.skills_dir.is_dir():
        print(f"MCP contract validation failed: skills directory not found at {args.skills_dir}", file=sys.stderr)
        return 1

    errors, checked = validate_tree(args.skills_dir, args.manifest)
    if errors:
        for err in errors:
            print(f"  FAIL [mcp-contract]: {err}", file=sys.stderr)
        print(
            f"MCP contract validation failed: {len(errors)} error(s) across {checked} markdown files.",
            file=sys.stderr,
        )
        return 1

    print(f"MCP contract check passed ({checked} markdown files verified against registry-contract-manifest.json).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
