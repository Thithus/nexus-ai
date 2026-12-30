# NEXUS Pocket • Windows 11 and iPhone

The desktop works independently. The optional phone companion needs your laptop awake, both devices online and connected to your private Tailscale network, and NEXUS running. It works on personal networks without a public IP, Azure, a router port forward or an Apple developer subscription. It does not run a background phone service or send push notifications.

## First-time setup

1. Upgrade NEXUS on Windows first. The desktop stays at http://127.0.0.1:8765. Do not enter that URL on your phone.
2. Install Tailscale from https://tailscale.com/download/windows on Windows in its standard location. Install the official Tailscale app from https://tailscale.com/download/ios on your iPhone. Sign in on both using the same personal account, use the free Personal plan for personal use, and approve the VPN connection on your own phone. Use a private network you control. Never share credentials or pairing codes.
3. Connect both devices. For an existing network check its access rules. Use personal, untagged devices. NEXUS checks the login identity supplied by Tailscale Serve. The PC script expects the standard MagicDNS .ts.net hostname. Tailscale HTTPS can publish the device DNS name in public certificate transparency records. Choose a non-sensitive computer name before enabling certificates. No task content goes in the certificate.
4. In your Windows NEXUS dashboard choose iPhone access. Click Create pairing code and confirm. This starts only the limited companion on 127.0.0.1:8766 and displays an HTTPS address ending in :8443. Do not use any other URL.
5. Double-click PHONE.cmd in the V3.0 folder once. Leave both terminals running. If Tailscale displays a setup link for HTTPS, open it on your laptop and review the prompt. If the command exits after approval, run PHONE.cmd again. Verify it says the service is available within your tailnet and the target is http://127.0.0.1:8766. Never use Funnel or point Serve at desktop port 8765. If another service uses 8443, stop here and avoid replacing its configuration.
6. Type the displayed HTTPS URL in iPhone Safari. Include :8443. Do not bypass TLS certificate warnings. Optional: use Share > Add to Home Screen and open the new icon before pairing. A new window has its own session.
7. Enter the eight digits shown on the PC within three minutes. If they expired or disappeared during setup, click Create pairing code again on the laptop. No need to restart PHONE.cmd. A new code replaces all older codes and sessions. After five incorrect guesses a new code is required.
8. Try adding a harmless task on the phone, such as Review DNS. Open Tasks & reminders on the laptop. Mark it done on the phone and verify the desktop update. Use Quick note to add an entry to Notes & documents. A note cannot be read back from the phone.

## Scope and privacy

Pocket shows up to 100 open tasks in due-date order, today's routines using laptop time, and CPU, memory and disk readings. Due times entered on the phone use its local timezone and are converted to UTC. The phone can add tasks, complete matching open tasks and submit notes. No desktop chats, note browsing, workflow launch, system changes, raw logs or API keys are exposed. Do not put private information in a task title if you do not want it shown on the paired phone.

One active session lasts up to eight hours. Its token is held only in the open page's memory. Refreshing Safari, closing a tab, switching to a Home Screen app, iOS unloading a page or restarting NEXUS may require a new code. The page refreshes every minute while visible and has a manual Refresh button. There is no offline cache. If saving fails due to connectivity, check the desktop before repeating a write.

## Disconnect

Use Sign out on the phone or Revoke access on the PC. This invalidates the code and token for new requests. It cannot erase information already seen or copied. Stop PHONE.cmd with Ctrl+C before stopping NEXUS. Revoke locks the mobile listener. Stopping NEXUS closes it. To reconnect after a restart, use START.cmd, create a new code and run PHONE.cmd again. If a device is lost, revoke from the laptop and remove the lost device from the Tailscale admin console.

## Troubleshooting

- No address: verify the Tailscale Windows app is connected under a personal login. The script looks for C:\Program Files\Tailscale\tailscale.exe. Check MagicDNS and HTTPS are available on your private network.
- No response: keep the laptop awake. Check both VPN connections and the exact URL, including :8443. Check the private Serve window. Do not change any firewall rules or expose a public endpoint.
- Access denied: use the same owner account on both devices. A tagged device, another login, an expired session or a missing identity header can block pairing. Create a new code and reopen the address.
- The desktop is working but Pocket is not: check that 8766 is free before creating the code. PHONE.cmd checks that the NEXUS process owns the listener. Never forward the dashboard as a workaround.
- This is personal-use software. It assumes a trusted Windows account. Local programs running with your privileges can read the database. Use a device passcode and avoid shared machines.

Official guides:
https://tailscale.com/docs/features/tailscale-serve
https://tailscale.com/docs/reference/tailscale-cli/serve
https://tailscale.com/pricing

## Optional Pocket text chat

Before creating the code select Off (default), Ollama on the laptop or Groq in the cloud. The provider must already work on the laptop. Pair again to change it. After an upgrade reopen the HTTPS link in a fresh Safari tab. Desktop chat history and Windows controls stay private.

Each Groq message requires confirmation. Desktop and phone share an application limit of 6 attempts per minute and 40 per UTC day. Provider limits and possible charges are separate. Use only an eligible free account with a private key. For no cloud requests leave chat off or use local Ollama with a local model.

The laptop keeps up to two recent Pocket exchanges temporarily in memory for optional follow-ups. Clear chat, logout, expiry or revocation clears that buffer. Revocation cannot recall data already sent to a provider. Close the Safari tab to remove visible messages from the screen.

Pocket 3.0 highlights overdue work and the next incomplete routine using the existing shared data. Tap Refresh to update. Desktop Agent controls remain private.


Pocket now has a sticky navigation bar. Chat appears only when enabled for the current pairing. Use Add to reach task and note entry.


Pocket now exports dated tasks from the synced list. See INTEGRATIONS.md for the privacy and file handling instructions.
