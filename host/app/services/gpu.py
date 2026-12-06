"""NVIDIA GPU telemetry service using nvidia-smi."""

from __future__ import annotations

import shutil
import subprocess
from typing import Optional

from host.app.models.schemas import GpuMetrics


def _parse_optional_float(raw: str) -> Optional[float]:
    cleaned = raw.strip()
    if not cleaned or cleaned in {"[N/A]", "N/A", "[Not Supported]", "Not Supported"}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


class GpuTelemetryService:
    """Queries NVIDIA GPU metrics via nvidia-smi without fabricating values."""

    def __init__(self) -> None:
        self._nvidia_smi_path = shutil.which("nvidia-smi")

    def get_gpu_metrics(self) -> GpuMetrics:
        if not self._nvidia_smi_path:
            return GpuMetrics(available=False, status_note="nvidia-smi not found")

        cmd = [
            self._nvidia_smi_path,
            "--query-gpu=name,driver_version,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu,power.draw,fan.speed",
            "--format=csv,noheader,nounits",
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=2.5,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return GpuMetrics(available=False, status_note=f"nvidia-smi error: {exc}")

        if proc.returncode != 0 or not proc.stdout.strip():
            err = (proc.stderr or "No GPU data returned").strip()
            return GpuMetrics(available=False, status_note=err[:160])

        first_line = proc.stdout.strip().splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        if len(parts) < 9:
            return GpuMetrics(available=False, status_note="Unexpected nvidia-smi output format")

        name = parts[0] or None
        driver = parts[1] or None
        vram_total = _parse_optional_float(parts[2])
        vram_used = _parse_optional_float(parts[3])
        vram_free = _parse_optional_float(parts[4])
        util = _parse_optional_float(parts[5])
        temp = _parse_optional_float(parts[6])
        power = _parse_optional_float(parts[7])
        fan = _parse_optional_float(parts[8])

        vram_pct = None
        if vram_total and vram_total > 0 and vram_used is not None:
            vram_pct = round((vram_used / vram_total) * 100.0, 1)

        return GpuMetrics(
            available=True,
            name=name,
            driver_version=driver,
            utilization_percent=round(util, 1) if util is not None else None,
            vram_total_mb=round(vram_total, 1) if vram_total is not None else None,
            vram_used_mb=round(vram_used, 1) if vram_used is not None else None,
            vram_free_mb=round(vram_free, 1) if vram_free is not None else None,
            vram_percent=vram_pct,
            temperature_c=round(temp, 1) if temp is not None else None,
            power_draw_w=round(power, 2) if power is not None else None,
            fan_speed_percent=round(fan, 1) if fan is not None else None,
            status_note=None if fan is not None else "GPU fan speed not exposed by driver",
        )
