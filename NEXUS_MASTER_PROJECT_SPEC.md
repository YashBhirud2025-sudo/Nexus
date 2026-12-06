# NEXUS — Master Project Specification

> **Project status:** Planning / requirements baseline  
> **Document purpose:** Give the developer and any AI coding agents a single, unambiguous specification for planning and implementing NEXUS.  
> **Important:** This document defines what to build. It does not authorize implementation by itself. Start coding only when the project owner explicitly says to begin.

---

## 1. Project overview

**NEXUS** is a local-network laptop companion system. It turns a Samsung Galaxy J7 Prime into a secondary dashboard and remote controller for an ASUS TUF A15 running Windows.

### Devices

- **Host:** ASUS TUF A15 — Windows laptop
- **Controller:** Samsung Galaxy J7 Prime — Android 8.1
- **Primary connection:** Trusted local Wi-Fi network (LAN)
- **User interface:** Mobile-friendly web dashboard, with optional PWA support if compatible with the phone/browser

### Main objectives

1. Monitor laptop hardware and system activity in real time.
2. Display performance metrics and historical graphs on the phone.
3. Inspect running processes and applications.
4. Control supported Windows media sessions.
5. View and control the laptop desktop remotely.
6. Provide selected Windows system controls.
7. Transfer files and share clipboard content within explicitly approved limits.
8. Protect all remote-control capabilities with authentication, pairing and permissions.

### Design direction

- Cybersecurity / hacker-inspired visual language.
- Dark background with restrained neon-green accents.
- Terminal-inspired labels and status indicators.
- Compact, readable cards and charts suitable for a small phone display.
- Responsive layout with portrait and landscape support.
- Avoid heavy animations and unnecessary resource usage.

---

## 2. Functional requirements

### Module A — System Monitor

Display live system information:

- CPU utilization percentage.
- CPU frequency and logical/physical core information where available.
- RAM used, available and total.
- GPU utilization.
- GPU memory / VRAM usage.
- Disk capacity and utilization.
- Disk activity where available.
- Battery charge and power status where available.
- System uptime.
- Host connection and telemetry status.

**Hardware context:** The laptop has an NVIDIA GeForce RTX 3050 with 4 GB VRAM and 16 GB RAM (the RAM amount was described as temporary and should be verified before implementation).

### Module B — Thermal Monitor

- CPU temperature.
- GPU temperature.
- Temperature history.
- Fan speed where the laptop exposes a reliable sensor.
- Sensor availability and error state.

**Important:** Temperature readings must come from a real supported sensor source. If a sensor cannot be read, display `N/A` or `Unavailable`; never fabricate or estimate a live temperature.

Potential Windows sensor provider: LibreHardwareMonitor, subject to compatibility and permission testing.

### Module C — Network Monitor

- Current download speed.
- Current upload speed.
- Total bytes received and sent.
- Network interface information.
- Wi-Fi connection information where available.
- Laptop local IP address.
- Connection health between phone and laptop.
- Historical traffic graphs.

Show units clearly (for example, Mbps and MB/GB). Distinguish internet throughput from local LAN traffic when the data source allows it.

### Module D — Process Manager

- List running processes.
- Show process name and PID.
- Show CPU usage per process.
- Show RAM usage per process.
- Sort by CPU and memory.
- Search/filter processes.
- Identify applications/windows where possible.
- Launch an explicitly selected installed application.
- Provide window switching and basic window management.

**Safety and reliability:** Start with read-only process inspection. Any future terminate/close action must identify the target clearly, require confirmation, and avoid protected/system processes by default. Do not silently kill processes.

### Module E — Media Controller

- Play / pause.
- Previous track.
- Next track.
- Volume up/down.
- Mute/unmute.
- Display current media title, artist and application where supported.
- Control supported Windows media sessions.

Media actions must report when no compatible media session is available. Do not claim a command succeeded unless the host confirms it.

