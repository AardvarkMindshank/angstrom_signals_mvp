# MarketNavi (angstrom_signals_mvp)

Start here: docs/workstreams/README.md. Work is split into six workstreams (research, architecture, UI, testing,
marketing, business), each with a charter in docs/workstreams/ and an independent reviewer agent in .claude/agents/.
Agreed but unbuilt work: docs/backlog.md. Weekly George review items and their status: docs/review_tracker.md.

Before saying or designing anything about trades, stops, positions, funnels or George, open what is already agreed: docs/design/trade.md,
docs/research/george_forward_exception_2026-12-26.md and the AGREED entries in docs/backlog.md. Agreed means both sides debated it; change it only
with new evidence, and say so. Angus's ideas are suggestions to challenge, not orders.

Before drawing a screen, open docs/design/drawings.md and the artifacts list: if a drawing exists, build that one.

Trading questions go to head-trader FIRST, with Angus's exact words and no draft to approve; Claude then checks the answer against those words.
Never send Angus anything about trading that head-trader does not stand behind in the exact version sent.

Costs (agreed 21 Dec 2026, docs/research/set_tests_plan_2026-12-21.md): judge an idea before platform fees. Never use eToro's costs as a reason for or against one;
Angus can trade elsewhere. Fees matter when a platform is picked for a trade, from its own dated table.

Never call variants signals: a signal is one question; other formulas and timeframes are variants and settings (docs/words.md). signal_families.py has the
signals; the library's 64 entries are variants.

Non-negotiables: research designs are reviewed by quant-reviewer and head-trader before running and results before reporting (George's trading rules too); app
changes are checked by qa-tester (and ui-reviewer for anything visible) before Angus is told they are done.

Words: docs/words.md holds every name already settled ("safety exit", not "stop"; "equities", not "shares"). Read it before writing a screen, a mock-up or a message
that names things, and before proposing a name; ui-reviewer checks against it. Add a line when a word is decided. Never ask Angus about a word that is there.

NOTHING IS MADE OUTSIDE THE ARCHITECTURE (Angus, 2 Jan 2027, no exceptions): signals -> Groups -> Sets -> funnels -> George. George, and every
score, page and job, reads only the signals, Groups, Sets and funnels that members see on their own pages. No private, hidden or George-only
Group, Set, funnel or rule, in any file. Running on the same engine is not enough. If something is missing, propose it as a normal one that
everyone sees, or don't build it. Known breaches, to be put right once Angus agrees the plan: provided.case_groups (16 private Groups, 30 Dec) and
provided.position_funnels (not built from Sets). Add nothing to either.

Architecture: architecture-reviewer reviews any new job, data source or data path before it is built, against
docs/system_map.md (one store and one loader per kind of data; nothing fails silently), and the whole system
monthly. The map is ops/data_map.json (python data_map.py makes the page): any change to a source, a loader, a refresh rate
or a timed job changes the map in the same commit; tests/test_data_map.py fails otherwise.

Security: security-reviewer audits any change touching login, keys, orders, payments or member data. Business,
regulation, data licences and pricing: compliance-advisor and commercial-analyst (docs/workstreams/business.md).
