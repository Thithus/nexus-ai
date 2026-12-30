![NEXUS AI v3.0 for Windows, a local-first personal AI assistant by Thithushan Kasithasan](docs/cover.png)

# NEXUS AI 3.0 · Windows personal assistant

I wanted an assistant that could find a networking note, check my laptop and help me plan a study session on an 8 GB machine. I also wanted to decide when a request could leave my PC and when a Windows action could run.

**Python · FastAPI · SQLite · JavaScript · PowerShell**  
[Quick start](#run-on-windows) · [Design](docs/ARCHITECTURE.md) · [Security](SECURITY.md) · [Test evidence](docs/TEST_REPORT.md)

## Three things to try offline

| Try this | What to look for | Implementation |
| --- | --- | --- |
| Import [example-lab.txt](example-lab.txt) under Notes & documents, then send `/find DNS` in Assistant | A matching line with its source, without an AI account | [Search](nexus/knowledge.py) |
| Preview Morning check in Agent, cancel it, then inspect the proposed steps again | Distinct preview and approval stages | [Agent](nexus/agent.py) |
| Open a fictional sign-in case in SOC workspace | Compare observations, decide on priority and draft a support ticket | [SOC logic](nexus/soc.py) |

## Design decisions

- **Limited memory.** Home fetches counts and three recent items per list. The [synthetic comparison](docs/TEST_REPORT.md) used 1,000 tasks and 100 conversations. The compact API response was 340 bytes versus 104,467 bytes for the two full lists combined. This measures API payload size only.
- **Permission boundaries.** The [Windows runner](nexus/automation.py) checks fixed actions and approvals. Scheduled checks can suggest a workflow for review. Model responses cannot directly execute shell commands.
- **Separate phone access.** [Pocket](docs/IPHONE.md) gives a paired iPhone limited access over private Tailscale HTTPS. Keep the desktop server on loopback.
- **Recoverability.** [Verified backups](docs/RECOVERY.md) restore into a separate installation. Protect personal data and snapshots locally. The app does not encrypt its SQLite files.

## My role

I defined the requirements, chose the workflows, tested iterations on my devices and reported problems that shaped later changes. AI coding tools generated much of the implementation and helped debug it. This is a personal learning project for a single trusted Windows user. It has no independent security certification.

The offline core works without a paid API. Ollama and external providers are optional. Cloud use requires configuration and consent and may incur provider charges. The Azure practice lab runs on fictional data.

## Architecture

![NEXUS deployment diagram](docs/system.svg)

## Run on Windows

Extract the complete project to a writable private NTFS folder. Use 64-bit Python 3.11 or 3.12 with pip and venv. Setup needs internet access for dependencies. Double-click **NEXUS.cmd**. Select **1** to migrate a backed-up, stopped V2.6 installation or **2** for a blank workspace. Option **3** restores a trusted backup into a clean folder. Later launches open the current workspace.

The dashboard runs at http://127.0.0.1:8765. Keep the terminal open. Try **Assistant → Offline tools → /checkall**. Choose **? → Run local check** for a health check. Stop with Ctrl+C.

## Documentation

- [First run and daily guide](USER-GUIDE.md) or open **HANDBOOK.html** locally for a formatted offline copy
- [Architecture](docs/ARCHITECTURE.md) and [portfolio examples](docs/PORTFOLIO.md)
- [Agent](docs/AGENT.md), [voice](docs/VOICE.md), [schedules](docs/AUTOMATION.md) and [integrations](docs/INTEGRATIONS.md)
- [Pocket](docs/IPHONE.md), [SOC](docs/SOC.md), [Azure](docs/AZURE.md) and [optional Ubuntu snapshots](docs/HOMELAB.md)
- [Recovery](docs/RECOVERY.md), [troubleshooting](docs/TROUBLESHOOTING.md), [test report](docs/TEST_REPORT.md) and [security](SECURITY.md)

## Development

Run these in PowerShell after setup. Node is needed only for the JavaScript test suite.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Get-ChildItem tests -Filter *.test.cjs | ForEach-Object { node --test $_.FullName; if ($LASTEXITCODE) { throw "Test failed" } }
.\.venv\Scripts\python.exe scripts\benchmark.py
~~~

The source bundle includes synthetic examples. The generic starter profile is editable. Keep all personal databases, backups, provider files, local reports and screenshots outside Git. See [publication checklist](docs/PORTFOLIO.md). This is an AI-assisted personal project. No external service has been provisioned.
