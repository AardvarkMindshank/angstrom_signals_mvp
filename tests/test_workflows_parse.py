"""Every GitHub workflow file must be valid YAML (20 Dec 2026: Apply SQL's first run failed before starting, because
`--only-binary=:all:` in a plain line read as a YAML key)."""
from pathlib import Path

import yaml


def test_every_workflow_parses():
    files = sorted(Path(".github/workflows").glob("*.yml"))
    assert files
    for f in files:
        doc = yaml.safe_load(f.read_text())
        assert isinstance(doc, dict) and doc.get("jobs"), f.name
