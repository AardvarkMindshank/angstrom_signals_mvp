"""The data map (ops/data_map.json): every outside source, how often it is read and why, where it is kept, who reads it
and what checks it. `python data_map.py` writes docs/system_map.md from it. Asked for by Angus, 25 Dec 2026."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAP, PAGE = ROOT / "ops" / "data_map.json", ROOT / "docs" / "system_map.md"
SKIP = ("tests/", "docs/", "web/public/", "web/e2e/", "static/")
YAHOO = "yahoo"          # Yahoo is reached through the yfinance package, not by address


def load() -> dict:
    return json.loads(MAP.read_text())


def used(root: Path = ROOT) -> dict[str, set[str]]:
    """{outside address, or "yahoo": the files that use it}, from the code itself."""
    files = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "*.py", "*.js", "*.jsx", "*.yml", "*.sh", "*.php"],
                                    cwd=root, text=True).split("\n")
    out: dict[str, set[str]] = {}
    for f in files:
        if not f or f.startswith(SKIP) or f == "data_map.py" or not (root / f).exists():
            continue
        text = (root / f).read_text(errors="ignore")
        for m in re.finditer(r"(?:https?|wss)://([A-Za-z0-9.-]+\.[a-z]{2,})", text):
            out.setdefault(m.group(1).lower(), set()).add(f)
        if re.search(r"^\s*(?:import yfinance|from yfinance)|\b_yahoo\(\)", text, re.M):
            out.setdefault(YAHOO, set()).add(f)
    return out


def timed_jobs(root: Path = ROOT) -> set[str]:
    """Workflows with a timer, or started by the 5-minute worker."""
    flows = root / ".github" / "workflows"
    out = {p.name for p in flows.glob("*.yml") if re.search(r"^\s*- cron:", p.read_text(), re.M)}
    return out | set(re.findall(r"(?:start_if_quiet|gh workflow run) ([a-z0-9-]+\.yml)", (flows / "alerts.yml").read_text()))


def missing(doc: dict | None = None, root: Path = ROOT) -> list[str]:
    """What the code uses that the map doesn't say, and what the map says that the code no longer has."""
    doc = doc or load()
    found, out = used(root), []
    data: dict[str, set[str]] = {}
    for feed in doc["feeds"]:
        for host in feed["hosts"] + ([YAHOO] if feed["yahoo"] else []):
            data.setdefault(host, set()).update(feed["files"], feed.get("strays") or {})
    known = {h for hosts in doc["not_data"].values() for h in hosts}
    hand = set(doc["by_hand_files"])
    for host, files in sorted(found.items()):
        if host in known:
            continue
        if host not in data:
            if files - hand:
                out.append(f"{host} is used by {', '.join(sorted(files - hand))} but is not on the map")
            continue
        for f in sorted(files - data[host] - hand):
            out.append(f"{f} reads {host} but isn't on the map for it: use that data's loader, or add it to ops/data_map.json")
    for f in sorted({f for feed in doc["feeds"] for f in feed["files"]} | hand):
        if not (root / f).exists():
            out.append(f"{f} is on the map but no longer exists")
    jobs = {j["file"] for j in doc["jobs"]}
    out += [f"{j} runs on a timer but is not on the map" for j in sorted(timed_jobs(root) - jobs)]
    out += [f"{j} is on the map but doesn't run on a timer" for j in sorted(jobs - timed_jobs(root))]
    return out


def page(doc: dict | None = None) -> str:
    doc = doc or load()
    lines = ["# Data map", "", "Made from ops/data_map.json by `python data_map.py`. Don't edit this page: edit that file.", "",
             doc["about"], "", "## The rules", ""] + [f"{i}. {r}" for i, r in enumerate(doc["rules"], 1)] + ["", "## The data", ""]
    for f in doc["feeds"]:
        lines += [f"### {f['what']}", "", "| | |", "|---|---|"]
        for label, key in (("How often", "refresh"), ("Why that often", "why"), ("From, in order", "order"), ("Kept in", "store"),
                           ("Read by", "readers"), ("Checked by", "check"), ("Still to change", "planned")):
            if f[key]:
                lines.append(f"| {label} | {f[key]} |")
        if f["files"]:
            lines.append(f"| Code | {', '.join(f['files'])} |")
        for name, why in (f.get("strays") or {}).items():
            lines.append(f"| Also read by | {name}: {why} |")
        lines.append("")
    lines += ["## The timed jobs", "", "| Job | When | Makes | Late after |", "|---|---|---|---|"]
    lines += [f"| {j['file']} | {j['when']} | {j['makes']} | {str(j['late_after_hours']) + ' h' if j['late_after_hours'] else '-'} |" for j in doc["jobs"]]
    lines += ["", "## Addresses that aren't data", ""] + [f"- **{k}:** {', '.join(v)}" for k, v in doc["not_data"].items()]
    lines += ["", "## Research and checks run by hand", "", ", ".join(doc["by_hand_files"]), ""]
    return "\n".join(lines)


if __name__ == "__main__":
    PAGE.write_text(page())
    problems = missing()
    print("\n".join(problems) if problems else f"Data map complete; {PAGE.relative_to(ROOT)} written.")
