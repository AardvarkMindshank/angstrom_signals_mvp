"""24 Dec 2026, data review step 2: the reports-branch scripts, against a real local git server."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / ".github" / "scripts"
pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="needs git")


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


def run(cwd, script, *args, **env):
    return subprocess.run(["bash", str(SCRIPTS / script), *args], cwd=cwd, capture_output=True, text=True,
                          env={**os.environ, **env})


@pytest.fixture
def job(tmp_path):
    """A server whose reports branch holds a big video and small data, and a fresh job's checkout of main."""
    server, seed, work = tmp_path / "server.git", tmp_path / "seed", tmp_path / "job"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(server))
    git(server, "config", "uploadpack.allowFilter", "true")
    git(server, "config", "uploadpack.allowAnySHA1InWant", "true")
    git(tmp_path, "init", "-q", "-b", "main", str(seed))
    (seed / "app.py").write_text("app")
    git(seed, "add", "-A"); git(seed, "commit", "-qm", "main"); git(seed, "push", "-q", server.as_uri(), "main")
    git(seed, "checkout", "-q", "--orphan", "reports"); git(seed, "rm", "-rfq", ".")
    (seed / "videos").mkdir(); (seed / "videos" / "big.mp4").write_bytes(os.urandom(400_000))
    (seed / "data" / "hourly").mkdir(parents=True)
    for i in range(3):
        (seed / "data" / "hourly" / f"d{i}.json").write_text(f"day {i}")
    git(seed, "add", "-A"); git(seed, "commit", "-qm", "r"); git(seed, "push", "-q", server.as_uri(), "reports")
    git(tmp_path, "clone", "-q", "--depth=1", "-b", "main", server.as_uri(), str(work))
    return server, work


def held(work):
    """Objects this job really has (no lazy download while looking)."""
    out = subprocess.run(["git", "cat-file", "--batch-all-objects", "--batch-check"], cwd=work, capture_output=True,
                         text=True, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}).stdout
    return sum(int(line.split()[2]) for line in out.splitlines() if " blob " in line)


def test_save_adds_files_keeps_the_rest_and_never_downloads_the_videos(job):
    server, work = job
    (work / "out" / "sub").mkdir(parents=True)
    (work / "out" / "a b.json").write_text("one"); (work / "out" / "sub" / "c.json").write_text("two")
    before = git(server, "ls-tree", "-r", "reports")
    for dest, item in (("new", "out"), ("flat", "out/."), ("single/", "out/a b.json")):
        r = run(work, "save_to_reports.sh", dest, item)
        assert r.returncode == 0 and "Saved" in r.stdout, r.stderr
    names = git(server, "ls-tree", "-r", "--name-only", "reports").splitlines()
    assert {"new/out/a b.json", "new/out/sub/c.json", "flat/a b.json", "flat/sub/c.json", "single/a b.json"} <= set(names)
    assert set(before.splitlines()) <= set(git(server, "ls-tree", "-r", "reports").splitlines())
    assert git(server, "show", "reports:new/out/sub/c.json") == "two"
    assert git(server, "rev-list", "--count", "reports") == "4"          # the branch's own history goes on
    assert held(work) < 10_000
    assert "app.py" not in names and git(work, "status", "--porcelain", "-uno") == ""
    again = run(work, "save_to_reports.sh", "new", "out")
    assert again.returncode == 0 and "Nothing new" in again.stdout


def test_save_starts_again_when_another_job_saved_in_between(job):
    server, work = job
    (work / "x.txt").write_text("x")
    hook = server / "hooks" / "pre-receive"
    hook.write_text('#!/bin/sh\nif [ ! -f "$GIT_DIR/../once" ] && [ ! -f once ]; then touch once; exit 1; fi\nexit 0\n')
    hook.chmod(0o755)
    r = run(work, "save_to_reports.sh", "d", "x.txt")
    assert r.returncode == 0 and git(server, "show", "reports:d/x.txt") == "x"


def test_save_fails_loudly_when_the_branch_cannot_be_read(job):
    server, work = job
    (work / "x.txt").write_text("x")
    shutil.move(str(server), str(server) + ".gone")
    assert run(work, "save_to_reports.sh", "d", "x.txt").returncode != 0


