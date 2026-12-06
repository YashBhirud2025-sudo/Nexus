# NEXUS — Local-Network Windows Companion & Mobile Controller

**NEXUS** is a local-network Windows laptop companion system that turns an Android phone into a lightweight, cybersecurity-themed monitoring dashboard, wireless trackpad/keyboard, PlayStation-style gamepad, and system controller over trusted LAN Wi-Fi.

---

## Features

- **System, GPU & Thermal Monitor:** Real-time CPU (overall + per-core), RAM, disk capacity/I/O, battery, NVIDIA GPU/VRAM (`nvidia-smi`), and verified thermal readings (NVIDIA GPU temp + Windows ACPI thermal zone, showing `Unavailable / N/A` when sensors are unreadable).
- **Network Monitor & Analytics:** Per-interface and total download/upload Mbps over elapsed time, bounded in-memory + SQLite telemetry history, and lightweight HTML5 Canvas graphs.
- **Process & Window Manager:** Live process sorting/filtering, protected OS process guardrails, open window switching/minimize/maximize/close, and allowlisted app launching.
- **Media Controller:** Native Windows SMTC session metadata and playback controls (`play`, `pause`, `next`, `previous`) + master audio volume/mute via `pycaw`.
- **Remote Trackpad, Live Typing & Clipboard:** 60Hz WebSocket touchpad, left/right/double click, scroll, live character-by-character typing with mobile `Enter` support, browser/window tab shortcuts, clipboard sync, and on-demand screenshots.
- **PlayStation-Style Gamepad + Gyro:** Multi-touch DualShock layout (`D-Pad`, `L3`, `R3`, `L1/L2/R1/R2`, `△ ○ ✕ □`, `Touchpad`, `Share/Options/PS`), `FPS`/`RACE`/`RETRO` presets, Gyro Aim / Tilt Steering modes, and immersive landscape `FULL PAD` fullscreen mode.
- **Live Mobile Clock & APK-Like Fullscreen:** Distraction-free live Time/Date/Day tab, 1-tap `FULL` browser fullscreen mode, and PWA manifest/icons.
- **Windows System Controls:** Allowlisted Lock, Sleep, Restart, Shutdown (with explicit confirmation), Brightness (where supported), Power Plans, and Windows Settings shortcuts.
- **Restricted File Transfer:** Browse, upload, and download strictly inside explicitly configured root folders (`NEXUS_ALLOWED_ROOTS`) with path-traversal protection and upload size limits.
- **Windows System Tray Icon:** Displays running status, LAN URL, quick dashboard launch, and fresh pairing PIN generation.
- **Security Hardening:** 6-digit one-time pairing PIN with brute-force lockout, SHA-256 hashed bearer tokens, granular per-module permissions, session revocation, sliding-window rate limits, LAN-only IP guard, optional self-signed TLS, and audit logging.

---

## Quick Start (Windows Host)

1. Clone the repository and open the folder:
   ```powershell
   git clone <your-repo-url>
   cd Nexus
   ```
2. Double-click **`start_nexus.bat`** (or run `.\start_nexus.bat` in terminal).
   - On first run, it copies `.env.example` to `.env`, creates `.venv`, installs dependencies from `requirements.txt`, and starts the host server with a Windows system tray icon.
3. Note the **6-digit Pairing PIN** printed in the console (also viewable locally at `http://127.0.0.1:8443/api/auth/pairing-code`).
4. On your phone (on the same Wi-Fi network), open the LAN URL shown in the console (e.g. `http://<laptop-ip>:8443/`), enter your 6-digit PIN, and connect.

*(Optional)* Pass `start_nexus.bat --tls` for self-signed `https://` / `wss://` mode.

---

## Running Tests

```powershell
# Host REST, WebSocket, and security tests
.\.venv\Scripts\python.exe -m pytest host/tests -v

# Mobile UI syntax & Android 8.1 compatibility smoke test
node phone-ui/tests/ui_smoke.test.mjs
```

---

## Documentation

- [docs/SETUP.md](docs/SETUP.md) — Environment config, firewall rules, and startup task setup
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Host and mobile architecture
- [docs/API.md](docs/API.md) — REST and WebSocket endpoints
- [docs/TESTING.md](docs/TESTING.md) — Automated and on-device testing checklist
- [SECURITY.md](SECURITY.md) — Threat model and security controls
- [ROADMAP.md](ROADMAP.md) — Phased implementation status
