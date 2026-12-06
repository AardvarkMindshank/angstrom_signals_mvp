"""
🕵️ Insider purchase history from the SEC (6 Dec 2026, agreed with Angus: "insider buying, opportunistic vs routine").

The SEC publishes every insider filing (Forms 3, 4 and 5) as one quarterly download, the "Insider Transactions Data
Sets" (sec.gov/data-research/sec-markets-data/insider-transactions-data-sets). This keeps only what the insider
buying reading and its study need: open-market purchases (code P) of shares, by a company's directors and officers.

Why a file and not the database: about 30,000 purchases a year across every US company. They live on the reports
branch (data/insiders/), cost the database nothing, and are read by:
- the study (insider_study.py), on GitHub's machines;
- the background worker, one tiny file per stock (months/<TICKER>.json: the months each insider bought in), to tell an
  insider's routine buying (the same month, year after year) from an out-of-pattern, "opportunistic" one.

Upkeep: the monthly job (insiders.yml) only downloads quarters it doesn't have yet. A quarter's file is final once
the SEC publishes it (about a month after the quarter ends), so nothing old is ever fetched again. If the SEC is
unreachable or changes its format, the job fails loudly and the reading carries on as before (every buy counted as
out of pattern), so nothing in the app breaks.

  python insider_history.py <folder> [--from 2012q1]

<folder>/quarters/<YYYYqN>.csv.gz   that quarter's purchases (kept, so each quarter is downloaded once)
<folder>/purchases.csv.gz           all quarters together
<folder>/months/<TICKER>.json       {"cik", "owners": {name key: ["2023-03", ...]}} for the worker
<folder>/manifest.json              quarters held, counts, when it was built
<folder>/../OVERDUE                 quarters long overdue (the job then fails, after saving)

The SEC asks every automated visitor to name itself with a contact address (SEC_USER_AGENT) and to stay under 10
requests a second; this makes one request every couple of seconds.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

# The SEC has moved these files before (2026: newer quarters under datastandardsinnovation/), so each place is tried.
URLS = ["https://www.sec.gov/files/datastandardsinnovation/data/insider-transactions-data-sets/{q}_form345.zip",
        "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"]
OVERDUE_DAYS = 75                  # a quarter not found this long after it ended: the SEC probably moved it again
AGENT = os.environ.get("SEC_USER_AGENT") or "MarketNavi research support@marketnavi.ai"
COLUMNS = ["filed", "traded", "ticker", "cik", "owner", "owner_cik", "role", "shares", "price", "value"]


def name_key(name: str) -> str:
    """One spelling for a person's name in the SEC's files and Yahoo's ('Cook Timothy D', 'COOK TIMOTHY D.'): the
    letters of each word, in capitals, words sorted."""
    return " ".join(sorted(w for w in re.sub(r"[^A-Z ]", " ", str(name or "").upper()).split() if w))


def quarters(first: str, today: date | None = None) -> list[str]:
    """Every quarter from `first` (e.g. 2012q1) to the one before today's."""
    today = today or date.today()
    y, q = int(first[:4]), int(first[-1])
    end = (today.year, (today.month - 1) // 3 + 1)
    out = []
    while (y, q) < end:
        out.append(f"{y}q{q}")
        y, q = (y, q + 1) if q < 4 else (y + 1, 1)
    return out


def _table(z: zipfile.ZipFile, name: str, cols: list[str]) -> pd.DataFrame:
    member = next((m for m in z.namelist() if m.upper().endswith(name.upper())), None)
    if not member:
        raise RuntimeError(f"{name} missing (the SEC changed the download?)")
    with z.open(member) as fh:
        head = fh.readline().decode("utf-8", "replace").rstrip("\r\n").split("\t")
    have = {c.upper(): c for c in head}
    missing = [c for c in cols if c not in have]
    if missing:
        raise RuntimeError(f"{name}: columns {missing} missing (the SEC changed the download?)")
    with z.open(member) as fh:
        return pd.read_csv(fh, sep="\t", usecols=[have[c] for c in cols], dtype=str, quoting=3,
                           on_bad_lines="skip", encoding_errors="replace").rename(columns={have[c]: c for c in cols})


def _date(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, format="mixed", dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")


def purchases(raw: bytes) -> pd.DataFrame:
    """One quarter's open-market share purchases by directors and officers."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    sub = _table(z, "SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK", "ISSUERTRADINGSYMBOL"])
    own = _table(z, "REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNERNAME", "RPTOWNER_RELATIONSHIP"])
    tr = _table(z, "NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES",
                                         "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
    tr = tr[(tr["TRANS_CODE"].str.strip().str.upper() == "P") & (tr["TRANS_ACQUIRED_DISP_CD"].str.strip().str.upper() == "A")]
    sub = sub[sub["DOCUMENT_TYPE"].str.strip().str.upper().isin(["4", "4/A", "5", "5/A"])]
    rel = own["RPTOWNER_RELATIONSHIP"].fillna("").str.lower()
    own = own[rel.str.contains("director") | rel.str.contains("officer")].copy()
    own["role"] = [",".join(r for r in ("director", "officer") if r in x) for x in own["RPTOWNER_RELATIONSHIP"].fillna("").str.lower()]
    # A joint filing names several owners (a person and their trust, say): the first director or officer stands for it.
    own = own.drop_duplicates("ACCESSION_NUMBER")
    d = tr.merge(sub, on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER")
    out = pd.DataFrame({
        "filed": _date(d["FILING_DATE"]), "traded": _date(d["TRANS_DATE"]),
        "ticker": d["ISSUERTRADINGSYMBOL"].fillna("").str.strip().str.upper().str.replace(".", "-", regex=False),
        "cik": d["ISSUERCIK"].str.strip().str.lstrip("0"), "owner": d["RPTOWNERNAME"].fillna("").str.strip(),
        "owner_cik": d["RPTOWNERCIK"].str.strip().str.lstrip("0"), "role": d["role"],
        "shares": pd.to_numeric(d["TRANS_SHARES"], errors="coerce"),
        "price": pd.to_numeric(d["TRANS_PRICEPERSHARE"], errors="coerce")})
    out["value"] = (out["shares"] * out["price"]).round(0)
    out = out[out["filed"].notna() & out["traded"].notna() & (out["shares"] > 0) & (out["price"] > 0)]
    return out[COLUMNS]


def fetch(session, q: str) -> bytes | None:
    for url in URLS:
        r = session.get(url.format(q=q), timeout=120)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        if not r.content.startswith(b"PK"):
            raise RuntimeError(f"{q}: not a zip file (status {r.status_code})")
        return r.content
    return None                                       # not published yet (or moved)


def overdue(q: str, today: date | None = None) -> bool:
    """A quarter that ended more than OVERDUE_DAYS ago."""
    y, n = int(q[:4]), int(q[-1])
    end = date(y + (n == 4), 1 if n == 4 else n * 3 + 1, 1)
    return ((today or date.today()) - end).days > OVERDUE_DAYS


def months_files(allp: pd.DataFrame, folder: Path) -> int:
    """months/<TICKER>.json for the worker. A company is filed under its latest symbol, with its whole history (so a
    renamed company keeps its insiders' past)."""
    folder.mkdir(parents=True, exist_ok=True)
    for f in folder.glob("*.json"):
        f.unlink()
    allp = allp[allp["ticker"].str.match(r"^[A-Z][A-Z0-9-]{0,9}$", na=False)].sort_values("filed")
    latest = allp.groupby("cik")["ticker"].last()
    allp = allp.assign(month=allp["traded"].str[:7], key=allp["owner"].map(name_key))
    n = 0
    for cik, part in allp.groupby("cik"):
        owners = {k: sorted(set(g["month"])) for k, g in part.groupby("key") if k}
        (folder / f"{latest[cik]}.json").write_text(json.dumps({"cik": cik, "owners": owners}, separators=(",", ":")))
        n += 1
    return n


def main(argv=None) -> int:
    import requests

    p = argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("--from", dest="first", default="2012q1")
    args = p.parse_args(argv)
    root = Path(args.folder)
    qdir = root / "quarters"
    qdir.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": AGENT, "Accept-Encoding": "gzip, deflate"})
    new, waiting = [], []
    for q in quarters(args.first):
        if (qdir / f"{q}.csv.gz").exists():
            continue
        raw = fetch(s, q)
        time.sleep(2)
        if raw is None:
            waiting.append(q)
            continue
        d = purchases(raw)
        d.to_csv(qdir / f"{q}.csv.gz", index=False)
        new.append(q)
        print(f"{q}: {len(d)} purchases", flush=True)
    held = sorted(f.name[:6] for f in qdir.glob("*.csv.gz"))
    if not held:
        print("No quarters held: nothing to build")
        return 1
    allp = pd.concat([pd.read_csv(qdir / f"{q}.csv.gz", dtype=str) for q in held], ignore_index=True)
    allp = allp.drop_duplicates()
    allp.to_csv(root / "purchases.csv.gz", index=False)
    companies = months_files(allp, root / "months")
    manifest = {"source": "SEC Insider Transactions Data Sets (Forms 4 and 5): open-market purchases (code P) by "
                          "directors and officers", "quarters": held, "new": new, "not_published_yet": waiting,
                "purchases": int(len(allp)), "companies": companies,
                "built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    (root / "manifest.json").write_text(json.dumps(manifest, indent=1))
    late = [q for q in waiting if overdue(q)]
    if late:   # the job's last step fails on this file, so a moved download gets noticed (after saving the rest)
        Path(root.parent, "OVERDUE").write_text(", ".join(late))
        print(f"Overdue at the SEC (moved?): {', '.join(late)}")
    print(f"{len(held)} quarters ({held[0]} to {held[-1]}), {len(new)} new, {len(allp)} purchases, {companies} companies; "
          f"not published yet: {', '.join(waiting) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
