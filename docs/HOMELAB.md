Enable the optional Ubuntu homelab sidebar link in Profile & settings before following this guide.

# NEXUS and your Ubuntu VM

## Try the workflow without a VM

Open Ubuntu homelab in the left menu and click Try practice case. Look at the free disk space and cron status. The sample has under 10% free space and a failed service. These are two observations. Their relationship is unproven. Missing SSH does not by itself indicate a fault.

Click Use in IT support. Review the text and click Create ticket. Save an Investigating note describing the evidence you would need, such as disk usage and the local service status. Keep the practice label in exports. No simulated snapshot is added to real history.

## Windows host check

Click Check VirtualBox. This is an on-demand check of your local registered machines and available memory. It uses the standard Program Files installation of Oracle VirtualBox and the current Windows user. It never starts or changes a VM. A VM absent from the running list could be stopped, saved or otherwise unavailable. The result does not establish that Ubuntu has booted. The RAM warning below 2 GiB available is a caution, not a sizing rule. On this 8 GB Dell, avoid running Ollama and a VM together when memory is tight. You can collect in Ubuntu, shut it down normally, then review on Windows.

## Capture a real snapshot

1. Use an existing Ubuntu VM you control. If none is installed, practice mode works independently. NEXUS does not install VirtualBox or an OS.
2. Copy only ubuntu/nexus_snapshot.py from the extracted release to the guest using your existing transfer method. If using VirtualBox shared folders, use a separate empty exchange folder containing only this script. Guest Additions and appropriate guest permissions are needed for this method. Keep the project, .env, documents, backups and database outside the share. A read-only share is sufficient to run the collector and copy the output manually.
3. In Ubuntu, open a terminal in the directory containing the script. Run the following as a regular user.

    python3 nexus_snapshot.py

4. Copy the complete JSON including braces into Ubuntu homelab on Windows. If you already have guest-to-host clipboard sharing enabled, you can use it. You can also save the capture to a new file with the following command in a writable guest directory.

    python3 nexus_snapshot.py > nexus-first.json

5. Transfer only that JSON to Windows using a trusted method, then select the file in the dashboard. Use a different filename for each new capture. If using a writable exchange share, dedicate it to these files and disconnect it after transfer. Never run programs returned by the guest.
6. Enter a short alias like Ubuntu-Lab and click Save local snapshot. Use that alias only for this VM. The alias identifies your own grouping and is not authenticated. The collector omits hostnames, IP addresses, credentials and raw logs. Reports are self-reported snapshots. They cannot establish the identity or integrity of a guest.
7. Collect again later. The report compares to the closest earlier capture with the same alias using the guest clock. Compare disk and memory changes and look for service transitions. Review unexpected results inside Ubuntu before drawing conclusions.

## What gets measured

The collector reads Linux /proc/meminfo, /proc/uptime and root filesystem usage. It queries four fixed service units with systemctl show. An inactive or missing unit may be intentional. Unknown can mean systemd could not be queried. The 15% memory and 10% disk thresholds are simple prompts to investigate. No scanning, SSH access, network listener, package changes or unattended scheduling are involved.

## Troubleshooting

- If Check VirtualBox cannot find the program, check VirtualBox Manager under your normal Windows account. A custom install path is not detected. Manual imports still work.
- If the guest cannot access a share, use another existing transfer method or check Guest Additions. Never expose port 8765.
- A JSON error usually means partial output, terminal prompts or the wrong file. Choose the JSON output, not the Python script. Inputs up to 8 KiB are supported by the form.
- If a capture was already imported, open it from history. Duplicate alias and time pairs are rejected. Remove old snapshots manually when you reach 100. Deleting a snapshot leaves reports already copied to tickets, downloads, chat and backups.
- Support drafts remain local until you choose to send a message to a cloud provider. Review any personal information before sharing. Treat any suggested repair as advice and verify it first.
