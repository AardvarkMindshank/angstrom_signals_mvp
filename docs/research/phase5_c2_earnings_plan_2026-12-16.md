# C2 earnings dates: build plan (16 Dec 2026), cleared by the trader and quant reviewers after two rounds

Brief: /home/claude/angstrom_signals_mvp/docs/research/phase5_rules_brief_2026-12-14.md section 4 (C2, and the rocks rule
in C1). Hold-out: no row with an acceptance date on or after 30 Oct 2024 is read by any study.

## Data
1. Past reports: data/earnings_8k.csv.gz (SEC 8-K item 2.02). The fetch is re-run once to add the FORM (8-K vs 8-K/A).
   - Report day = the New York date of the SEC acceptance time (not filing_date: 486 filings accepted after 17:30
     carry the next business day's filing_date).
   - 8-K/A amendments are dropped.
   - One report per quarter: filings within 45 days of each other form one group; the group's report is its LAST
     filing (after dropping 8-K/A): a preliminary result or profit warning comes before the real report (DXCM Jan,
     LLY Apr). Quant check: 3,169 of 3,295 share-years have exactly 4 reports.
   - Report time from the New York acceptance time: before 10:00 -> before_open (press releases usually go out before
     the open, the 8-K follows); 10:00-16:00 -> during_session; from 16:00 -> after_close. (An override by the share's
     usual time was tested against the opening gaps, right in only 13 of 52 cases, and dropped; quant agreed.)
   - Quarters are built only from filings public by the close of the judged day, so no later filing changes a past
     answer (0 of 3,750 sampled share-days change).
   - Shares with quarters missing from the data (DPZ, PEP, TROW, UHS…): no estimate where the year-earlier report is
     missing (Unknown), listed in a data note.
2. Live: earnings_dates_seen (recorder since 14 Dec 2026): Yahoo's next date, report_time, confirmed/estimated.

## Point-in-time answer on judged day X (New York date of the judged close)
- A report counts as KNOWN on X only if accepted before 16:00 New York on X (an after-close 8-K is public after X's
  close).
- Studies (X before 14 Dec 2026): each report a gives an estimate e = a + 364 days (same quarter next year).
  Candidates on X: every e with X - 45 days <= e <= X + 120 days; the answer is the soonest candidate whose quarter
  has not reported; Unknown when there is none. Skip e when its quarter has already reported, counting ONLY
  filings known on X (accepted before 16:00 NY on X or earlier) and only one within 21 days of e (so a preliminary
  doesn't hide the real report; no hindsight choice of reports). An OVERDUE estimate (its reaction day is X or earlier
  and no known filing within 21 days of e) stays as "due any day" until a filing arrives or 45 days pass; then
  Unknown. Studies treat overdue as its own group, never dropped.
- Live (X from 14 Dec 2026): Yahoo's newest row seen on or before X. A confirmed date always wins. An estimated Yahoo
  date more than 7 days from the cadence estimate: the earlier of the two, still "estimated". A confirmed date more
  than 21 days from cadence, or a date Yahoo still shows after it has passed: sent to the Claude fix routine.
- Actual reports are never used as known in advance.

## Answers (new variant dates.earnings, Company family; sub-family "After earnings" renamed "Earnings")
- days_to_report: trading-day-aware count, calendar days from X to the REACTION day: after_close on D -> the next
  trading day (Friday after close -> Monday; holidays skipped); before_open / during_session -> D; unknown time ->
  D (the earliest it could react: a Group holding back trades near earnings errs on the safe side; trader's call; the
  quant preferred the next trading day for consistency with the warning, which runs from D-1 to the open after D). Always >= 1 for a report still to come; 0 is not used.
  Overdue estimate: days_to_report Unknown, overdue yes. Help: overdue means the report could come ANY DAY (the
  highest gap risk), not "no answer"; Phase 6 Group rules treat overdue as earnings any day now and hold back new
  trades. Screen: "Earnings due any day (date not confirmed)" in the normal box colour.
- days_since_report: calendar days since the last known report's reaction day (0 = the reaction candle). For the
  Earnings sub-family (post-earnings drift etc.).
- Other fields: report_date, report_time, estimated (yes/no), overdue (yes/no).
- Shares only. Unknown for crypto, forex, commodities, indices and shares not in the data.
- Must-pass: JPM 1 Oct 2024 -> 11 Oct before_open, 10 days, estimated. NVDA 1 Aug 2024 -> 21 Aug after_close ->
  reaction Thu 22 Aug, 21 days, estimated; NVDA 22-27 Aug 2024 -> overdue (due any day); NVDA on 28 Aug 2024 (8-K
  accepted 20:21 UTC = after 16:00 NY) -> still overdue, not yet the next quarter; on 29 Aug -> days_since_report 0.
  Plus a Friday after-close case and a holiday case from the pre-hold-out data.

## Screen (rocks rule)
- Share page: the existing "Next company event" box. During the earnings window earnings take the box even if an
  ex-dividend date is sooner. The box's data and window come from the server (like the rate box), not the browser.
- Shows the report time no more exactly than known: e.g. "Tue after the close (from about 04:00 Wed your time)";
  a minute only when the source gives one; "about" when estimated; "Earnings in N days"
  from 7 days out; "Rocks ahead" (warning colour) during the window, confirmed dates only.
- Window: confirmed date, before_open/during_session: 00:00 NY of the previous trading day until the report (in
  session) or the open. after_close: 00:00 NY on D until the next trading day's open. Unknown time: 00:00 NY on D-1
  until the open of the next trading day after D.
- Watchlist: the same small rock on the logo during the window (confirmed dates only).
