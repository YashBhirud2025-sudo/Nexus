"""Windows enumeration, switching, management, and allowlisted app launcher."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import subprocess
from typing import Dict, List, Tuple

import psutil

from host.app.models.schemas import WindowInfo

user32 = ctypes.windll.user32

SW_RESTORE = 9
SW_MINIMIZE = 6
SW_MAXIMIZE = 3
WM_CLOSE = 0x0010


class WindowService:
    """Manages open Windows desktop windows and allowlisted application launching."""

    def __init__(self, approved_apps: Dict[str, str]) -> None:
        self.approved_apps = approved_apps

    def list_windows(self) -> List[WindowInfo]:
        foreground = user32.GetForegroundWindow()
        windows: List[WindowInfo] = []
        pid_name_cache: Dict[int, str] = {}

        EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def callback(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title or title in {"Program Manager", "Windows Input Experience"}:
                return True

            pid = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pid_int = int(pid.value)
            if pid_int not in pid_name_cache:
                try:
                    pid_name_cache[pid_int] = psutil.Process(pid_int).name()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pid_name_cache[pid_int] = f"pid-{pid_int}"

            is_minimized = bool(user32.IsIconic(hwnd))
            windows.append(
                WindowInfo(
                    hwnd=int(hwnd),
                    title=title,
                    pid=pid_int,
                    process_name=pid_name_cache[pid_int],
                    is_active=(int(hwnd) == int(foreground)),
                    is_minimized=is_minimized,
                )
            )
            return True

        user32.EnumWindows(EnumWindowsProc(callback), 0)
        return windows

    def window_titles_by_pid(self) -> Dict[int, List[str]]:
        mapping: Dict[int, List[str]] = {}
        for win in self.list_windows():
            mapping.setdefault(win.pid, []).append(win.title)
        return mapping

    def perform_action(self, hwnd: int, action: str, confirm: bool = False) -> Tuple[bool, str]:
        if not user32.IsWindow(hwnd):
            return False, f"Window handle {hwnd} is no longer valid."

        if action == "focus":
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, SW_RESTORE)
            # AttachThreadInput workaround helps SetForegroundWindow succeed reliably.
            fg = user32.GetForegroundWindow()
            cur_tid = ctypes.windll.kernel32.GetCurrentThreadId()
            fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
            if fg_tid and fg_tid != cur_tid:
                user32.AttachThreadInput(cur_tid, fg_tid, True)
            res = user32.SetForegroundWindow(hwnd)
            if fg_tid and fg_tid != cur_tid:
                user32.AttachThreadInput(cur_tid, fg_tid, False)
            return bool(res), "Window focused." if res else "Windows prevented focus steal; window restored."

        if action == "minimize":
            user32.ShowWindow(hwnd, SW_MINIMIZE)
            return True, "Window minimized."
        if action == "maximize":
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
            return True, "Window maximized."
        if action == "restore":
            user32.ShowWindow(hwnd, SW_RESTORE)
            return True, "Window restored."
        if action == "close":
            if not confirm:
                return False, "Explicit confirmation is required to close a window."
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            return True, "Close request sent to window."
        return False, f"Unsupported window action: {action}"

    def list_approved_apps(self, search: str = "") -> List[Dict[str, str]]:
        query = search.strip().lower()
        apps = []
        for key, target in sorted(self.approved_apps.items()):
            if query and query not in key.lower() and query not in target.lower():
                continue
            apps.append({"key": key, "target": target})
        return apps

    def launch_approved_app(self, app_key: str) -> Tuple[bool, str]:
        key = app_key.strip().lower()
        target = self.approved_apps.get(key)
        if not target:
            return False, f"Application '{app_key}' is not in the approved allowlist."
        try:
            if target.startswith("ms-settings:"):
                os.startfile(target)  # noqa: S606 - strictly allowlisted URI
            else:
                subprocess.Popen([target], close_fds=True)  # noqa: S603 - strictly allowlisted executable
            return True, f"Launched approved application '{key}'."
        except OSError as exc:
            return False, f"Failed to launch '{key}': {exc}"
