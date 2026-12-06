# NEXUS Testing Guide

## Automated Host Tests
Run the full Python test suite:
```powershell
.\.venv\Scripts\pytest.exe host/tests -v
```

## Mobile UI Syntax & Smoke Check
Verify Android 8.1 ES6 syntax safety (no optional chaining `?.` or nullish coalescing `??`) and asset presence using Node.js:
```powershell
node phone-ui/tests/ui_smoke.test.mjs
```

## On-Device Verification Checklist (Galaxy J7 Prime)
1. Start host server with `.\scripts\start_nexus.ps1`.
2. Open `http://<laptop-ip>:8443/` on the Galaxy J7 Prime.
3. Pair using the 6-digit PIN shown on the laptop terminal.
4. Verify live WebSocket updates in portrait and landscape orientations.
5. Verify Trackpad mouse movement, click, scroll, keyboard input, and immediate **DISCONNECT** banner button.
6. Verify process list, media controls, file upload/download within `data/shared`, and session revocation.