### Module F — Performance Analytics

- Live CPU graph.
- Live RAM graph.
- Live GPU graph.
- Temperature history.
- Network upload/download graphs.
- Disk activity graph where available.
- Peak usage indicators.
- Configurable refresh interval.
- Selectable history range.
- Optional local history persistence.

Keep history storage bounded and configurable so it does not grow indefinitely.

### Module G — Remote Desktop Control

- View the laptop desktop on the phone.
- Live screen streaming.
- Touch-based mouse movement.
- Left click and right click.
- Scrolling.
- Keyboard input using the phone keyboard.
- Landscape/fullscreen viewing.
- Switch active windows.
- Select a display for multi-monitor systems.
- Capture a screenshot.
- Clipboard text synchronization.

**Implementation constraints:**

- Evaluate a suitable screen-streaming approach (for example, WebRTC or another secure low-latency protocol) before selecting the implementation.
- Consider the J7 Prime's age, Android 8.1, browser compatibility, network bandwidth and decoding performance.
- Provide quality/resolution controls and a low-bandwidth mode if feasible.
- Remote input must be disabled until the user has authenticated and explicitly enabled a control session.
- Show a persistent remote-control indicator and an immediate disconnect control.

### Module H — Application and Window Control

- List open application windows.
- Switch the active window.
- Minimize and maximize windows.
- Launch approved installed applications.
- Close a selected application/window only after confirmation.
- Search installed applications.
- Shortcuts to open Task Manager, File Explorer and Windows Settings.

Avoid unrestricted command execution or arbitrary shell access from the phone.

### Module I — Windows System Controls

Potential controls:

- Lock Windows.
- Sleep.
- Restart.
- Shut down.
- Adjust system volume.
- Adjust screen brightness where supported.
- Change power profile where supported.
- Open selected Windows settings pages.
- Trigger approved system shortcuts.

**Confirmation policy:**

- Restart and shutdown always require an explicit confirmation step.
- Sleep should also require an intentional action.
- Lock can be a direct action after authentication.
- Report unsupported controls clearly.
- Never expose a generic arbitrary-command endpoint.

### Module J — File Management

- Browse explicitly approved folders.
- List files and folders.
- Display file metadata.
- Upload files from phone to laptop.
- Download files from laptop to phone.
- Show transfer progress and errors.
- Share clipboard text.

**Security constraints:**

- File access must be restricted to user-approved root folders.
- Prevent path traversal and access outside approved roots.
- Validate filenames and paths on the host.
- Apply configurable file-size limits.
- Do not expose the entire drive by default.
- Require authentication for every file operation.

### Module K — Dashboard Interface

Planned screens:

1. **Home** — system overview, host status and quick actions.
2. **Monitor** — CPU, RAM, GPU, disk and thermal readings.
3. **Remote Desktop** — screen viewing and input controls.
4. **Processes** — process list and resource usage.
5. **Network** — throughput and interface information.
6. **Analytics** — live graphs and history.
7. **Media** — playback and volume controls.
8. **Files** — restricted file browser and transfer UI.
9. **System** — approved Windows controls.
10. **Settings** — pairing, security, refresh rate, display and connection settings.

### Module L — Security and Connectivity

- Local-network device discovery or manual host address entry.
- Explicit phone/laptop pairing.
- Strong authentication.
- Session expiration and revocation.
- Permission-based capabilities.
- Encrypted transport (HTTPS/WSS) for authenticated sessions.
- Access and action logs.
- Persistent connection status.
- Manual disconnect.
- Confirmation for sensitive operations.
- No public internet exposure by default.
- No router port forwarding by default.
- No hardcoded passwords, tokens or secrets.
- Safe handling of reconnects and network changes.

**Security baseline:** Treat the phone as an untrusted client until paired. Monitoring, remote input, system actions and file access should have separately configurable permissions.

### Module M — Future enhancement: Wake-on-LAN

