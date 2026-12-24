# MarketNavi (angstrom_signals_mvp)

Start here: docs/workstreams/README.md. Work is split into six workstreams (research, architecture, UI, testing,
marketing, business), each with a charter in docs/workstreams/ and an independent reviewer agent in .claude/agents/.
Agreed but unbuilt work: docs/backlog.md. Weekly George review items and their status: docs/review_tracker.md.

Non-negotiables: research designs are reviewed by quant-reviewer and trader-reviewer before running and results before reporting (George's trading rules too); app
changes are checked by qa-tester (and ui-reviewer for anything visible) before Angus is told they are done.

Architecture: architecture-reviewer reviews any new job, data source or data path before it is built, against
docs/system_map.md (one source, one store, one loader per kind of data; nothing fails silently), and the whole system
monthly.

Security: security-reviewer audits any change touching login, keys, orders, payments or member data. Business,
regulation, data licences and pricing: compliance-advisor and commercial-analyst (docs/workstreams/business.md).
