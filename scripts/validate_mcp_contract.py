#!/usr/bin/env python3
"""Validate skills against the exported Harness MCP Server registry contract manifest.

Ensures every `harness_*` MCP tool invocation, `resource_type` literal,
`(tool, resource_type, action)` operation tuple, `schema:///` URI, and pipeline
dialect boundary in `skills/**/*.md` matches `scripts/registry-contract-manifest.json`
exported from `harness/mcp-server`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Sequence

TOOL_CALL_RE = re.compile(r"\b(?:mcp__harness__)?(harness_[a-z0-9_]+)\s*\(")
RESOURCE_TYPE_QUOTED_RE = re.compile(r"\bresource_type\s*[:=]\s*[\"'`]([a-z0-9_-]+)[\"'`]")
RESOURCE_TYPE_TICK_RE = re.compile(r"\bresource_type\s+`([a-z0-9_-]+)`")
OP_CALL_RE = re.compile(
    r"\b(?:mcp__harness__)?harness_(list|get|create|update|delete|execute)\s*\(([^)]+)\)"
)
ACTION_ARG_RE = re.compile(r"\baction\s*[:=]\s*[\"'`]([a-z0-9_-]+)[\"'`]")
SCHEMA_URI_RE = re.compile(r"schema:///([A-Za-z0-9._-]+)")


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
        if not rt_match:
            continue
        rt = rt_match.group(1).strip()
        if rt not in resources:
            continue
        rdef = resources[rt]
        if op == "execute":
            exec_actions = rdef.get("executeActions") or []
            if not exec_actions:
                errors.append(
                    f"{rel_path}: resource_type '{rt}' does not support 'harness_execute'"
                )
                continue
            act_match = ACTION_ARG_RE.search(args)
            if act_match:
                act = act_match.group(1).strip()
                if act not in exec_actions:
                    errors.append(
                        f"{rel_path}: resource_type '{rt}' has no execute action '{act}' "
                        f"(supported: {', '.join(exec_actions)})"
                    )
        else:
            supported_ops = rdef.get("operations") or []
            if op not in supported_ops:
                errors.append(
                    f"{rel_path}: resource_type '{rt}' does not support 'harness_{op}' "
                    f"(supported: {', '.join(supported_ops)})"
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

    return errors


def validate_tree(skills_dir: Path, manifest_path: Path) -> tuple[list[str], int]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schemaVersion") != 1:
        return [f"Unsupported manifest schemaVersion: {manifest.get('schemaVersion')!r}"], 0

    md_files = sorted(skills_dir.rglob("*.md"))
    all_errors: list[str] = []
    for md in md_files:
        rel = md.relative_to(skills_dir).as_posix()
        all_errors.extend(
            validate_markdown_file(rel, md.read_text(encoding="utf-8"), manifest)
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