Investigate Wake-on-LAN as a later optional feature. It depends on laptop firmware, network adapter, power state, router/network configuration and whether wake packets can reach the laptop. Do not promise support until tested.

---

## 3. Proposed technical architecture

The following is a proposed direction, not a final technology decision. Validate compatibility before implementation.

### Host-side agent (Windows)

Responsibilities:

- Collect system telemetry.
- Read supported hardware sensors.
- Query NVIDIA GPU telemetry.
- Enumerate processes and windows.
- Integrate with Windows media sessions.
- Provide approved system-control actions.
- Stream the desktop and relay authenticated input.
- Serve restricted file operations.
- Enforce authentication, permissions and audit logging.

### Backend/API

Potential technologies:

- Python 3.10+ (verify installed version).
- FastAPI for HTTP API and WebSocket endpoints.
- `psutil` for CPU, RAM, disk, network and process information.
- NVIDIA tools such as `nvidia-smi` where available.
- LibreHardwareMonitor or another verified provider for temperature/fan sensors.
- Windows-specific APIs/libraries for media sessions, window management and system actions.
- SQLite for settings, pairing records and bounded historical telemetry, if persistence is required.

### Phone-side interface

- HTML, CSS and JavaScript.
- Chart.js or another lightweight chart library.
- WebSocket for telemetry updates.
- Secure remote-screen transport selected after a compatibility test.
- Responsive mobile-first interface.
- Optional PWA installation if supported by the Android browser.

### Communication

- HTTP API for configuration and discrete requests.
- WebSocket for telemetry and status updates.
- Separate secure channel/approach for screen streaming if required.
- Pairing and authentication before privileged operations.
- Explicit authorization checks on the host for every action.

### Architecture principle

The Windows laptop is the authority. The phone sends requests; the host validates identity, permissions and parameters before executing an allowed action. Never trust client-side checks alone.

---

## 4. Proposed project structure

Use a modular structure so that multiple developers or AI agents can work on well-defined components.

```text
nexus/
├── README.md
├── PROJECT_SPEC.md
├── ROADMAP.md
├── SECURITY.md
├── requirements.txt
├── .env.example
├── .gitignore
│
├── host/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/
│   │   │   ├── health.py
│   │   │   ├── telemetry.py
│   │   │   ├── processes.py
│   │   │   ├── media.py
│   │   │   ├── desktop.py
│   │   │   ├── system.py
│   │   │   └── files.py
│   │   ├── services/
│   │   │   ├── cpu_ram.py
│   │   │   ├── gpu.py
│   │   │   ├── sensors.py
│   │   │   ├── network.py
│   │   │   ├── processes.py
│   │   │   ├── windows.py
│   │   │   ├── media.py
│   │   │   ├── screen_stream.py
│   │   │   └── file_service.py
│   │   ├── security/
│   │   │   ├── authentication.py
│   │   │   ├── pairing.py
│   │   │   ├── permissions.py
│   │   │   └── audit.py
│   │   └── models/
│   └── tests/
│
├── phone-ui/
│   ├── index.html
│   ├── assets/
│   ├── css/
│   ├── js/
│   └── tests/
│
├── shared/
│   ├── protocol.md
│   └── schemas/
│
├── data/
│   └── .gitkeep
│
└── docs/
    ├── ARCHITECTURE.md
    ├── SETUP.md
    ├── API.md
    └── TESTING.md
```

This is the target organization. Do not create every file as empty scaffolding; add modules when their phase begins and their responsibilities are understood.

---

## 5. Development roadmap

Build incrementally. Each phase must have a testable deliverable before the next phase is considered complete.

### Phase 0 — Discovery and compatibility checks

- Confirm Windows version and Python version.
- Confirm laptop CPU/GPU model and available RAM.
- Confirm phone Android/browser capabilities.
- Verify both devices can communicate over the intended Wi-Fi.
- Test NVIDIA telemetry availability.
- Investigate temperature sensor availability.
- Evaluate screen-streaming compatibility with Android 8.1.
- Record constraints and decisions.

