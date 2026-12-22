# Security policy

Learner Agent is a **local-first, single-user application**. It binds to
`127.0.0.1` and has no authentication layer by design. It must not be exposed
to a network or the internet.

## Supported versions

| Version | Supported |
|---|---|
| 1.x | Yes |
| < 1.0 | No |

## Reporting a vulnerability

Please use GitHub's **private security advisory** on the repository when it is
available. Do not open a public issue containing exploit details. If advisories
are unavailable, open a minimal issue asking for a private contact channel
without disclosing the vulnerability.

Include: affected version/commit, steps to reproduce, impact, and any suggested
fix. There is no paid bounty and no guaranteed response time; reports are
handled on a best-effort basis.

## Threat model and scope

In scope:

- Cross-site scripting or unsafe content types from uploaded files.
- Path traversal in uploads, archives or backup restore.
- Sandbox escapes from the educational Python runner.
- Local data exfiltration by the application (it must make no external calls).
- SQL injection or privilege bypass in the API.
- Data loss through backup/restore or migrations.
- Vulnerable third-party dependencies.

Known and accepted by design:

- **No authentication.** Anyone who can reach the loopback port can use the
  app. That is why it must stay on `127.0.0.1`.
- **Prompt injection is possible** from documents or skills. It is mitigated by
  typed tool validation, project scoping, explicit approval for imported
  skills, and by never executing model-generated code outside the sandbox.
  It is not eliminated.
- **The sandbox is defence in depth**, not a certified jail (macOS Seatbelt is
  deprecated by Apple). See `docs/KNOWN_LIMITATIONS.md`.
- A malicious local user with filesystem access can read the database directly;
  the app cannot defend against that.

## Privacy commitments

No telemetry, no analytics, no cloud inference, no remote assets, no data
uploads. The only network endpoint is the local Ollama server. Backups contain
personal learning data and are written with owner-only permissions.
