# Troubleshooting on Windows 11

## Setup won't start
Extract the ZIP completely. Right-click the ZIP in Properties and choose Unblock if Windows flags the archive and you trust its source. Do not disable antivirus. Open PowerShell in the extracted folder and run `py -3 --version`. Install Python 3.11/3.12 if absent, open a new terminal, rerun SETUP.cmd. If the virtual environment was created with the wrong Python, stop the app and remove only the .venv directory, then rerun setup. This does not delete data.

## pip cannot install
Internet access to PyPI is necessary. Check the network and proxy policy. Copy the exact terminal error. Don't bypass TLS verification. Setup does not download the optional model.

## Browser says connection refused
Keep the START terminal open. Wait for the Uvicorn startup message and refresh http://127.0.0.1:8765. If port 8765 is occupied, stop NEXUS and choose another unused local port in .env (NEXUS_PORT=8875), then restart using the launcher. Do not expose it externally. If a token error occurs after a restart, refresh the whole dashboard.

## Ollama offline or model missing
Start Ollama, run `ollama list`, and compare the model tag to NEXUS_MODEL in .env. Pull the selected model if absent. Restart NEXUS after config changes. If the chat times out, close nonessential applications and try a shorter prompt/smaller model. System tools, tasks and notes still work without Ollama.

## Cloud unavailable
Expected by default. Do not enable cloud simply to fix local chat. If you voluntarily enable cloud, check the provider's API model ID, key and quota; do not post keys in support chats. Groq also supports optional consent for the current tab.

## Stop and back up
Ctrl+C in the START terminal is the best graceful stop. STOP.cmd refuses a mismatched process marker and terminates only a matching recorded NEXUS process; this may be abrupt. If it refuses, use the original terminal. BACKUP.cmd creates a consistent SQLite backup, even if the app is running. Restore only while stopped (README). If NEXUS refuses to start because of a stale server marker, verify no NEXUS process is running before removing only data/server.json.

## Reminders and remote access
The dashboard displays alerts while open. Background reports can run while the terminal is running and the laptop is awake. For Pocket use docs/IPHONE.md. Keep the desktop local and never enable router port forwarding.

## What to share when requesting help
Windows version, Python version, setup/start error messages, model tag and the available RAM shown in the dashboard. Redact usernames, file paths if sensitive, personal notes, API keys and anything confidential.

## The upgrade says a database already exists

Stop the app. Preserve both folders. Extract a fresh copy into a new empty directory and run UPGRADE.cmd before START.cmd. Paste the full path of the intended old folder if prompted. To use different folders for different versions, keep only one running at a time.

## No filename matches

Save approved folders in Profile & settings. Use at least two characters. Redirected or OneDrive-managed folders might be skipped. For text searches, import the file into Notes & documents and use /find instead.

## Connection recovery

If the dashboard says Disconnected, keep the terminal open and use Check connection. If the Python server exited, run START.cmd in the V3.0 folder. Copy unsaved drafts and reload if the session token changed. Check the ticket queue or chat history before repeating a request. If another version is open, stop it from its own folder first. Refresh preserves the current section.

If Windows events says unavailable, try the practice case and verify that the current account can read the channel in Event Viewer. Local policy, a disabled channel or a timeout can prevent collection. Do not disable security controls or run the dashboard as administrator. No matching events means the query returned none within the window. The dashboard is an on-demand viewer.

If the DNS check fails, check Wi-Fi and whether access requires a proxy or captive portal. It uses a fixed destination. Corporate networks may disallow direct requests. No internet test runs in the background.

If a case has changed, copy your note, reopen the ticket and compare the current timeline before resubmitting. Downloads contain only saved changes and your edits to the export preview.

## Windows control

- If the new menu is missing, check the 3.0 badge and refresh with Ctrl+F5. Keep only one release running.
- If Study mode is blocked, check the approved Windows apps box and click Save permissions. Try Daily check to verify the rest of the workflow.
- If a Settings page or folder is blocked, check the separate Windows shortcuts switch. Approve only folders you want to use. OneDrive redirection may make a folder unavailable. Open it manually instead.
- If the preview expires, review and approve a new one. If the connection drops during execution, inspect open applications, task history and Activity log before repeating the request.
- To cancel a pending focus reminder, mark the corresponding task done or delete it. Enable dashboard reminders for alerts.

## Voice issues

See VOICE.md for recognition modes, microphone access, local voices and privacy.


For a missing database, low storage, backup error or failed check, preserve the complete installation and see RECOVERY.md. Use your own local NTFS drive. If the browser does not open automatically, type http://127.0.0.1:8765 in the address bar while the terminal is open.
