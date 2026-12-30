# NEXUS 3.0 · Agent

## First run

In the desktop sidebar open Agent. Select Morning check → Preview steps. Review Daily priorities, Open tasks and PC status. Click Approve and run. This example works offline and saves only a run record. Go to any result's workspace for more controls.

## Offline requests

Separate requests with “then”, a semicolon or a line break. The offline planner recognizes a limited set of phrases. Use Assistant for general conversation. Example requests follow.

- Start my day then check my PC
- Check my network then list open tickets
- Show pinned notes then find DNS
- Study DNS
- Add task: Review IP addressing
- Save note: My preferred study session is 25 minutes
- Find DHCP then add task: Review leases then remember that I prefer examples

Use keywords of 2 to 80 characters. Find uses literal, case-insensitive workspace search. It can display snippets of notes, documents, tasks, chats, tickets, routines and workflows on the desktop. Study combines priorities and search with a four-step editable template. It does not read every document or generate a factual lesson. Edit and schedule tasks opens a second review for due dates and batch saving.

## Optional AI planners

Ollama uses the existing local model. Groq requires the existing eligible configuration and a new confirmation per preview. Only the typed goal and fixed planner instructions go to the provider. Do not paste private records or keys. A preview can use provider quota even if you cancel the proposed plan. Previous chat, profile and tool output are excluded. Small models may return unsupported output. Try offline mode if that happens.

Try “Help me prepare for an IT support interview. Check my open tasks and suggest four practice activities.” Model proposals are limited to local reads and draft titles. Inspect every proposed check. Task titles may contain mistaken suggestions. Drafts require a separate save.

## Permissions and privacy

- Only explicit offline task and note requests can create records in the agent run. Tasks are undated and visible on paired phones. Dates inside titles are plain text. Use Tasks & reminders or Edit and schedule tasks for deadlines.
- Review up to eight distinct steps. Reads happen first, so their output describes the state before saving. Tasks and notes commit together. A duplicate open task or duplicate saved note cancels all changes.
- Agent cannot run shell commands, launch apps, change Azure, read the Windows Security log or delete data. Open the relevant workspace for separate controls.
- One pending plan per server, valid for three minutes and usable once. Editing or canceling discards your preview. Another preview replaces it. After a connection error check run history and saved records before retrying.
- Results stay on the page until cleared, replaced or reloaded. The recent history panel shows 20 runs from a local 50-run log of provider, tool names, time and outcome. The general audit separately records run outcomes. Saved notes, tasks and backups persist.
- Pocket displays its next priority from already shared tasks and routines. Tap Refresh after desktop changes. No agent execution endpoints are added to Pocket.
