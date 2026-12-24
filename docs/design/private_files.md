# Raw price files move off the public branch (25 Dec 2026)

Angus approved on 25 Dec 2026: copy the raw Yahoo and Binance price files to private storage, point the research jobs
there, then delete the public copies and their history. compliance-advisor's reason: the files are open redistribution.

**Moves:** `data/prices`, `data/prices_1h`, `data/prices_equity`, `data/prices_wide`, `data/cycle_finder`,
`data/crash_playbook`, `data/markets`, `research_prices/*/1d`, `set_tests/results/*_hashes/IRX.csv.gz`,
`equity-universe`, `crypto-universe`, and the `research-prices-1h` workflow download (203 MB, moved to `research_prices/2026-12-21_1618/1h`).
**Stays (not in the approval):** `data/derivatives` (Coinalyze), calculated results, videos.

**Store.** Private Supabase bucket `research` (private_files.py). Each file is kept as `<folder>/<git blob id>`,
with one list per folder, `lists/<folder>.json` (path, id, size), written last, and `lists/complete.json` once everything
is copied. The id proves a copy is byte for byte the
file that was public. The sets the branch held before are kept whole
(`lists/<folder>/<reports commit>.json`); no job reads them. sql/2027-02-14_price_stores_private.sql bars members and visitors from both price
buckets, whatever other storage rules exist.

**Jobs hold no key.** GitHub signs an identity token for each run; the data service checks it (service/research_files.py)
and hands back ten-minute links for the asked folders only. `.github/actions/private-files` is the one way in; it runs
before anything is installed, needs `id-token: write`, and checks every file against its id. Only private-files.yml's copy
job holds the key; it installs nothing.

**Order**
1. `private-files.yml` (by hand) copies from the branch and the workflow download, then reads all back and compares.
2. The jobs read from the bucket; each reader is run once from the branch.
3. Only then: remove the folders from `reports` in one commit; rewrite its history without them; delete the workflow
   download. `save_to_reports.sh` refuses these folders from then on, and a test checks no workflow publishes them.
4. Ask GitHub support to clear the old commits it still holds (they stay reachable by id until then).

**Hold-out:** files are copied as bytes. Nothing opens them, so the rows after 29 Oct 2024 are never read.
**Pull requests:** from a fork they have no keys, so the price-based checks can't run there; they run by hand on main.

**Known limits.** A new Soundings run or a new set-tests "hashes" run does not keep its price file: saving to the store is
done only by the copy job, so either would need a small save step first. Neither is planned (both are finished work).
`main`'s own history still holds the two Soundings grids; the design cleans `reports` only (Angus to decide).
