"""Every GitHub workflow file must be valid YAML (20 Dec 2026: Apply SQL's first run failed before starting, because
`--only-binary=:all:` in a plain line read as a YAML key)."""
import re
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


def test_a_timed_job_never_hides_a_failure_behind_tee():
    """24 Dec 2026: "python job.py | tee out.txt" passes when job.py fails, unless the shell has pipefail. The share
    list failed to save on four nights and every run was green."""
    import data_map

    for job in data_map.load()["jobs"]:
        doc = yaml.safe_load((Path(".github/workflows") / job["file"]).read_text())
        for name, body in doc["jobs"].items():
            for step in body.get("steps") or []:
                run = str(step.get("run") or "")
                if re.search(r"python[^|]*\|\s*tee", run):
                    assert step.get("shell") == "bash" or "pipefail" in run or "PIPESTATUS" in run, f"{job['file']}: {step.get('name')}"
