# NEXUS API Reference

All endpoints except `/api/health`, `/api/auth/pair`, and localhost-only `/api/auth/pairing-code` require `Authorization: Bearer <token>`.

## Health & Authentication
- `GET /api/health` — Host status, OS, uptime, local IPs, TLS state, active remote session indicator.
- `GET /api/auth/pairing-code?refresh=false` — **Loopback only (`127.0.0.1`)**; returns/rotates active 6-digit PIN.
- `POST /api/auth/pair` — `{ "code": "123456", "device_name": "Galaxy J7 Prime" }` -> returns bearer token.
- `GET /api/auth/me` — Current device session and permissions.
- `GET /api/auth/sessions` (`admin`) — List paired sessions.
- `PUT /api/auth/sessions/{device_id}/permissions` (`admin`) — Update device permissions.
- `POST /api/auth/sessions/{device_id}/revoke` — Revoke session (`admin` or self).
- `GET /api/auth/audit?limit=100` (`admin`) — Recent audit events.

## Telemetry & Analytics
- `GET /api/telemetry` (`telemetry`) — Full live telemetry snapshot.
- `GET /api/telemetry/history?range_seconds=300` (`telemetry`) — Bounded history + peaks.
- `WS /ws/telemetry?token=...` (`telemetry`) — Real-time telemetry stream.

## Processes, Windows & Apps
- `GET /api/processes?search=&sort_by=cpu&limit=80` (`processes_read`)
- `POST /api/processes/{pid}/terminate` (`processes_control`, `{ "confirm": true }`)
- `GET /api/windows` (`processes_read`)
- `POST /api/windows/{hwnd}/action` (`processes_control`, `focus|minimize|maximize|restore|close`)
- `GET /api/apps` (`processes_read`) & `POST /api/apps/launch` (`processes_control`)

## Media & System Controls
- `GET /api/media` (`media`) & `POST /api/media/action` (`media`)
- `GET /api/system/capabilities` (`system_controls`) & `POST /api/system/action` (`system_controls`)

## Remote Input, Gamepad & Clipboard
- `GET /api/desktop/session` / `POST /api/desktop/session` (`remote_input`)
- `POST /api/desktop/mouse/move|click|button|scroll`, `POST /api/desktop/keyboard` (`remote_input` + active session)
- `GET /api/desktop/displays`, `GET /api/desktop/screenshot` (`remote_input`)
- `GET /api/desktop/clipboard`, `POST /api/desktop/clipboard` (`remote_input`)
- `WS /ws/input?token=...` (`remote_input` + active session; supports `move`, `click`, `mouse_state`, `scroll`, `key`, `release_all`)

## File Management
- `GET /api/files/roots`, `GET /api/files/list`, `GET /api/files/download` (`files_read`)
- `POST /api/files/upload` (`files_write`)
