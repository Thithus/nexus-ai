# Portfolio case study

## NEXUS AI · Personal automation and defensive IT workspace

**Problem.** A student using a Windows laptop with 8 GB of RAM wanted one place for study plans, task tracking, basic troubleshooting and SOC practice. Everyday use needed to work without a paid AI subscription or an always-on VM.

**My role.** I defined the requirements, chose the features and tested successive releases on my own setup. I used AI assistance for implementation, debugging and automated tests. I prioritized local operation, review before sensitive actions and a private mobile companion.

**Design.** The desktop runs FastAPI and SQLite on loopback. It routes supported commands locally and offers optional model providers. A separate mobile API limits access to selected operations. Scheduled checks can add tasks, while Windows workflows require approval. Online SQLite backups are checked before recovery into a separate folder.

**Evidence.** See the test report and rerun scripts/benchmark.py. The synthetic comparison measures API work only. It does not predict laptop responsiveness or model speed.

## CV entry

**NEXUS AI | Personal project | Python, FastAPI, SQLite, JavaScript, PowerShell**

- Defined and tested an AI-assisted personal workspace combining local task management, document search, defensive SOC exercises and Windows monitoring.
- Designed permission requirements for approved Windows workflows and private phone access, with separate review for cloud context.
- Used automated regression tests and sample data to evaluate upgrades, scheduled task deduplication and backup recovery.

Use only statements you can explain and reproduce. Add a repository link only after publishing and checking the repository.

## LinkedIn project description

I built NEXUS AI as an AI-assisted personal project to explore how IT support, productivity and cybersecurity practice can share a lightweight Windows workspace. I specified and tested the workflows across multiple releases. My main design challenge was keeping useful local tools available without giving an AI model unrestricted access to my computer. The project includes reviewed actions, private phone pairing, scheduled checks and a recovery workflow. I am using the code and tests to deepen my understanding of API design, SQLite and access control.

## Three-minute interview demonstration

1. **First minute.** In a fresh demo folder, import example-lab.txt and run /find DNS. Explain how the result comes from a line in a local file.
2. **Second minute.** Preview an agent morning check. Cancel it, then show a synthetic SOC practice case. Explain what makes a suggested action different from an authorized one.
3. **Final minute.** Show the database and backup check. Describe how you would test recovery without overwriting live data. Finish with the Home performance comparison and its limitations.

## Questions to prepare for

**Why SQLite?** A single-user application needs local transactions and backups without a separate database server. Multi-user deployment would require a new authentication and concurrency design.

**What happens if the laptop sleeps?** Background checks pause. A scheduled report has a ten-minute window. There is no Windows service to wake the laptop.

**How is AI access limited?** Model suggestions are validated against supported operations. Desktop actions are controlled separately. Reviewed context is optional and should be inspected before sharing.

**What remains unverified?** Windows hardware, external providers and Tailscale require real-device checks. The project has no independent security certification.

## Publication checklist

- Extract a second untouched copy of the release ZIP in a new folder. Keep it separate from the installation you actually run. Use the contents inside the NEXUS-AI-V3.0 folder as repository root.
- Check that .gitignore is present and data contains only .gitkeep. Review the staged filenames and diff before committing. Never publish .env, databases, backup pairs, chats, screenshots of your real workspace, device names, codes or access keys.
- Use synthetic examples only. Inspect screenshots for browser tabs, account details and paths. Revoke any credential that has ever been exposed.
- Decide on licensing and attribution before public release. The project does not grant a third-party software license. No repository was created or published for you.
