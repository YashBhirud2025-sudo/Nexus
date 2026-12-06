# NEXUS Security Model

## Threat Model & Baseline
- The phone is treated as an **untrusted client until paired**.
- The Windows host is the sole authority: every privileged REST endpoint and WebSocket validates bearer token authentication, session expiry/revocation, and granular permissions.

## Controls Implemented
1. **LAN-Only Guard (`NEXUS_LAN_ONLY=true`):** Rejects non-RFC1918/non-loopback client IPs (`403`) to prevent accidental public internet exposure.
2. **One-Time 6-Digit Pairing PIN:** Generated with `secrets.randbelow`, stored as SHA-256 hash in SQLite, expires after `NEXUS_PAIRING_TTL_SECONDS`, and locks out after `NEXUS_PAIRING_MAX_ATTEMPTS` failures. Only viewable locally via host terminal or loopback `127.0.0.1` (`GET /api/auth/pairing-code`).
3. **Session Tokens:** Random `nxs_<urlsafe>` tokens hashed with SHA-256 at rest, with expiration and instant revocation (`POST /api/auth/sessions/{device_id}/revoke`).
4. **Granular Permissions:** `telemetry`, `processes_read`, `processes_control`, `media`, `remote_input`, `system_controls`, `files_read`, `files_write`, `admin`.
5. **Remote Input Session Gate:** Mouse and keyboard endpoints reject input (`403`) unless the paired device explicitly activates a control session (`POST /api/desktop/session`).
6. **Allowlisted System Actions & No Arbitrary Shell:** Only predefined system actions (`lock`, `sleep`, `restart`, `shutdown`, volume, brightness, power plans, `ms-settings:` pages) and allowlisted apps (`NEXUS_APPROVED_APPS`) can run. `sleep`, `restart`, `shutdown`, window `close`, and process `terminate` require `confirm=true`.
7. **Path Containment:** File operations strictly resolve and verify containment inside `NEXUS_ALLOWED_ROOTS`, blocking `..`, drive prefixes, null bytes, invalid filenames, and symlink escapes.
8. **Audit Logging:** Security and privileged actions are recorded in SQLite `audit_logs` and `data/nexus.log` without logging tokens or pairing codes.
