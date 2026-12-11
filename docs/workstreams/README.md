# Workstreams

MarketNavi's work is split into six streams, each with its own conversation and charter, so each one carries the
expertise it needs and long mixed threads don't dilute it. Every stream also has an independent reviewer (in
.claude/agents/) that checks the work before it goes to Angus.

| Stream | Charter | Owns | Reviewer before it reaches Angus |
| --- | --- | --- | --- |
| 1. Modelling and research | [research.md](research.md) | Studies that decide how George and the app behave | quant-reviewer (method) and trader-reviewer (real-world trading across shares, crypto, commodities, forex), both before running and before reporting |
| 2. Architecture and code | [architecture.md](architecture.md) | Server, data, George's engine, integrations (eToro, socials) | code-reviewer; trader-reviewer for anything George does with trades |
| 3. UI and design | [ui.md](ui.md) | Mock-ups, the app's look, the websites | ui-reviewer |
| 4. Testing | [testing.md](testing.md) | End-to-end checks as a member would use the app, desktop and phone | (is itself the check) qa-tester |
| 5. Marketing | [marketing.md](marketing.md) | Videos, socials, the George story series, ads, pricing pages | compliance-advisor for claims and risk wording |
| 6. Business | [business.md](business.md) | Company setup, regulation, data strategy and licences, costs, pricing, beta-to-launch plan | compliance-advisor, commercial-analyst |

Across everything: security-reviewer audits the whole system, and any change touching login, keys, orders, payments
or member data.

How to start a stream: open a new conversation on this repo and write "Workstream N" (for example "Workstream 1:
crash playbook"). The first thing done there is to read this file and the stream's charter, plus docs/backlog.md.

Hand-offs: research decides the rule, then architecture builds it, UI shows it, testing checks it. Each hand-off is a
short note in docs/backlog.md under the feature's heading, so no stream depends on another's chat history.

Standing rules for every stream (from Angus):
- Treat Angus's ideas as suggestions, challenge them, bring the expert view first; never make him correct the framing.
- Don't ask permission for steps that are obviously needed to finish (translations, tests); just do them.
- Test everything built, at phone widths too; every existing feature must survive a redesign.
- Short, plain words; for any setup on an outside site, one step at a time, saying exactly what to tap.
- Public repo: no member names, emails or messages in code, commits or logs. Never handle passwords or keys.
- Git: push main, then `git push -f origin main:table-columns`; never while a help-shots or recording run is going.
