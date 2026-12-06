# NEXUS Architecture

## High-Level Design
- **Host Authority (`host/app/`):** FastAPI + Uvicorn server running on the Windows laptop (`ASUS TUF Gaming A15`). All telemetry reads, Win32 API calls, SMTC media integration, file containment, and authorization checks occur strictly on the host.
- **Mobile Dashboard (`phone-ui/`):** Static HTML/CSS/ES6-safe JavaScript served directly by FastAPI on `/`. Engineered for Samsung Galaxy J7 Prime (Android 8.1) with zero external CDNs, zero build toolchain, and lightweight Canvas charts.
- **Persistence (`data/nexus.db`):** SQLite WAL database storing hashed pairing codes, hashed bearer sessions, device permissions, audit logs, and bounded telemetry history.

## Module Mapping
- `services/cpu_ram.py`, `gpu.py`, `sensors.py`, `network.py`, `history.py`: Telemetry & analytics.
- `services/processes.py`, `windows.py`: Process enumeration, window switching, allowlisted app launch.
- `services/media.py`: WinRT SMTC sessions + `pycaw` audio endpoint.
- `services/remote_input.py`: Win32 `SendInput` trackpad/keyboard, monitor info, on-demand JPEG screenshots, clipboard sync (live screen streaming excluded per project owner).
- `services/system_controls.py`: Allowlisted Windows lock, sleep, restart, shutdown, brightness, power plans, Settings shortcuts.
- `services/file_service.py`: Approved-root-only directory listing, upload, and download.
- `security/`: Pairing, authentication, permissions, rate limiting, LAN IP check, TLS certificate generator, audit logging.
