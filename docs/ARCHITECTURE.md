# Architecture and code walkthrough

## Where the data goes

![System diagram](system.svg)

The Windows launcher starts a single Uvicorn process. The local browser renders HTML, CSS and JavaScript served by FastAPI. The desktop API checks the host, browser origin and a random session token. Local SQLite stores the working state. A restart issues a new token, so refresh old tabs before retrying a request.

Pocket is a separate optional FastAPI listener. Tailscale Serve forwards private HTTPS to the secondary loopback port. Identity headers, the expected HTTPS origin and a time-limited pairing token protect the mobile routes. The phone can capture tasks and notes, see limited summaries and use optional chat. It has no desktop tool execution endpoint.

## Trace one request

1. Type /find DNS on the Assistant page. The submit handler in web/assets/app.js sends a validated message for the selected chat.
2. nexus/app.py checks the desktop session. The chat handler tries the workspace and local tool routers before considering a model.
3. nexus/knowledge.py finds matching lines. The result includes source labels. SQLite stores the exchange and logs a tool outcome.
4. The client renders the result as text. A model is unnecessary. In contrast, a general question requires the selected provider. Optional memory review resolves only selected excerpts again before submission.

## Action safety

![Workflow approval](approval.svg)

Windows control accepts a bounded vocabulary. The preview and confirmation are separate requests. Server permissions are checked again before execution. A cancelled preview does not authorize execution. An approved sequence can partially complete if a later Windows operation fails. Check each result. The assistant cannot roll back arbitrary external effects.

Agent planner proposals are separately restricted to supported reads and drafts. Voice routes use fixed topics. Scheduled jobs evaluate fixed local conditions and may add a task, leaving Windows workflow execution for explicit review.

## Code map

| Concern | Start here | What to inspect |
|---|---|---|
| Startup | NEXUS.cmd, run.py | Setup, single process marker, server readiness |
| API boundary | nexus/app.py, schemas.py | Origin, request size, token, input validation |
| Persistence | nexus/db.py, recovery.py | Connections, indexes, WAL and verified backups |
| Chat and memory | providers.py, knowledge.py, recall.py, context_cards.py | Routing, review and provider context |
| Tools and plans | agent.py, automation.py, planning.py | Typed actions, expiry and confirmation |
| Scheduling | proactive.py, jobs.py | Daily claim, transactional writes, deduplication |
| Dashboard | web/assets/app.js, dashboard.js, guide.js | Section changes, limited Home summary, help dialog |
| Phone | nexus/phone.py, mobile/ | Pairing and narrow mobile surface |
| Integrations | integrations.py, calendar.js | Bounded previews and calendar text escaping |
| Defensive labs | soc.py, support.py, azure_view.py | Synthetic cases, evidence and optional inventory |

## Resource choices

The Home API uses a single read transaction to count open tasks and retrieve only three open items and three recent chat titles. The full task view remains available on demand. Hidden tabs skip periodic display updates. Background scheduling and backups continue independently. Polling for system metrics is skipped on Home if the PC panel is hidden. The local model runs separately and may require more memory than the web application itself.

## Learning sequence

Follow one task from the browser form into SQLite, then read tests/test_app.py. Compare the offline request with reviewed memory in tests/test_cards.py. Run the isolated benchmark and inspect the query in tests/test_release.py. Finally restore a sample snapshot into a separate directory and explain why a successful copy alone is insufficient evidence of recoverability.
