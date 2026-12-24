"""One-off (25 Dec 2026): copy the raw price files from the public reports branch, main and the research-prices-1h download
into the private research store, older versions first, and check every copy. Run by private-files.yml. Safe to run again.
Needs a blobless clone with the branch's history: git fetch --filter=blob:none origin reports"""
import io
import json
import os
import subprocess
import sys
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("job_files", os.path.join(os.path.dirname(os.path.abspath(__file__)), "private_files.py"))
store = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(store)
pf = store.pf
REPORTS = "refs/remotes/origin/reports"
SAME_PLACE = ["data/prices", "data/prices_1h", "data/prices_equity", "data/prices_wide", "data/cycle_finder",
              "data/crash_playbook", "data/markets", "research_prices/2026-12-21_1618/1d"]
ARTIFACT = ("research-prices-1h", 17456975622, "1h/", "research_prices/2026-12-21_1618/1h")


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, check=True, capture_output=True).stdout


def tree(commit, path):
    """{file path: blob id} under a path at a commit."""
    rows = git("ls-tree", "-r", "-z", "--full-tree", commit, "--", path).decode().split("\0")
    return {r.split("\t", 1)[1]: r.split()[2] for r in rows if r}


def contents(blobs):
    """{blob id: bytes}, asked for in one go; each is checked against its id."""
    want = sorted(set(blobs))
    if want:
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--filter=blob:none",
            "--stdin", "origin", data=("\n".join(want) + "\n").encode())
    out = {b: git("cat-file", "blob", b) for b in want}
    if any(pf.blob_id(d) != b for b, d in out.items()):
        raise RuntimeError("git gave back a different file")
    return out


def save(files, folder):
    """files: {path in the store: blob id}"""
    got = contents(files.values())
    store.put({p: got[b] for p, b in files.items()}, folder)


def main():
    for folder in SAME_PLACE:
        now, last = tree(REPORTS, folder), None
        if not now:
            raise RuntimeError(f"{folder} is not on the reports branch")
        for commit in git("log", "--reverse", "--format=%H", REPORTS, "--", folder).decode().split():
            then = tree(commit, folder)
            if then and then != last and then != now:
                save(then, folder)
                last = then
        save(now, folder)
    results = tree(REPORTS, "set_tests/results")
    save({f"set_tests/tbill/{p.split('/')[2]}/IRX.csv.gz": b for p, b in results.items() if p.endswith("/IRX.csv.gz")}, "set_tests/tbill")
    save({f"universe/{p}": b for d in ("equity-universe", "crypto-universe") for p, b in tree(REPORTS, d).items()}, "universe")
    grids = {f"soundings_grids/runs/{p.split('/', 1)[1]}": b for p, b in tree(REPORTS, "soundings").items() if p.endswith("soundings_grid.json.gz")}
    grids |= {f"soundings_grids/{p.rsplit('/', 1)[1]}": b for p, b in tree("HEAD", "data").items() if p.endswith("_grid.json.gz")}
    save(grids, "soundings_grids")
    name, number, inside, folder = ARTIFACT
    repo = os.environ["GITHUB_REPOSITORY"]
    ask = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/artifacts/{number}/zip",
                                 headers={"Accept": "application/vnd.github+json"})
    ask.add_unredirected_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")     # not passed on to the file host
    with urllib.request.urlopen(ask, timeout=300) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    hourly = {f"{folder}/{n[len(inside):]}": z.read(n) for n in z.namelist() if n.startswith(inside) and not n.endswith("/")}
    store.put(hourly, folder)
    print(json.dumps({"copied": "everything, each file read back and compared"}))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"git {exc.cmd[1]} failed: {exc.stderr.decode()[-300:]}")
    except Exception as exc:
        sys.exit(f"Copy stopped: {type(exc).__name__}: {exc}")