def test_save_creates_the_branch_when_there_is_none(job):
    server, work = job
    git(server, "branch", "-D", "reports")
    (work / "x.txt").write_text("x")
    assert run(work, "save_to_reports.sh", "d", "x.txt").returncode == 0
    assert git(server, "ls-tree", "-r", "--name-only", "reports") == "d/x.txt"


def test_read_gets_only_the_wanted_files(job):
    _server, work = job
    r = run(work, "read_reports.sh", "got", "data/hourly")
    assert r.returncode == 0, r.stderr
    assert sorted(p.name for p in (work / "got" / "data" / "hourly").iterdir()) == ["d0.json", "d1.json", "d2.json"]
    assert held(work) < 10_000
    assert run(work, "read_reports.sh", "got", "data/none").returncode == 3
    assert run(work, "read_reports.sh", "got", "data/none", OPTIONAL="1").returncode == 0


def test_save_refuses_to_replace_a_folder_or_drop_a_file(job):
    server, work = job
    before = git(server, "rev-parse", "reports")
    (work / "hourly").write_text("a file where the branch has a folder")
    r = run(work, "save_to_reports.sh", "data", "hourly")
    assert r.returncode == 1 and "would remove" in r.stderr
    (work / "x.txt").write_text("x")
    r = run(work, "save_to_reports.sh", "a//b", "x.txt")
    assert r.returncode == 1 and "Not saved" in r.stderr
    assert git(server, "rev-parse", "reports") == before


def test_save_with_an_accented_name(job):
    server, work = job
    (work / "Café.txt").write_text("x")
    assert run(work, "save_to_reports.sh", "d", "Café.txt").returncode == 0


def test_raw_prices_are_never_published(job):
    server, work = job
    (work / "IRX.csv.gz").write_text("x"); (work / "soundings_grid.json.gz").write_text("x"); (work / "1d").mkdir(); (work / "1d" / "BTC.csv.gz").write_text("x")
    before = git(server, "rev-parse", "reports")
    for dest, item in (("data/prices_equity", "IRX.csv.gz"), ("set_tests/results/x_hashes", "IRX.csv.gz"), ("soundings/abc", "soundings_grid.json.gz"),
                       ("research_prices/now", "1d"), ("equity-universe/latest", "job.json"), ("data/markets", "IRX.csv.gz")):
        (work / "job.json").write_text("{}")
        r = run(work, "save_to_reports.sh", dest, item)
        assert r.returncode == 4 and "must not be published" in r.stderr, (dest, r.stderr)
    many = work / "store" / "1d"
    many.mkdir(parents=True)
    for n in range(2000):
        (many / f"COIN{n}.csv.gz").write_text("x")
    assert run(work, "save_to_reports.sh", "research_prices/big", "store/1d").returncode == 4
    assert git(server, "rev-parse", "reports") == before


def test_no_job_reads_or_uploads_raw_prices_in_the_open():
    """They live in the private store (docs/design/private_files.md): no read from the public branch, no upload of the
    folders they are copied to, no shared cache of them, and no job for pull requests may ask for an identity."""
    import re

    import yaml

    private = r"data/(prices|markets|cycle_finder|crash_playbook)|research_prices/|research-prices-1h"
    for f in sorted((SCRIPTS.parent / "workflows").glob("*.yml")):
        text, doc = f.read_text(), yaml.safe_load(f.read_text())
        if "pull_request" in text:
            assert "id-token" not in text, f.name
        for name, body in doc["jobs"].items():
            steps = body.get("steps") or []
            uses = [str(s.get("uses") or "") for s in steps]
            ours = [i for i, u in enumerate(uses) if u.endswith("actions/private-files")]
            for i, s in enumerate(steps):
                run_ = str(s.get("run") or "")
                assert not re.search(r"(git (archive|show|checkout)|read_reports|save_to_reports)[^\n]*(" + private + ")", run_), (f.name, name)
                if ours and i < ours[0]:
                    assert not re.search(r"pip |npm |apt", run_), f"{f.name}: get the private files before installing anything"
                if ours and re.search(r"actions/(upload-artifact|cache)", uses[i]):
                    into = steps[ours[0]]["with"]["into"]
                    paths = str((s.get("with") or {}).get("path") or "").split()
                    assert not any(p.strip("./") in ("", into) or p.startswith(into) for p in paths), (f.name, name)
