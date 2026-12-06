"""Bounded telemetry history ring buffer and optional SQLite persistence."""

from __future__ import annotations

import threading
from collections import deque
from typing import Deque, Dict, List, Optional

from host.app.models.schemas import TelemetryHistoryPoint, TelemetryHistoryResponse, TelemetrySnapshot
from host.app.security.database import Database


class TelemetryHistoryService:
    """Stores bounded recent telemetry history in memory and SQLite."""

    def __init__(
        self,
        db: Database,
        max_memory_points: int = 600,
        max_db_rows: int = 5000,
        persist: bool = True,
    ) -> None:
        self.db = db
        self.max_memory_points = max_memory_points
        self.max_db_rows = max_db_rows
        self.persist = persist
        self._lock = threading.Lock()
        self._points: Deque[TelemetryHistoryPoint] = deque(maxlen=max_memory_points)
        self._insert_counter = 0
        if self.persist:
            self._load_recent()

    def _load_recent(self) -> None:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT timestamp, cpu_percent, ram_percent, gpu_percent, gpu_temp_c, acpi_temp_c,
                       download_mbps, upload_mbps, disk_read_bps, disk_write_bps
                FROM telemetry_history
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (self.max_memory_points,),
            ).fetchall()
        for row in reversed(rows):
            self._points.append(
                TelemetryHistoryPoint(
                    timestamp=float(row["timestamp"]),
                    cpu_percent=float(row["cpu_percent"]),
                    ram_percent=float(row["ram_percent"]),
                    gpu_percent=float(row["gpu_percent"]) if row["gpu_percent"] is not None else None,
                    gpu_temp_c=float(row["gpu_temp_c"]) if row["gpu_temp_c"] is not None else None,
                    acpi_temp_c=float(row["acpi_temp_c"]) if row["acpi_temp_c"] is not None else None,
                    download_mbps=float(row["download_mbps"]),
                    upload_mbps=float(row["upload_mbps"]),
                    disk_read_bps=float(row["disk_read_bps"]),
                    disk_write_bps=float(row["disk_write_bps"]),
                )
            )

    def record(self, snapshot: TelemetrySnapshot) -> TelemetryHistoryPoint:
        point = TelemetryHistoryPoint(
            timestamp=snapshot.timestamp,
            cpu_percent=snapshot.cpu.utilization_percent,
            ram_percent=snapshot.ram.percent,
            gpu_percent=snapshot.gpu.utilization_percent,
            gpu_temp_c=snapshot.sensors.gpu_temp_c,
            acpi_temp_c=snapshot.sensors.acpi_temp_c,
            download_mbps=snapshot.network.download_mbps,
            upload_mbps=snapshot.network.upload_mbps,
            disk_read_bps=snapshot.disk_io.read_bytes_per_sec,
            disk_write_bps=snapshot.disk_io.write_bytes_per_sec,
        )
        with self._lock:
            self._points.append(point)
            self._insert_counter += 1
            should_prune = (self._insert_counter % 50) == 0

        if self.persist:
            with self.db.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO telemetry_history (
                        timestamp, cpu_percent, ram_percent, gpu_percent, gpu_temp_c, acpi_temp_c,
                        download_mbps, upload_mbps, disk_read_bps, disk_write_bps
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        point.timestamp,
                        point.cpu_percent,
                        point.ram_percent,
                        point.gpu_percent,
                        point.gpu_temp_c,
                        point.acpi_temp_c,
                        point.download_mbps,
                        point.upload_mbps,
                        point.disk_read_bps,
                        point.disk_write_bps,
                    ),
                )
                if should_prune:
                    conn.execute(
                        """
                        DELETE FROM telemetry_history
                        WHERE id NOT IN (
                            SELECT id FROM telemetry_history ORDER BY id DESC LIMIT ?
                        )
                        """,
                        (self.max_db_rows,),
                    )
        return point

    def query(self, range_seconds: int = 300) -> TelemetryHistoryResponse:
        cutoff = 0.0
        with self._lock:
            pts = list(self._points)
        if pts and range_seconds > 0:
            cutoff = pts[-1].timestamp - range_seconds
        filtered = [p for p in pts if p.timestamp >= cutoff] if cutoff > 0 else pts

        def _max(vals: List[Optional[float]]) -> Optional[float]:
            clean = [v for v in vals if v is not None]
            return round(max(clean), 2) if clean else None

        peaks: Dict[str, Optional[float]] = {
            "cpu_percent": _max([p.cpu_percent for p in filtered]),
            "ram_percent": _max([p.ram_percent for p in filtered]),
            "gpu_percent": _max([p.gpu_percent for p in filtered]),
            "gpu_temp_c": _max([p.gpu_temp_c for p in filtered]),
            "acpi_temp_c": _max([p.acpi_temp_c for p in filtered]),
            "download_mbps": _max([p.download_mbps for p in filtered]),
            "upload_mbps": _max([p.upload_mbps for p in filtered]),
        }
        return TelemetryHistoryResponse(
            range_seconds=range_seconds,
            point_count=len(filtered),
            peaks=peaks,
            points=filtered,
        )
