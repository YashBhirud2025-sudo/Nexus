"""Hardware sensor service (GPU temperature, ACPI thermal zone, honest N/A fallbacks)."""

from __future__ import annotations

import csv
import io
import shutil
import subprocess
import threading
import time
from typing import List, Optional

from host.app.models.schemas import GpuMetrics, SensorReading, SensorsSnapshot


class SensorService:
    """Collects verified temperature and fan sensor readings; never fabricates values."""

    def __init__(self, acpi_cache_ttl: float = 5.0) -> None:
        self._lock = threading.Lock()
        self._acpi_cache_ttl = acpi_cache_ttl
        self._last_acpi_ts = -acpi_cache_ttl
        self._cached_acpi_c: Optional[float] = None
        self._cached_acpi_note: Optional[str] = None
        self._typeperf_path = shutil.which("typeperf")

    def _read_acpi_thermal_zone_c(self) -> tuple[Optional[float], Optional[str]]:
        now = time.monotonic()
        with self._lock:
            if (now - self._last_acpi_ts) < self._acpi_cache_ttl:
                return self._cached_acpi_c, self._cached_acpi_note

        temp_c: Optional[float] = None
        note: Optional[str] = None

        if not self._typeperf_path:
            note = "typeperf unavailable"
        else:
            try:
                proc = subprocess.run(
                    [self._typeperf_path, r"\Thermal Zone Information(*)\Temperature", "-sc", "1"],
                    capture_output=True,
                    text=True,
                    timeout=3.0,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if proc.returncode == 0 and proc.stdout:
                    rows = list(csv.reader(io.StringIO(proc.stdout)))
                    data_rows = [r for r in rows if len(r) >= 2 and r[0] and r[0] != "(PDH-CSV 4.0)"]
                    for row in reversed(data_rows):
                        for cell in row[1:]:
                            try:
                                kelvin = float(cell)
                            except ValueError:
                                continue
                            if 150.0 <= kelvin <= 450.0:
                                temp_c = round(kelvin - 273.15, 1)
                                break
                        if temp_c is not None:
                            break
                if temp_c is None:
                    note = "ACPI thermal counter returned no valid Kelvin sample"
            except (OSError, subprocess.SubprocessError) as exc:
                note = f"ACPI thermal read error: {exc}"

        with self._lock:
            self._last_acpi_ts = now
            self._cached_acpi_c = temp_c
            self._cached_acpi_note = note
        return temp_c, note

    def get_snapshot(self, gpu_metrics: GpuMetrics) -> SensorsSnapshot:
        readings: List[SensorReading] = []

        # 1. Verified GPU Temperature from nvidia-smi
        gpu_temp = gpu_metrics.temperature_c if gpu_metrics.available else None
        readings.append(
            SensorReading(
                id="gpu_core_temp",
                label="NVIDIA GPU Core",
                category="gpu",
                unit="C",
                value=gpu_temp,
                available=gpu_temp is not None,
                source="nvidia-smi",
                status_note=None if gpu_temp is not None else (gpu_metrics.status_note or "Unavailable"),
            )
        )

        # 2. Verified Windows ACPI Thermal Zone (system board/zone, not per-core CPU)
        acpi_temp, acpi_note = self._read_acpi_thermal_zone_c()
        readings.append(
            SensorReading(
                id="acpi_thermal_zone",
                label="ACPI Thermal Zone",
                category="acpi",
                unit="C",
                value=acpi_temp,
                available=acpi_temp is not None,
                source="Windows PDH (Thermal Zone Information)",
                status_note=acpi_note,
            )
        )

        # 3. CPU Package Temp (requires elevated/LibreHardwareMonitor provider if not exposed)
        readings.append(
            SensorReading(
                id="cpu_package_temp",
                label="CPU Package",
                category="cpu",
                unit="C",
                value=None,
                available=False,
                source="LibreHardwareMonitor (not active)",
                status_note="Unavailable without elevated hardware sensor provider",
            )
        )

        # 4. Fan Speed (EC/hardware sensor not exposed in standard user-mode Windows)
        fan_rpm: Optional[float] = None
        readings.append(
            SensorReading(
                id="system_fan_rpm",
                label="Chassis / CPU Fan",
                category="fan",
                unit="RPM",
                value=fan_rpm,
                available=False,
                source="EC / Hardware Sensor",
                status_note="Unavailable (not exposed by Windows/driver without LHM)",
            )
        )

        return SensorsSnapshot(
            cpu_temp_c=None,
            gpu_temp_c=gpu_temp,
            acpi_temp_c=acpi_temp,
            fan_rpm=fan_rpm,
            readings=readings,
        )
