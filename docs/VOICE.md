# NEXUS 3.0 • Voice guide

Keep the V3.0 terminal open. Open http://127.0.0.1:8765 in a desktop browser and select Assistant. If you still see the previous version, stop the previous server, run START.cmd in V3.0 and press Ctrl+F5. The speech controls sit above the message field.

## Voice agent on the Windows dashboard

In Assistant expand Voice agent & dictation. Open Voice options, try Test speaker and check the language pack. Use headphones in shared spaces. Select Start voice agent, accept the session prompt and say “My tasks”. Your current first open task appears in the voice panel. Tasks are ordered by due date, then newest first. No AI account is required.

For follow-ups, check Listen after replies before starting in device mode. Wait until playback ends and the listening prompt returns before saying “Next task”, “Previous task”, “Repeat” or “Stop listening”. The session ends after five phrases or two minutes, whichever comes first. Individual microphone attempts time out after 30 seconds. Silence or a speech error ends the session. Stop cancels active capture, playback or a pending restart. Closing the voice panel or hiding the tab also stops the session. No background wake word. Browser service requires permission for each phrase and never restarts automatically.

### Read-only shortcuts

| Say | Result |
| --- | --- |
| My tasks, daily briefing | One open task with its due time if available. Briefing adds the date. |
| Next task, previous task | Move through the live list in the same session, up to 100 positions. Changes to the list may shift items. |
| Check my PC, what about memory, free storage | CPU, RAM or disk usage |
| Battery, network status | Battery reading or active network interface names |
| What time is it, voice help, repeat | Browser time, examples or the last voice answer |

The voice agent recognizes a fixed set of English phrases. It sends only a topic and position to the desktop server for lookups. Results are displayed and read using an available local voice. No transcript or answer is added to chat history by a shortcut. The activity log records successful lookup topics. Clear result removes the visible answer. A missing playback voice ends follow-ups. Use the displayed text or choose an installed voice.

### Other questions and approvals

Unrecognized phrases, general AI questions and action requests go to an editable transcript. Hear transcript is optional. Use Add to message, review the entire draft and provider, then Send. For AI follow-ups stay in the same conversation and use the provider's available history options. Read new replies is optional. Review memory works separately.

If chat asks for local approval, Read request aloud plays the confirmation text. Check it against the screen. Approve once is a manual action. Cancel or Escape declines. Saying “yes” never approves. Voice does not change Windows permissions. Never speak private information to an online recognizer.

## Speak for dictation

Select Offline tools for your first test. Choose Voice options and Test speaker. Pick a voice or leave automatic language matching on. Press Speak once and say “Check my battery”. Stop cancels capture. A short pause should finish the phrase automatically. The microphone session times out after 30 seconds. No wake word or continuous background recording is included.

Review the transcript, correct errors and click Add to message. This appends to existing text and clears the per-message context, cloud permission and Groq session permission. Choose your provider, review any sharing options, then click Send. Dictation alone never executes a command. A Windows action still needs confirmation. Cancel if any step is unexpected. To discard unsent speech, use Discard before insertion or clear the message box after insertion. Leaving the chat clears the pending transcript. Switching tabs stops capture and playback.

## Speech and privacy

Input and output use separate browser features. The chat provider setting does not choose the speech service.

- On this device only requests browser-based local recognition. NEXUS refuses to silently fall back if the browser lacks the processLocally option. Recognition can fail when the corresponding language data is missing. Use Check language and, when offered, Install pack. The browser manages the download after you click Install. If unavailable, choose another language or an optional online method.
- Browser service is optional. The browser may transmit audio to its recognition provider and may require internet access. Every such attempt requires confirmation. Never dictate credentials, private case evidence or API keys.
- NEXUS has no audio upload endpoint and writes no recordings. Transcripts enter chat history only if submitted successfully. The browser and operating system have separate privacy policies.
- Read aloud and Read new replies select only voices reported as local by the browser. Spoken text can include private notes or PC details. Automatic reading starts off and resets on reload. Use headphones when appropriate. Playback covers the first 4,000 characters. A browser may require a manual click on Read aloud.
- English, Tamil and Sinhala are selectable recognition requests. Actual language and accent support depends on the browser and device. The assistant does not translate commands. Built-in shortcuts use English. For Tamil or Sinhala conversation use a configured language model. Matching output voices must be installed separately. Automatic matching uses the script in the reply, and a manually selected voice overrides matching.

## Fixes

- No Speak button or broken layout — reload V3.0, check the version badge and scroll to the chat composer.
- Microphone blocked — check site microphone permissions for the local address and Windows Settings > Privacy & security > Microphone. Check the default input device. Reload after a permissions change.
- No transcript — try one short phrase in a supported language. Check the selected mode. If an on-device pack is unavailable, you can always type. Browser service requires explicit consent.
- No sound — check Windows output volume, the tab mute setting and Test speaker. Select a local voice that matches the reply. If the local voice list is empty, check installed Windows speech voices, then restart the browser.
- Unwanted words — edit or discard before sending. Never confirm an unintended workflow.

Technical references
https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition
https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService
