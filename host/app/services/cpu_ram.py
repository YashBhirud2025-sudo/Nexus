"""CPU, RAM, disk, battery, and uptime telemetry service."""

from __future__ import annotations

import threading
import time
from typing import List, Optional, Tuple

import psutil

from host.app.models.schemas import (
    BatteryMetrics,
    CpuMetrics,
    DiskIoMetrics,
    DiskPartitionMetric,
    RamMetrics,
)


class SystemTelemetryService:
    """Collects CPU, RAM, disk, battery, and uptime metrics via psutil."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_disk_io = psutil.disk_io_counters()
        self._last_disk_ts = time.monotonic()
        # Prime psutil cpu_percent non-blocking baseline.
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

    def get_cpu(self) -> CpuMetrics:
        total = float(psutil.cpu_percent(interval=None))
        per_core = [float(v) for v in psutil.cpu_percent(interval=None, percpu=True)]
        freq = psutil.cpu_freq()
        return CpuMetrics(
            utilization_percent=round(total, 1),
            per_core_percent=[round(v, 1) for v in per_core],
            frequency_mhz=round(float(freq.current), 1) if freq and freq.current else None,
            frequency_max_mhz=round(float(freq.max), 1) if freq and freq.max else None,
            physical_cores=psutil.cpu_count(logical=False),
            logical_cores=psutil.cpu_count(logical=True) or len(per_core) or 1,
        )

    def get_ram(self) -> RamMetrics:
        mem = psutil.virtual_memory()
        return RamMetrics(
            total_bytes=int(mem.total),
            used_bytes=int(mem.used),
            available_bytes=int(mem.available),
            percent=round(float(mem.percent), 1),
        )

    def get_disks(self) -> List[DiskPartitionMetric]:
        items: List[DiskPartitionMetric] = []
        for part in psutil.disk_partitions(all=False):
            if "cdrom" in part.opts.lower():
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except (PermissionError, OSError):
                continue
            items.append(
                DiskPartitionMetric(
                    device=part.device,
                    mountpoint=part.mountpoint,
                    fstype=part.fstype or "unknown",
                    total_bytes=int(usage.total),
                    used_bytes=int(usage.used),
                    free_bytes=int(usage.free),
                    percent=round(float(usage.percent), 1),
                )
            )
        return items

    def get_disk_io(self) -> DiskIoMetrics:
        with self._lock:
            now = time.monotonic()
            current = psutil.disk_io_counters()
            if not current:
                return DiskIoMetrics()
            elapsed = max(0.05, now - self._last_disk_ts)
            if self._last_disk_io:
                read_bps = max(0.0, (current.read_bytes - self._last_disk_io.read_bytes) / elapsed)
                write_bps = max(0.0, (current.write_bytes - self._last_disk_io.write_bytes) / elapsed)
            else:
                read_bps = 0.0
                write_bps = 0.0
            self._last_disk_io = current
            self._last_disk_ts = now
            return DiskIoMetrics(
                read_bytes_per_sec=round(read_bps, 1),
                write_bytes_per_sec=round(write_bps, 1),
                read_count_total=int(current.read_count),
                write_count_total=int(current.write_count),
            )

    def get_battery(self) -> BatteryMetrics:
        bat = psutil.sensors_battery()
        if bat is None:
            return BatteryMetrics(available=False, status_label="Unavailable")
        plugged = bool(bat.power_plugged) if bat.power_plugged is not None else None
        secs = int(bat.secsleft) if bat.secsleft not in (-1, -2, psutil.POWER_TIME_UNKNOWN, psutil.POWER_TIME_UNLIMITED) else None
        if plugged is True:
            status = "Charging / AC" if bat.percent < 100 else "Full (AC)"
        elif plugged is False:
            status = "On Battery"
        else:
            status = "Unknown"
        return BatteryMetrics(
            available=True,
            percent=round(float(bat.percent), 1),
            power_plugged=plugged,
            secs_left=secs,
            status_label=status,
        )

    def get_uptime_seconds(self) -> float:
        return round(max(0.0, time.time() - psutil.boot_time()), 1)