**Exit criteria:** A short compatibility report and approved architecture decisions.

### Phase 1 — Project foundation

- Create repository and modular structure.
- Configure Python virtual environment and dependencies.
- Add configuration management and structured logging.
- Add health endpoint.
- Establish local host-to-phone connection.
- Define API and telemetry schemas.

**Exit criteria:** Phone can open the host dashboard and see connection status.

### Phase 2 — Core telemetry

- CPU and RAM.
- Disk capacity/utilization.
- Network throughput.
- System uptime.
- NVIDIA GPU and VRAM where supported.
- Temperature and fan sensors where supported.

**Exit criteria:** Correct readings are displayed with clear unavailable/error states.

### Phase 3 — Dashboard and analytics

- Implement the hacker-themed responsive UI.
- Add metric cards.
- Add live graphs.
- Add bounded history and configurable refresh.
- Test on the J7 Prime in portrait and landscape.

**Exit criteria:** Dashboard remains readable and responsive on the target phone.

### Phase 4 — Process Manager

- Enumerate processes.
- Collect per-process CPU/RAM.
- Add sorting and search.
- Add application/window identification.
- Add approved launch and window actions with validation.

**Exit criteria:** Process information is accurate and actions are permission-checked.

### Phase 5 — Media Controller

- Discover Windows media sessions.
- Display current media metadata where available.
- Implement playback and volume controls.
- Handle unsupported/no-session cases.

**Exit criteria:** Supported media sessions can be controlled reliably.

### Phase 6 — Remote Desktop

- Select and prototype screen-streaming transport.
- Measure latency and bandwidth.
- Add screen quality controls.
- Add touchpad, click, scroll and keyboard input.
- Add display selection and screenshot support.
- Add persistent control-session indicator and disconnect.
- Test Android 8.1 compatibility.

**Exit criteria:** Authenticated phone user can view and control the desktop with acceptable performance.

### Phase 7 — Windows controls

- Implement allowlisted system actions.
- Add confirmation UX for sleep/restart/shutdown.
- Add explicit result reporting.
- Add audit events.

**Exit criteria:** Only approved actions can execute and sensitive actions require confirmation.

### Phase 8 — File and clipboard features

- Implement approved-folder configuration.
- Add safe directory listing.
- Add upload/download with size limits and progress.
- Add path validation and traversal protection.
- Add clipboard text sharing.

**Exit criteria:** Transfers stay within approved folders and pass security tests.

### Phase 9 — Security hardening

- Pairing flow.
- Authentication and session revocation.
- Encrypted transport.
- Per-module permissions.
- Rate limiting and input validation.
- Audit logging.
- Network exposure review.
- Dependency and configuration review.

**Exit criteria:** Security checklist passes; no unauthenticated privileged actions are possible.

### Phase 10 — Deployment and reliability

- Optional Windows startup integration.
- Reconnect and network-change handling.
- Error reporting and logs.
- Resource usage optimization.
- Long-duration stability tests.
- Setup and recovery documentation.

**Exit criteria:** NEXUS starts, reconnects and operates reliably on the intended devices.

### Future phase — Wake-on-LAN

Investigate only after the main system is stable. Verify hardware and network support before implementing.

---

## 6. Non-functional requirements

- **Compatibility:** Must account for Android 8.1 and an older mobile browser.
- **Performance:** Keep phone UI lightweight and avoid unnecessary polling.
- **Responsiveness:** Provide clear connection, loading, unavailable and error states.
- **Reliability:** Recover gracefully from Wi-Fi drops and host restarts.
- **Privacy:** Keep telemetry and file access local by default.
- **Security:** Authenticate and authorize all privileged actions on the host.
- **Maintainability:** Separate telemetry, UI, remote control and Windows integrations.
- **Observability:** Log errors and security-relevant actions without logging secrets.
- **Resource use:** Avoid excessive CPU, RAM, battery or network consumption.

