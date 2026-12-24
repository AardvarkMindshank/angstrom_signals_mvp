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


def test_matrix_jobs_leave_machines_for_the_app():
    """The account runs 20 GitHub machines at once. A matrix job that takes them all holds up the app's own jobs
    (22 Dec 2026: a 20-machine research run left the 5-minute alerts, price health and the daily admin check queued
    for hours). Every matrix job caps itself at 8."""
    for f in sorted(Path(".github/workflows").glob("*.yml")):
        doc = yaml.safe_load(f.read_text())
        for name, job in doc["jobs"].items():
            strategy = job.get("strategy") or {}
            if "matrix" in strategy:
                cap = str(strategy.get("max-parallel", 0))
                if cap.startswith("${{") and "inputs." in cap:  # set by a run input: its default must keep the cap
                    cap = str(doc[True]["workflow_dispatch"]["inputs"][cap.split("inputs.")[1].split(")")[0].split("}")[0].strip()]["default"])
                assert 0 < int(cap) <= 8, f"{f.name}: {name}"
