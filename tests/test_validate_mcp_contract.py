import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_mcp_contract import validate_markdown_file, validate_skill_grounding

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads(
    (REPO_ROOT / "scripts" / "registry-contract-manifest.json").read_text(encoding="utf-8")
)


class ValidateMcpContractTests(unittest.TestCase):
    def test_catches_multiline_block_and_table_drift(self) -> None:
        sample = """# Sample

```
Call MCP tool: harness_get
Parameters:
  resource_type: "cost_breakdown"
```

| Resource Type | Operations | Description |
|---|---|---|
| `scs_opa_policy` | list | Nonexistent |
| `scs_sbom` | list, get | Wrong list op |
"""
        errors = validate_markdown_file("sample/SKILL.md", sample, MANIFEST)
        self.assertTrue(any("resource_type 'cost_breakdown' does not support 'harness_get'" in e for e in errors))
        self.assertTrue(any("unknown resource_type 'scs_opa_policy'" in e for e in errors))
        self.assertTrue(any("table row for 'scs_sbom' claims unsupported operation(s) list" in e for e in errors))

    def test_catches_migrate_pipeline_in_place_v0_overwrite(self) -> None:
        sample = """# Migrate

```
Call MCP tool: harness_update
Parameters:
  resource_type: "pipeline"
  body: <v1 yaml>
```
"""
        errors = validate_markdown_file("pipelines/migrate-pipeline/SKILL.md", sample, MANIFEST)
        self.assertTrue(any("must reference resource_type 'pipeline_v1'" in e for e in errors))
        self.assertTrue(any("must not overwrite a v0 pipeline" in e for e in errors))

    def test_catches_zero_domain_endpoint_vaporware_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = root / "skills" / "cat" / "vaporware"
            sdir.mkdir(parents=True)
            (sdir / "SKILL.md").write_text(
                """---
name: vaporware
description: Fake skill
compatibility: Requires Harness MCP v2 server
---

```
Call MCP tool: harness_list
Parameters:
  resource_type: "project"
```
""",
                encoding="utf-8",
            )
            errors = validate_skill_grounding(sdir, root, root / "skills", MANIFEST)
            self.assertEqual(len(errors), 1)
            self.assertIn("cites zero domain resource_types", errors[0])


if __name__ == "__main__":
    unittest.main()
