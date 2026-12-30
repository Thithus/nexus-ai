# V3.0 release verification

The release harness runs on Linux with Python and Node against an extracted copy of the ZIP. All data is synthetic. See README.md for commands to repeat the regression suites. The in-app local check and CHECK.cmd are shorter health checks.

## Scope

- Import a sample V2.6 installation, preserve the custom profile, messages, tasks, workflows, incident records, memory cards, schedules and optional simulated configuration. Refuse a second import and handle leftover SQLite sidecar files conservatively.
- Start the packaged Uvicorn server on loopback, request the dashboard and authenticated APIs, check daily backup creation, run the manual backup script and restore to a separate directory. Verify a second restore is refused.
- Exercise the local tool router, approval checks, schedule rules, input validation, storage safeguards and simulated browser controls. Use synthetic providers and speech interfaces. JavaScript syntax checks cover all bundled scripts.

## Performance sample

Run scripts/benchmark.py for a repeatable comparison. The sample used 1,000 generated open tasks and 100 conversations in a temporary database. After one warm-up, 20 in-process HTTPX ASGI requests or request pairs were timed. The full task and conversation endpoints returned 104,467 bytes combined with a median of 13.59 ms. The compact Home endpoint returned 340 bytes with a median of 1.70 ms. Python resident memory at the end of this run was 49.7 MiB.

These are synthetic API measurements in the build environment. They exclude the normal browser, background workers, network, AI inference and the rest of Windows. They do not establish peak RAM use, model compatibility or whole-page performance on an 8 GB laptop.

## Real-device acceptance

1. Test NEXUS.cmd on Windows 11 with the old server stopped. Verify version, a task, chat history and profile. Test Ctrl+F5, browser restart, sidebar, quick guide and shutdown.
2. Use a harmless Windows workflow and cancel the preview. Try a single approved program only if desired. Revoke permissions afterward.
3. Try device speech and Stop. Test live AI only with appropriate consent. Verify scheduled work after sleep, manual backups and separate-folder recovery on NTFS.
4. Re-pair Pocket in Safari. Test a sample task, revoke access and stop PHONE.cmd. Check calendar export and the configured mail handler separately.

Physical Windows, browser rendering, voice hardware, third-party accounts, network pairing and iPhone operation require separate verification. Passing local tests is not an independent security audit.
