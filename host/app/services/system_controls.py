"""Allowlisted Windows system controls with strict confirmation and capability checks."""

from __future__ import annotations

import ctypes
import re
import subprocess
from typing import Any, Callable, Dict, List, Optional, Tuple

from host.app.models.schemas import SystemCapabilitiesResponse
from host.app.services.media import MediaService

ALLOWED_SETTINGS_PAGES: Dict[str, str] = {
    "display": "ms-settings:display",
    "wifi": "ms-settings:network-wifi",
    "sound": "ms-settings:sound",
    "power": "ms-settings:powersleep",
    "bluetooth": "ms-settings:bluetooth",
    "update": "ms-settings:windowsupdate",
    "privacy": "ms-settings:privacy",
}

GUID_RE = re.compile(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\s+\(([^)]+)\)(\s+\*)?")


class SystemControlService:
    """Executes strictly allowlisted Windows system actions."""

    def __init__(
        self,
        media_service: MediaService,
        lock_fn: Optional[Callable[[], bool]] = None,
        run_cmd_fn: Optional[Callable[[List[str]], subprocess.CompletedProcess]] = None,
        startfile_fn: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.media_service = media_service
        self._lock_fn = lock_fn or (lambda: bool(ctypes.windll.user32.LockWorkStation()))
        self._run_cmd = run_cmd_fn or self._default_run_cmd
        self._startfile = startfile_fn or self._default_startfile

    @staticmethod
    def _default_run_cmd(cmd: List[str]) -> subprocess.CompletedProcess:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    @staticmethod
    def _default_startfile(uri: str) -> None:
        import os
        os.startfile(uri)  # noqa: S606 - strictly allowlisted ms-settings URI

    def get_brightness(self) -> Tuple[bool, Optional[int]]:
        ps = "(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction Stop | Select-Object -First 1).CurrentBrightness"
        proc = self._run_cmd(["powershell", "-NoProfile", "-Command", ps])
        if proc.returncode == 0 and proc.stdout.strip().isdigit():
            return True, int(proc.stdout.strip())
        return False, None

    def list_power_plans(self) -> List[Dict[str, Any]]:
        proc = self._run_cmd(["powercfg", "/list"])
        if proc.returncode != 0:
            return []
        plans: List[Dict[str, Any]] = []
        for line in proc.stdout.splitlines():
            m = GUID_RE.search(line)
            if m:
                plans.append(
                    {
                        "guid": m.group(1),
                        "name": m.group(2).strip(),
                        "active": bool(m.group(3)),
                    }
                )
        return plans

    async def get_capabilities(self) -> SystemCapabilitiesResponse:
        b_ok, b_val = self.get_brightness()
        plans = self.list_power_plans()
        media_status = await self.media_service.get_status()
        return SystemCapabilitiesResponse(
            brightness_supported=b_ok,
            brightness_percent=b_val,
            power_plans=plans,
            volume_percent=media_status.volume_percent,
            muted=media_status.muted,
            settings_pages=sorted(ALLOWED_SETTINGS_PAGES.keys()),
        )

    async def execute_action(self, action: str, confirm: bool = False, value: Any = None) -> Tuple[bool, str]:
        if action in {"volume_up", "volume_down", "volume_set"}:
            return await self.media_service.perform_action(action, volume_percent=int(value) if value is not None else None)
        if action == "volume_mute":
            return await self.media_service.perform_action("toggle_mute")

        if action == "lock":
            ok = self._lock_fn()
            return (True, "Windows session locked.") if ok else (False, "Failed to lock Windows session.")

        if action in {"sleep", "restart", "shutdown"} and not confirm:
            return False, f"Explicit confirmation (confirm=true) is required for '{action}'."

        if action == "sleep":
            proc = self._run_cmd(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
            return (proc.returncode == 0), "Sleep requested." if proc.returncode == 0 else f"Sleep failed: {proc.stderr.strip()}"

        if action == "restart":
            proc = self._run_cmd(["shutdown", "/r", "/t", "5"])
            return (proc.returncode == 0), "Windows restart scheduled (5s)." if proc.returncode == 0 else f"Restart failed: {proc.stderr.strip()}"

        if action == "shutdown":
            proc = self._run_cmd(["shutdown", "/s", "/t", "5"])
            return (proc.returncode == 0), "Windows shutdown scheduled (5s)." if proc.returncode == 0 else f"Shutdown failed: {proc.stderr.strip()}"

        if action == "brightness_set":
            try:
                pct = max(0, min(100, int(value)))
            except (TypeError, ValueError):
                return False, "Brightness value must be an integer between 0 and 100."
            ps = f"(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods -ErrorAction Stop | Select-Object -First 1) | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=1; Brightness={pct}}}"
            proc = self._run_cmd(["powershell", "-NoProfile", "-Command", ps])
            if proc.returncode == 0:
                return True, f"Screen brightness set to {pct}%."
            return False, "Screen brightness adjustment is unsupported on the current display."

        if action == "power_plan_set":
            guid = str(value or "").strip()
            plans = self.list_power_plans()
            valid_guids = {p["guid"].lower() for p in plans}
            if guid.lower() not in valid_guids:
                return False, "Invalid or unknown power plan GUID."
            proc = self._run_cmd(["powercfg", "/setactive", guid])
            return (proc.returncode == 0), f"Activated power plan {guid}." if proc.returncode == 0 else f"Failed to switch power plan: {proc.stderr.strip()}"

        if action == "open_settings":
            page = str(value or "").strip().lower()
            uri = ALLOWED_SETTINGS_PAGES.get(page)
            if not uri:
                return False, f"Settings page '{page}' is not in the allowlist."
            try:
                self._startfile(uri)
                return True, f"Opened Windows Settings ({page})."
            except OSError as exc:
                return False, f"Failed to open Windows Settings: {exc}"

        return False, f"Unsupported system action: {action}"
