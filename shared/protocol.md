# NEXUS Wire Protocol

## REST API
- Base URL: `http://<laptop-ip>:8443` (or `https://` when `NEXUS_TLS_ENABLED=true`)
- Authentication header: `Authorization: Bearer <token>`

## WebSockets

### 1. Telemetry Stream (`/ws/telemetry?token=<token>`)
- **Server -> Client:**
  ```json
  { "type": "telemetry", "data": { "...": "TelemetrySnapshot (see shared/schemas/telemetry.schema.json)" } }
  ```
- **Client -> Server:**
  - Change push interval (500–30000 ms): `{ "type": "set_interval", "interval_ms": 2000 }`
  - Heartbeat: `{ "type": "ping" }` -> `{ "type": "pong", "ts": 1700000000.0 }`

### 2. Remote Input Stream (`/ws/input?token=<token>`)
Requires `remote_input` permission **and** active control session (`POST /api/desktop/session`).
- `{ "type": "move", "dx": 12.5, "dy": -4.0 }`
- `{ "type": "click", "button": "left", "double": false }`
- `{ "type": "scroll", "dx": 0, "dy": 120 }`
- `{ "type": "key", "text": "hello" }` or `{ "type": "key", "key": "tab", "modifiers": ["alt"] }`
