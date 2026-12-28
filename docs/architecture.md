# Local architecture

The HTTP handler validates the route, Host, Origin and JSON limits. It applies conversation rules and privacy filters before checking the catalog or creating a ticket. The browser receives plain text and renders it as text. The independently authored demo catalog and order fixtures contain fictional records.

| Component | Responsibility |
| --- | --- |
| `server.py`, `rate_limit.py` | Loopback HTTP, static asset allowlist, request validation, session checks and rate limits |
| `faq.py`, `example_search.py`, `languages.py` | Approved FAQ matching, paraphrase retrieval and per-message language hints |
| `support_policy.py`, `demo_shop.py` | Scope and safety rules, recommendations, demo profile and selected order |
| `support_store.py` | SQLite sessions, ticket ownership, messages and atomic staff actions |
| `nvidia_faq.py`, `flash_faq.py` | Optional fixed-host model calls, approved English FAQ choices and catalog fallback |
| `static/` | Customer chat, order cards, confirmation and shared staff inbox |

The public chat reference is separate from the session-bound ticket identifier. Customer and staff sessions are managed separately. Persisted staff and customer session identifiers are digests. Handoff offers expire and bind confirmation to the same session, chat, message and selected context. A shopper can select an order from the chosen fictional profile. Staff can claim, reply, release or close a handed-off ticket. Claims and replies check ownership in the database. Real customer authentication and merchant order access are separate production work.

Use catalog mode for the first deployment test. Add provider calls only after checking access and price, and keep personal data out of the provider path. The catalog hashes the shop name and sorted canonical FAQ questions and answers. Translated catalog facts are used only for the revision pinned in the local translation module. On a mismatch the bot uses the active English FAQ, if it can match one, or offers help. Matching cues and file formatting do not change the revision. Review translations against all revised facts before updating the pin. Verify each production locale with fluent reviewers.

SQLite WAL, the inbox and message indexes, and bounded HTTP workers are appropriate for the demonstrated single-process setup. Profile queue latency and database contention before choosing a hosted application server, PostgreSQL or shared rate-limit state. Roll back by restoring the prior reviewed source archive and its compatible database backup together. Test restoration on a disposable copy before relying on it.
