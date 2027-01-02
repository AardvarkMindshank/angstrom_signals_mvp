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


def test_a_run_on_a_work_branch_does_not_stop_the_real_job(tmp_path):
    """W14: the starter asks only about runs on main. The real function, with a stand-in for gh that knows of one
    recent run on a branch."""
    import subprocess
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / ".github/workflows/alerts.yml").read_text()
    body = text[text.index("start_if_quiet() {"):]
    body = body[:body.index("\n          }") + len("\n          }")]
    fake = tmp_path / "gh"
    fake.write_text('#!/bin/bash\nif [ "$2" = list ]; then [[ "$*" == *"--branch main"* ]] && echo 0 || echo 1\n'
                    'else echo "started $3"; fi\n')
    fake.chmod(0o755)
    out = subprocess.run(["bash", "-c", body + "\nstart_if_quiet equity-universe.yml 600"], capture_output=True,
                         text=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin", "GITHUB_REPOSITORY": "x/y"}).stdout
    assert out.strip() == "started equity-universe.yml"


def test_the_yahoo_tool_has_one_version_everywhere():
    """An update to yfinance can change prices or sessions, so every job uses the app's version (step 8)."""
    import pathlib, re
    root = pathlib.Path(__file__).resolve().parent.parent
    pinned = re.search(r"^yfinance==([\d.]+)", (root / "requirements.txt").read_text(), re.M)
    assert pinned
    for path in sorted((root / ".github/workflows").glob("*.yml")):
        for line in path.read_text().splitlines():
            if "pip install" in line and re.search(r"\byfinance\b", line) and "-r requirements.txt" not in line:
                assert f"yfinance=={pinned[1]}" in line, path.name


def test_every_weather_has_its_own_music():
    """25 Dec 2026: fair weather was given changeable weather's track for an hour."""
    import daily_video

    assert len(set(daily_video.MUSIC.values())) == 5


def test_the_test_machine_has_the_data_services_packages():
    """Weekly review F12, 26 Dec 2026: without them the sign-in, key, private-file and order-ticket tests were quietly
    skipped on GitHub. On GitHub's Tests run they must be there; elsewhere the requirement file must ask for them."""
    import importlib.util
    import os
    assert "-r service/requirements.txt" in Path("requirements-dev.txt").read_text(encoding="utf-8")
    if os.environ.get("GITHUB_WORKFLOW") == "Tests":
        assert importlib.util.find_spec("fastapi") and importlib.util.find_spec("jwt")


def test_commodity_prices_are_tried_again_after_yahoo_completes_the_day():
    """H15 (30 and 31 Dec 2026): Yahoo's commodity row for the day is blank until about 04:00 UTC and complete by
    06:50, so both evening passes left the session out. The 5-minute worker's own lines for futures-recorder, run
    for every minute of the week: a pass must start between 05:00 and 06:50 UTC after each New York session
    (Tuesday to Saturday morning), and the evening one must stay."""
    import subprocess
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / ".github/workflows/alerts.yml").read_text()
    lines = [l.strip() for l in text.splitlines() if "start_if_quiet futures-recorder.yml" in l]
    assert lines
    script = "start_if_quiet() { echo \"$d $h $m\"; }\n" + \
        "for d in 1 2 3 4 5 6 7; do for h in $(seq 0 23); do for m in $(seq 0 59); do\n" + "\n".join(lines) + "\ndone; done; done"
    starts = {tuple(map(int, s.split())) for s in subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout.split("\n") if s}
    for d in range(2, 7):
        assert any(x[0] == d and (5, 0) <= (x[1], x[2]) <= (6, 50) for x in starts), f"no morning pass on day {d}"
    for d in range(1, 6):
        assert any(x[0] == d and x[1] == 23 for x in starts), f"no evening pass on day {d}"
    assert not any(x[0] in (1, 7) and x[1] < 12 for x in starts)     # Sunday and Monday mornings follow no session


def test_both_test_runs_install_the_same_list():
    """2 Jan 2027: every pull request failed one test ("No module named 'fastapi'") that passed on main: checks.yml kept its
    own list of packages, so the fix made in tests.yml on 24 Dec never reached it."""
    for f in ("tests.yml", "checks.yml"):
        jobs = yaml.safe_load((Path(".github/workflows") / f).read_text())["jobs"]
        runs = [s.get("run", "") for j in jobs.values() for s in j["steps"]]
        assert any("pip install -r requirements-dev.txt" in r for r in runs), f
