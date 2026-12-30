# Security and scope

NEXUS is intended for a trusted, single-user Windows session. Leave the desktop on loopback. Do not expose it using public tunnels, router forwarding or a shared server. Local processes running as the user can access the database, settings and session. Request guards provide browser isolation, not a password boundary.

Keep Windows actions and cloud features disabled until needed. Recheck permissions after migration. The dashboard can revoke the current Pocket pairing, folder approvals and Windows shortcuts. This does not stop already launched programs, revoke provider credentials or turn off the external Tailscale process. Review optional Groq session consent. Browser speech services have separate privacy rules.

The database and configuration are plain text or unencrypted SQLite. Use appropriate device protection, private working directories and separate protected backups. A checksum detects accidental change and cannot authenticate a file from an untrusted source. Use only your own trusted backups. Revoking a key at its provider is necessary if it was disclosed.

Use only fictional records in a public demonstration. Redact contact details, hostnames, Tailscale addresses, pairing codes, audit details and API keys. Keep any issue report private until sensitive information has been removed. No independent security audit or production deployment certification is claimed.
