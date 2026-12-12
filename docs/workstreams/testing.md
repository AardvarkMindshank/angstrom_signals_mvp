# Workstream 4: Testing

Owns: checking the live app works as a member would use it, not just that pages load. Standard: a senior QA engineer
who finds what Angus would hit within minutes of browsing.

- Use the app signed in as the demo account (secrets DEMO_EMAIL / DEMO_PASSWORD on GitHub; never typed in chat), on
  desktop and iPhone sizes (video/fresh_check.js and .github/workflows/fresh-check.yml are the start).
- Open every item offered and confirm it has content; check numbers against an outside source (Binance for crypto,
  Yahoo for shares); check labels say the right period (24h for crypto, the session or day for shares) and the time a
  result was true; check that things refresh.
- Report pass/fail in a short list; anything failing goes to architecture with the evidence (screenshot, values).