---

## 7. Testing checklist

### Functional tests

- [ ] CPU/RAM/disk values update correctly.
- [ ] GPU/VRAM values match an independent NVIDIA tool when available.
- [ ] Temperature values come from verified sensors.
- [ ] Network rates calculate correctly over elapsed time.
- [ ] Process list handles disappearing/inaccessible processes.
- [ ] Charts update without freezing the phone.
- [ ] Media controls handle absent sessions.
- [ ] Remote screen and input work on the target phone.
- [ ] System actions require the right confirmation.
- [ ] File operations cannot escape approved folders.

### Connectivity tests

- [ ] Phone and laptop connect on trusted Wi-Fi.
- [ ] Wrong credentials are rejected.
- [ ] Disconnection is visible.
- [ ] Reconnection works after Wi-Fi interruption.
- [ ] Host restart is handled.
- [ ] Server is not accidentally exposed to public networks.

### Security tests

- [ ] Unpaired devices cannot control the laptop.
- [ ] Unauthenticated requests cannot access privileged endpoints.
- [ ] Read-only permissions cannot invoke control actions.
- [ ] Sensitive actions require confirmation.
- [ ] File path traversal attempts are rejected.
- [ ] Session revocation takes effect.
- [ ] Secrets are not committed to source control.

---

## 8. Rules for AI coding agents and contributors

1. Read this file before making project changes.
2. Do not assume a feature is implemented because it appears in this specification.
3. Inspect the current repository before editing; preserve existing working code.
4. Do not create duplicate modules or competing architectures without explaining why.
5. Work only on the explicitly requested phase or task.
6. Do not silently expand scope.
7. Do not fabricate sensor readings, hardware capabilities, test results or completion status.
8. Use typed schemas and document API messages.
9. Keep privileged Windows actions allowlisted and permission-checked on the host.
10. Never add arbitrary remote shell execution.
11. Never expose the service publicly or add router port forwarding by default.
12. Add tests for new functionality and report exactly what was tested.
13. Update documentation when an interface, dependency or setup step changes.
14. If a hardware or Android compatibility question is uncertain, run a small proof of concept before committing to an architecture.
15. Do not begin implementation until the project owner explicitly authorizes work.

### Required reporting format for each completed task

- What changed.
- Files created or modified.
- Dependencies added.
- Commands to run.
- Tests performed and their actual results.
- Known limitations.
- Next recommended task (do not start it without authorization).

---

## 9. Current project status

All items below begin as **not verified / not implemented** unless the project owner supplies evidence otherwise.

| Area | Status |
|---|---|
| Requirements baseline | Defined in this document |
| Device compatibility | Not yet verified |
| Final architecture | Proposed; requires validation |
| Project structure | Target structure proposed |
| Telemetry implementation | Not verified |
| Dashboard implementation | Not verified |
| Remote desktop | Not implemented |
| Media integration | Not implemented |
| Windows controls | Not implemented |
| File management | Not implemented |
| Security hardening | Not implemented |
| Deployment | Not implemented |

A previous starter prototype may exist separately. Inspect and validate it before reusing it; do not assume it satisfies this specification.

---

## 10. Decisions to confirm before implementation

- Exact Windows version.
- Exact laptop CPU model and GPU driver availability.
- Actual installed RAM amount.
- Python version.
- Whether both devices will always be on the same private Wi-Fi.
- Preferred screen-streaming approach after Android compatibility testing.
- Whether NEXUS should support access only on the home LAN or later support secure remote access.
- Which folders, if any, the user wants to share with the phone.
- Whether the user wants an installable PWA or browser-only dashboard.

**End goal:** A secure, low-overhead, mobile-friendly control center that lets the user monitor and manage their Windows laptop from the Galaxy J7 Prime.
