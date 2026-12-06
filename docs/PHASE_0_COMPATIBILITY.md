# NEXUS — Phase 0 Compatibility Report & Architecture Decisions

> **Status:** Phase 0 complete (pending owner sign-off on open decisions and Phase 1 start)  
> **Scope note:** Per project owner feedback, **Module G (Remote Desktop)** excludes live screen viewing/streaming on the phone and focuses on remote input (touchpad movement, left/right click, scroll, keyboard input), window switching, on-demand screenshot capture (if kept), and clipboard synchronization.

---

## 1. Verified Host Environment (ASUS TUF A15)

| Component | Verified Value | Notes |
|---|---|---|
| **OS** | Microsoft Windows 11 Home Single Language (`10.0.26300`, Build `26300`) | — |
| **System Model** | `ASUSTeK COMPUTER INC. ASUS TUF Gaming A15 FA506NCQ_FA506NCQ` | ASUS Armoury Crate services present and running |
| **CPU** | AMD Ryzen 7 170 with Radeon Graphics (8 cores / 16 logical processors) | — |
| **RAM** | `16,452,861,952` bytes (~15.32 GB usable) | 16 GB physical; portion reserved for integrated Radeon graphics |
| **Integrated GPU** | AMD Radeon(TM) Graphics (Driver `32.0.21036.1002`) | — |
| **Dedicated GPU** | NVIDIA GeForce RTX 3050 Laptop GPU (Driver `32.0.16.2101`, `4096 MiB` VRAM) | Verified via `nvidia-smi` |
| **Python** | `Python 3.14.6` (`pip 26.2.1`) | Verify wheel availability for FastAPI/Uvicorn/pywin32 in Phase 1 `.venv` |
| **Node.js** | `v24.18.0` | Available if needed for frontend tooling/tests |
| **Git** | Not installed / not on `PATH` | Only `NEXUS_MASTER_PROJECT_SPEC.md` existed in workspace |

---

## 2. Telemetry & Sensor Findings

### NVIDIA GPU (`nvidia-smi`)
- **Status:** Working without elevation.
- **Verified readable fields:** GPU name, driver version (`621.01`), VRAM total/used/free (`4096 MiB` total verified), GPU utilization (`%`), GPU temperature (`°C`), and power draw (`W`).
- **Unavailable field:** `fan.speed` returned `[N/A]` (expected for EC-controlled laptop GPUs).

### CPU / Thermal / Fan Sensors
- **`root/wmi` `MSAcpi_ThermalZoneTemperature`:** Failed with `Access denied` in a non-elevated session.
- **LibreHardwareMonitor / OpenHardwareMonitor:** Neither `root/LibreHardwareMonitor` nor `root/OpenHardwareMonitor` WMI namespaces exist, and no LHM/OHM binaries were found.
- **Windows Performance Counter (`\Thermal Zone Information(*)\Temperature`):** Readable without elevation (`\_tz.thrm` returned `328` K / `54.85 °C`), representing a generic ACPI thermal zone rather than per-core CPU package temperature or fan RPM.
- **Decision:** GPU temperature will come from `nvidia-smi`. CPU/system thermal zone can optionally be exposed clearly labeled as ACPI Thermal Zone, while per-core CPU temperature and fan speeds will display `N/A` / `Unavailable` unless LibreHardwareMonitor (running elevated/as a service) is explicitly added and verified later. Never fabricate readings.

---

## 3. Network & Connectivity Findings

- **Active Wi-Fi Interface:** `Wi-Fi` (`<local-lan-ip>/24`), verified on a private Wi-Fi / mobile hotspot network.
- **Network Profile & Firewall:** Windows classifies the active Wi-Fi connection as `Public`, and Windows Defender Firewall is enabled across `Domain`, `Private`, and `Public` profiles.
  - **Action needed in Phase 1:** Allow inbound connections on the chosen NEXUS LAN port (for the local Wi-Fi subnet) or mark the trusted home/hotspot network as `Private`.
- **WLAN Metadata Restriction:** `netsh wlan show interfaces` requires Windows Location Services and elevation (`error 5`). Traffic rates (`psutil.net_io_counters`) and interface IP details (`psutil.net_if_addrs`) remain available without elevation.
- **VPN Adapter:** `McAfee VPN` adapter is present (currently inactive / link-local `169.254.249.46`). If active later, it could interfere with local LAN routing.

---

## 4. Phone Compatibility (Samsung Galaxy J7 Prime — Android 8.1)

- **Target constraints:** Android 8.1 uses an older mobile browser/WebView and limited CPU/RAM compared to modern devices.
- **Impact of removing live screen streaming:** Eliminates the heaviest bandwidth, video decoding, and battery bottleneck.
- **Frontend compatibility plan:**
  - Serve plain, lightweight HTML/CSS/JS (ES6-compatible without cutting-edge ES2022+ syntax or heavy SPA frameworks).
  - Use a single WebSocket connection for telemetry + low-latency remote trackpad/keyboard input, with clean reconnect/backoff handling.
  - Use lightweight canvas/SVG charts or an Android 8.1-compatible Chart.js release with bounded data points.
- **To verify on device in Phase 1:** Confirm the Galaxy J7 Prime's browser name/version and verify phone-to-laptop reachability (`http(s)://<laptop-ip>:<port>`) on the active Wi-Fi/hotspot (checking for client isolation).

---

## 5. Proposed Architecture Decisions (For Approval)

1. **Backend Stack:** Python `3.14.6` in a dedicated `.venv`, FastAPI + Uvicorn (subject to wheel install check in Phase 1), `psutil`, `pydantic`, `pillow` (for screenshots if kept), `pycaw` (volume), `pyperclip` (clipboard), and `nvidia-smi` subprocess/NVML wrapper.
2. **Frontend Stack:** Lightweight mobile-first HTML/CSS/JS served directly by the host backend (zero build step required; optional PWA manifest if supported on J7 Prime browser).
3. **Module G Scope:** Remote trackpad (mouse move, left/right click, scroll), phone keyboard input, window switching, clipboard sync, and optional on-demand screenshot capture — **no live screen streaming**.
4. **Transport & Security:** Bind to the local LAN interface (not public internet), enforce explicit pairing + token auth before privileged actions, and use self-signed HTTPS/WSS (verify J7 Prime browser behavior with local TLS certificates before Phase 9 hardening).

---

## 6. Open Owner Decisions (Section 10)

1. Confirm whether **on-demand screenshots** and **display selection** stay in Module G (since live screen streaming is removed).
2. Confirm whether `NEXUS_MASTER_PROJECT_SPEC.md` should be updated to reflect the Module G change.
3. Confirm which **folders** (if any) should be allowlisted for Module J file browsing/transfers.
4. Confirm preference on **PWA vs. browser-only** dashboard.
5. Confirm whether phone + laptop will use a **home Wi-Fi router** or a **phone hotspot** (important for client isolation and firewall rules).
