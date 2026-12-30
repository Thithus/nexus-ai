# Personal integrations

Open Integrations from the Windows sidebar or press Ctrl+K and type Integrations. No account, paid API, Outlook add-in or cloud service is needed. File exchange is manual. Changes made later in an external calendar do not update NEXUS.

## Email and document follow-ups

1. Use Email file to preview sample-message.eml from the project folder, paste text, or choose an existing document and click Load document. Notes & documents → Follow-ups opens the same tool. Existing PDF, DOCX and text import limits still apply.
2. Click Find follow-ups. English keyword rules show up to twelve unique candidate lines with source numbers. They can miss deadlines or suggest irrelevant text. Check the original. Draft task opens an editable title and optional date. Save only after verifying both. Long titles are shortened to 300 characters. Select up to 4,000 characters in the source to save a note.
3. Start reply prepares a greeting and subject. Enter a recipient yourself. It deliberately omits sender details, links, quoted messages and attachments. Check the address against a trusted source. Templates replace the body after confirmation. Copy text copies the subject and body to the device clipboard. Save as note stores a local copy after review.
4. Open mail app hands the displayed draft to the registered mailto handler only after confirmation. Sending happens in that application. It may upload or automatically save the draft. Use Copy text for a long message, unsupported address, unavailable mail handler or mail website. Clear draft and Clear source remove the current fields. Unsaved fields are temporary. Clear any sensitive clipboard content separately.

Preview accepts plain text email bodies in .eml files up to 42,000 bytes. HTML-only mail is unsupported. Attachments are ignored. Paste just the relevant text from large messages. Only the first 20,000 characters of a loaded source are displayed. Check what you share, especially for security logs. No automatic mailbox access, link opening or AI submission occurs.

## Calendar

1. Under Calendar exchange select sample-calendar.ics to preview two fictional events. Use a real UTF-8 .ics file for your own dates. Only review and select what you need. NEXUS shows up to 50 one-time events per file, with a 42,000 byte limit.
2. Check the displayed start times. UTC and floating laptop times are supported. Named time zones require matching system zone data and may be skipped on Windows. Prefer UTC exports. Custom timezone definitions are not interpreted. All-day events use 09:00 laptop time. Recurrences, cancellations, invalid or ambiguous times and unsupported items can be skipped. This is a basic importer for trusted files, not a full calendar client.
3. Import selected events creates tasks due at the event start. Existing tasks with exactly matching titles and instants, including completed tasks, are skipped. The current import does not apply later changes, deletions, invitations or alarms. Delete unwanted test tasks from Tasks & reminders.
4. Select dated open tasks and click Download .ics. Each task becomes a 30-minute event beginning at its due time. Review the file in your calendar app before accepting it. Only titles and times are included as personal content. Repeated external imports may create duplicates.

## Pocket

After pairing, tap Refresh and scroll to Open tasks. Export dated tasks appears when dated tasks are shown. Confirm to export all dated tasks in the current phone view (up to 100). The phone creates the file from existing synced data. Use the device's download or sharing controls as available. If opening fails, download from the desktop instead. No new private desktop data is exposed through Pocket. The email and document tools are desktop only.

Preview files are processed by the local FastAPI server. Previews do not create database entries. Explicit saves create standard tasks or notes with existing backup and phone visibility rules. Exported calendars, notes and drafts can contain personal data. Keep them private.
