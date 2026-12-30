# Backups and recovery for NEXUS 3.0

## First check

Open Profile & settings → Reliability & security. Wait for startup backup activity to finish, then click Check database & latest backup. If there is no snapshot, select Back up now. A successful check confirms SQLite integrity, required tables and basic relationships at the time of inspection. It cannot guarantee that your records are complete or that the disk will remain healthy.

## Daily protection

Daily snapshots are enabled by default. A separate local thread checks when the server starts and roughly every 15 minutes, using the laptop date. There is no need to leave the browser open. The machine must be awake with NEXUS running. No service, cloud drive or Windows scheduled task is installed. If you pause and then resume, the next check may take 15 minutes. Missed days are not recreated.

A successful automatic backup keeps the seven newest automatic snapshots. Unrecognized files, manual snapshots and older snapshots with mismatched checksums are excluded from automatic deletion. If a backup fails, check free storage, file permissions and that the database is readable. The copy requires at least the database size plus 64 MiB of free space on the destination drive. Use a private local NTFS folder with hard-link support. A failed or interrupted run can leave partial .tmp files or a checksum without a matching database. These are not restore points.

Back up now and BACKUP.cmd create manual snapshots. Each V3.0 snapshot includes a .db file and a matching .sha256 file in data\backups. Keep the filenames unchanged. A checksum helps detect accidental changes. Anyone able to change both files could replace both, so only use your own trusted copies.

The database contains personal material including profile, chats, uploaded document text, schedules, notes, messages and audit records. It can contain secrets you entered yourself. The separate .env configuration, original documents, browser settings, pairing sessions, model files and program code are excluded. Backups are not encrypted by NEXUS. Use a private Windows account and protect the storage. A second copy on the same disk cannot protect against theft or disk failure. Copy a verified pair to a separate private, protected drive. Deleting records later does not remove them from existing copies.

## Restore without overwriting your current installation

1. If possible, revoke iPhone access. Stop PHONE.cmd with Ctrl+C and stop the desktop server. Keep the original folder and all database and journal files.
2. Extract a second clean copy of the V3.0 ZIP in another private location. Give the folder a distinct name, such as NEXUS-Recovered.
3. In that fresh folder run SETUP.cmd. Do not run START.cmd or UPGRADE.cmd there yet. Setup downloads Python dependencies.
4. Run RESTORE.cmd in the fresh folder. Drag the chosen backup .db into the prompt, or paste its full path. Keep its .sha256 beside it. Type RESTORE to confirm. Only original legacy nexus-YYYYMMDD-HHMMSS-ffffff.db files from earlier versions can be checked without a checksum. Never use the live database as input.
5. After success, run START.cmd in the recovered folder. Review your latest task, chat and memory. Check the restored database from Profile & settings. Existing database or journal files block recovery. If a recovery attempt fails, leave the original intact and retry in a new clean copy using an earlier trusted snapshot.
6. Desktop permission preferences reset to safe defaults. Advanced automation and recurring automatic task rules are paused. Review them manually before enabling. Routines and reminders may still appear. Check the daily backup setting, pair your phone again, and configure eligible providers separately if desired. No changes are merged between installations.

An ordinary version upgrade uses UPGRADE.cmd instead. It keeps your saved permissions and schedules. Older backup folders stay in the older installation.

## Access review

Revoke phone and desktop permissions clears the current phone pairing and code, disables app launches and Windows shortcuts, and clears folder approvals. Close any remaining PHONE.cmd terminal separately. This does not terminate actions already started, close an application, disable cloud configuration, pause automation or remove previously copied data. Review other open browser tabs before saving settings. Loopback and browser checks do not isolate the app from another process running under your own Windows account.
