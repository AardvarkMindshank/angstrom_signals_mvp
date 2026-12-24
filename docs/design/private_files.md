# Raw price files move off the public branch (25 Dec 2026)

Angus approved on 25 Dec 2026: copy the raw Yahoo and Binance price files to private storage, point the research jobs
there, then delete the public copies and their history. compliance-advisor's reason: the files are open redistribution.

**Moves:** `data/prices`, `data/prices_1h`, `data/prices_equity`, `data/prices_wide`, `data/cycle_finder`,
`data/crash_playbook`, `data/markets`, `research_prices/*/1d`, `set_tests/results/*_hashes/IRX.csv.gz`,
`equity-universe`, `crypto-universe`, and the `research-prices-1h` workflow download (203 MB, moved to `research_prices/2026-12-21_1618/1h`).
**Stays (not in the approval):** `data/derivatives` (Coinalyze), calculated results, videos.

**Store.** Private Supabase bucket `research`, each file under the same path as on the branch, plus `index.json`:
path, git blob id, size. The blob id proves a copy is byte for byte the file that was public, and ties old results
(which name a reports commit) to it.

**One way in:** `.github/scripts/private_files.py` (standard library only)
- `get <folder here> <path>...`: same behaviour as read_reports.sh; a missing path is an error, and every file is checked
  against its blob id. Never prints contents.
- `put <folder> <file>...`: refuses a public bucket.

**Order**
1. `private-files.yml` (by hand) copies from the branch and the workflow download, then reads all back and compares.
2. The jobs read from the bucket; each reader is run once from the branch.
3. Only then: remove the folders from `reports` in one commit; rewrite its history without them; delete the workflow
   download. `save_to_reports.sh` refuses these folders from then on, and a test checks no workflow publishes them.
4. Ask GitHub support to clear the old commits it still holds (they stay reachable by id until then).

**Hold-out:** files are copied as bytes. Nothing opens them, so the rows after 29 Oct 2024 are never read.
**Pull requests:** from a fork they have no keys, so the price-based checks can't run there; they run by hand on main.
