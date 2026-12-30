# Getting started

NEXUS AI 3.0 is a personal Windows workspace. The dashboard runs on your laptop and opens in your browser. Start with the offline tools. Chat models, cloud accounts, voice services and the phone connection are optional.

## Upgrade from V2.6

1. Revoke iPhone access in the old dashboard if active. Press Ctrl+C in the old PHONE.cmd terminal. Run BACKUP.cmd in V2.6. Keep both files that it creates.
2. Stop the old server with Ctrl+C or STOP.cmd. Extract the full ZIP beside V2.6 on a private local NTFS drive. Open the folder containing NEXUS.cmd. Keep data outside public or synced folders.
3. Double-click **NEXUS.cmd** and press **1**. Setup creates a virtual environment and downloads Python packages. If prompted, paste the V2.6 folder path containing data/nexus.db. The installer copies and verifies the database. The source stays in place.
4. Press Enter to skip optional Groq configuration transfer. Only choose YES if you meet the displayed conditions and the key is private. No payment or model is needed for the offline demo. Other environment settings use defaults. Saved desktop permissions and automations migrate with the database.
5. Leave the terminal open. Visit http://127.0.0.1:8765 on the laptop. Press Ctrl+F5 once. Confirm your name, a saved task and a chat. Click **? → Run local check**. Review profile permissions and scheduled jobs. Re-pair Pocket separately.

If installation stops, read the last message. If the database was already copied, run NEXUS.cmd again to start that copy. To roll back, stop V3.0 and start V2.6. Changes in the two folders never merge. Old backups remain in their original folder.

## Fresh start and daily use

Install 64-bit Python 3.11 or 3.12 with pip and venv, accessible via py or python. Extract the ZIP fully. Choose **2** in NEXUS.cmd only if you want a blank workspace. Edit the Explorer profile under Profile & settings. Keep the terminal open even if you close the browser. On later launches NEXUS.cmd opens the existing database directly. Stop with Ctrl+C in the desktop terminal after closing the phone connection. Check that Windows is showing file extensions if several files appear to have the same name.

## Five-minute offline walkthrough

1. **Home.** Click Add task and save “Practice DNS troubleshooting”. Refresh. Confirm the open count increased. Click the sliders to hide unused panels. Click the sidebar button to collapse it.
2. **Notes & documents.** Import example-lab.txt from the release folder. In Assistant select Offline tools and type /find DNS in the message field. Expect a line from the example. Type /checkall for four checks. Commands go in Assistant, never in PowerShell.
3. **Agent.** Select Morning check and Preview steps. Inspect the proposed reads, then approve or cancel. Try “Study DNS” for a plan you can edit before saving.
4. **Proactive.** Load Morning check and select Preview only. This checks the proposed report without creating an automation. Enable only the schedules you want.
5. **Profile & settings.** Select Back up now and then Check database & latest backup. Keep the matching .db and .sha256 files private. If a check is busy, wait and retry.

## Finding your way

Use **Ctrl+K** to find a page or search your local records. The shortcut above the search field opens the current page. Past chat excerpts are historical. The **?** button at the top explains the current page. The browser's back and forward buttons switch sections. Green Local Online means the desktop server answered. It says nothing about a remote model or the internet.

| Page | Try this |
|---|---|
| Home | Choose Chat to prepare a draft or Agent to review a goal. |
| My day | Create a routine, check it off, then review pinned notes. |
| Tasks & reminders | Filter Open, Completed or Overdue. Uncheck a task to reopen it. |
| Assistant | Choose a provider, type a message, or open Voice agent & dictation. |
| Agent | Separate goals with “then”. Review the resulting steps. |
| Notes & documents | Import text or supported documents. Save memory cards with matching keywords. |
| Integrations | Preview sample-message.eml or sample-calendar.ics. Nothing sends automatically. |
| Proactive | Review alerts and automated reports. Keep the server running. |
| Windows control | Preview Daily check. Only approved shortcuts can launch after confirmation. |
| System & network | Generate a local report and compare measurements over time. |
| SOC workspace | Use Practice cases or SOC-practice.csv with fictional evidence. |
| IT support & SOC | Record an issue, observations, actions and resolution in a ticket. |
| Azure lab | Try practice mode without credentials. Live inventory requires separate sign-in. |
| Ubuntu homelab | Optional and hidden by default. Import your own trusted snapshot only. |
| iPhone access | Pair Pocket over a private Tailscale connection. |
| Profile & settings | Set preferences, inspect permissions and verify backups. |
| Activity log | Check the recorded outcome after a sensitive action. |

## AI, memory and voice

Offline tools match supported phrases. A general question needs a configured provider. For optional Ollama, install it locally and pull the model named in .env.example. Launch one small model at a time and watch available memory. Stop model use if Windows starts paging heavily. You can use the rest of NEXUS without Ollama.

Create a Goal card named “SOC practice” with “I have 30 minutes each evening” and keywords “SOC, triage”. Start a new chat, type “How can I practice SOC triage?” and choose Review memory. Inspect the suggested text before selecting excerpts. An offline preview works without a model. Cloud providers receive data only through configured features. Check all sharing choices before sending, including Groq session consent. Keep cloud off for zero API spending.

Open Voice agent & dictation. Test speaker, choose a language and check recognition support. Start voice agent and say “My tasks”. Optional device-mode follow-ups allow “Next task” and “Repeat” for up to five turns within two minutes. Browser service can send audio off-device and requires separate permission. Other requests become drafts. Stop cancels listening. A spoken approval cannot authorize Windows actions.

## Automations and integrations

The advanced scheduler checks every 30 seconds with a ten-minute execution window. It can create a follow-up and record the outcome. A linked Windows workflow stays subject to approval. Existing Automatic tasks use separate recurring rules. Check both panels before enabling similar schedules. Reminders are dashboard alerts and require the dashboard open.

In Integrations, select a plain-text email, paste text or load a document. Find follow-ups uses English keywords. Verify the original before creating tasks. An email handoff opens your configured mail application for review. Calendar exchange imports selected single events as dated tasks. Review all dates. Exported tasks become 30-minute events. Calendar changes do not sync back automatically.

## Phone and privacy

Keep desktop port 8765 local. Sign in to your private Tailscale network on both devices. Choose iPhone access, Create pairing code and run PHONE.cmd. Open the displayed private HTTPS address with port 8443 in Safari. Enter the current code within three minutes. For Home Screen use, add the shortcut before pairing. Keep the laptop awake. Revoke access and stop PHONE.cmd when done. Pocket cannot approve desktop actions.

## Maintenance and recovery

Start with the local check under **?**. If the dashboard will not load, run CHECK.cmd after setup. The check exercises a temporary database and inspects the installed database if present. It prints no chat or task content. Read the last terminal message. A missing model is compatible with normal offline use.

Automatic backups default to once a day while the server runs. Seven automatic copies and manual backups are retained locally. Copy a verified pair to a separate protected drive. Keep your current installation intact. Restore into a fresh folder with NEXUS.cmd option 3. Select your own backup, type RESTORE, and start the recovered copy. Recheck permissions and paused schedules. Read docs/RECOVERY.md first.

## Handoff checklist

- Confirm migrated records and check the sidebar version.
- Verify a manual backup and practice a separate restore.
- Confirm a cancelled workflow makes no change.
- Test voice, paired Safari and your chosen model separately if enabled.
- Keep the V2.6 folder until you are satisfied. Share only the untouched release source, never your working folder.
