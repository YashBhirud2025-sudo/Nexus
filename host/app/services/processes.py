"""Process inspection and safe termination guardrails."""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Tuple

import psutil

from host.app.models.schemas import ProcessInfo

PROTECTED_PROCESS_NAMES = frozenset(
    {
        "system",
        "system idle process",
        "registry",
        "smss.exe",
        "csrss.exe",
        "wininit.exe",
        "services.exe",
        "lsass.exe",
        "svchost.exe",
        "winlogon.exe",
        "fontdrvhost.exe",
        "dwm.exe",
        "memory compression",
        "ntoskrnl.exe",
        "audiodg.exe",
        "sihost.exe",
        "explorer.exe",
    }
)


class ProcessService:
    """Enumerates Windows processes safely and protects critical OS processes."""

    def __init__(self) -> None:
        self._own_pid = os.getpid()

    def is_protected(self, pid: int, name: str) -> bool:
        if pid <= 4 or pid == self._own_pid:
            return True
        return name.strip().lower() in PROTECTED_PROCESS_NAMES

    def list_processes(
        self,
        *,
        search: str = "",
        sort_by: str = "cpu",
        limit: int = 80,
        window_titles_by_pid: Optional[Dict[int, List[str]]] = None,
    ) -> List[ProcessInfo]:
        query = search.strip().lower()
        logical_cpus = psutil.cpu_count(logical=True) or 1
        titles_map = window_titles_by_pid or {}
        items: List[ProcessInfo] = []

        for proc in psutil.process_iter(["pid", "name", "status", "cpu_percent", "memory_info", "memory_percent", "username"]):
            try:
                info = proc.info
                pid = int(info["pid"])
                name = str(info.get("name") or f"pid-{pid}")
                if query and query not in name.lower() and query != str(pid):
                    continue
                mem_info = info.get("memory_info")
                mem_mb = round((mem_info.rss / (1024 * 1024)) if mem_info else 0.0, 1)
                raw_cpu = float(info.get("cpu_percent") or 0.0)
                norm_cpu = round(min(100.0, raw_cpu / logical_cpus), 1)
                mem_pct = round(float(info.get("memory_percent") or 0.0), 1)
                win_titles = titles_map.get(pid, [])
                items.append(
                    ProcessInfo(
                        pid=pid,
                        name=name,
                        status=str(info.get("status") or "unknown"),
                        cpu_percent=norm_cpu,
                        memory_mb=mem_mb,
                        memory_percent=mem_pct,
                        username=info.get("username"),
                        protected=self.is_protected(pid, name),
                        has_window=bool(win_titles),
                        window_titles=win_titles,
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        if sort_by == "memory":
            items.sort(key=lambda p: (p.memory_mb, p.cpu_percent), reverse=True)
        elif sort_by == "name":
            items.sort(key=lambda p: p.name.lower())
        elif sort_by == "pid":
            items.sort(key=lambda p: p.pid)
        else:
            items.sort(key=lambda p: (p.cpu_percent, p.memory_mb), reverse=True)

        return items[: max(1, min(limit, 300))]

    def terminate_process(self, pid: int, confirm: bool) -> Tuple[bool, str]:
        if not confirm:
            return False, "Explicit confirmation is required to terminate a process."
        try:
            proc = psutil.Process(pid)
            name = proc.name()
        except psutil.NoSuchProcess:
            return False, f"Process PID {pid} no longer exists."
        except psutil.AccessDenied:
            return False, f"Access denied inspecting process PID {pid}."

        if self.is_protected(pid, name):
            return False, f"Refused: '{name}' (PID {pid}) is a protected system or host process."

        try:
            proc.terminate()
            proc.wait(timeout=3.0)
            return True, f"Terminated '{name}' (PID {pid})."
        except psutil.TimeoutExpired:
            return False, f"Process '{name}' (PID {pid}) did not exit gracefully within 3s."
        except psutil.AccessDenied:
            return False, f"Access denied terminating '{name}' (PID {pid})."
        except psutil.NoSuchProcess:
            return True, f"Process '{name}' (PID {pid}) already exited."
