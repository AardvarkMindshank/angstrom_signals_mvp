# Phase 5 C2 follow-up: keeping the SEC report history current (16 Dec 2026)

Approved by Angus 16 Dec 2026 (fix 1 of the earnings-box QA round). The proposal below was reviewed by the trader and quant
reviewers and changed; what was built is in "As built" at the end, which supersedes the proposal where they differ.

## The problem

`data/earnings_8k.csv.gz` is a one-off download (8-K item 2.02 filings to mid-December 2026). `earnings_dates.py` decides
"has this quarter reported?" and "days since the last report" from it. From January 2027 a company that has reported
is missing from the file, so:

- once Yahoo's row moves past the report day (or Yahoo shows no next date yet), the estimate falls back to last year +
  364 days, finds no filing near it, and calls the report OVERDUE ("due any day") for up to 45 days;
- `days_since_report` keeps counting from the last report in the file (the drift part of the signal goes stale).

This hits the live Earnings signal (dates.earnings@1), the share page's earnings box and the watchlist rock. Studies
and certification are not affected (they read only the file and stop before the hold-out).

## The fix

1. **A daily SEC read.** After the New York close, a step in the existing daily share-list job (equity-universe.yml)
   reads each S&P 500 share's recent SEC filing list (data.sec.gov submissions, the "recent" block only: one request
   a share, about 500 requests at the SEC's 10-a-second limit, about 1-2 minutes) and keeps every 8-K / 8-K/A with
   item 2.02, as the one-off download did. If the step fails the job carries on (the next day's read catches up:
   the SEC list is permanent, so unlike the Yahoo recorder a missed day loses nothing).
2. **Stored in the database**, in the existing `earnings_dates_seen` table with `source = 'sec_8k'` (no new table, no
   SQL for Angus to run): ticker; `seen_on` and `report_date` = the New York date of the SEC acceptance time;
   `seen_at` = the acceptance time itself; `report_time` from it; `state` = the form ('8-K' or '8-K/A'); `reason` =
   the accession number. Upserted, so reruns are harmless. The Yahoo readers (live_row, the admin recorder check) are
   changed to read `source = 'yahoo'` only.
3. **The reader merges both.** `earnings_dates._filings()` = the file + the database rows (deduplicated by acceptance
   time), only where database keys exist (the service and live jobs). Studies, replays and certification have no keys
   and read the file alone, so their answers don't change. The cache refreshes once per New York day.
   Point in time is unchanged: a filing still counts on day X only if accepted before 16:00 New York on X, using the
   SEC's own acceptance time, so a later read can never make a filing look known earlier than it was.
4. **A guard against stale data.** "Overdue" is only said when the filing history is current: the newest filing
   across all shares is no more than 4 days old (a normal week always has some 8-K 2.02 filings among 500 shares;
   in quiet weeks between seasons they are fewer, so 4 calendar days is a question for the reviewers). If the
   history is stale (the database read failed, or the daily step has stopped), an estimate that would be overdue is
   returned as Unknown ("report history not up to date") instead of "due any day". The admin daily check flags
   "SEC filings STALE" when the newest stored filing is more than 4 days old, which goes to the Claude fix routine.

## What doesn't change

The rules in phase5_c2_earnings_plan_2026-12-16.md (grouping within 45 days, last filing of the group, report time
from acceptance with the 10:00 cut, 21-day "has reported" match, 45-day overdue limit, Yahoo rows from 14 Dec 2026).
dates.earnings stays @1: the calculation is the same, it only gets current data (the version changes only when the
calculation changes). The file is not rewritten, so certification is unaffected.

## Questions for the reviewers

- Is 4 days the right staleness limit, or should it be trading days / a per-season rule?
- Should a stale history make the whole answer Unknown, or only the overdue state (as proposed)?
- Any reason to also store 8-K/A (kept for the record, dropped by the reader as now)?

## As built (16 Dec 2026, after the trader and quant reviews)

- Own tables (sql/2027-02-01_sec_earnings_filings.sql, run once by Angus): `sec_earnings_filings` keyed by accession
  and share (share classes such as GOOG/GOOGL file together), first sighting kept; `sec_reads`, one row per share per
  day it was read without error.
- Reads started by the alerts worker at 16:01 and 10:27 New York (GitHub's timer as a backup), workflow sec-filings.yml.
- `checked()`: the page during the day needs a read since 16:00 on the trading day before; the signal's closing answer
  needs a read at or after 16:00 on the day itself. If the 16:09 funnel run comes first, the reading says not checked.
- Not checked: overdue kept and marked unchecked ("due any day · couldn't check today"); days since report Unknown.
- Live only in the service and the funnel runner (`earnings_dates.LIVE`); everything else reads the file.
- dates.earnings@2 (rules 2: confirmed date kept through its reaction day; `checked` field), @1 kept.
- Box: Reported state for 5 trading days (ex-dividend shown in it when coming), a stand-in from the confirmed date
  until the filing is read, during-session reports held to the close, unknown time to the next open.
- For later: retailers' early results in item 2.02 filings (trader review) — to be counted by the quant reviewer.
