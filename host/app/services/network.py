"""Network throughput and interface monitoring service."""

from __future__ import annotations

import ipaddress
import socket
import threading
import time
from typing import Dict, List, Optional

import psutil

from host.app.models.schemas import NetworkInterfaceMetric, NetworkSnapshot


def _is_usable_lan_ipv4(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return addr.version == 4 and not addr.is_loopback and not addr.is_link_local


class NetworkTelemetryService:
    """Computes network download/upload speeds over elapsed time."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_per_nic = psutil.net_io_counters(pernic=True)
        self._last_ts = time.monotonic()

    def get_local_ips(self) -> List[str]:
        ips: List[str] = []
        for addrs in psutil.net_if_addrs().values():
            for addr in addrs:
                if addr.family == socket.AF_INET and _is_usable_lan_ipv4(addr.address):
                    ips.append(addr.address)
        return sorted(set(ips))

    def get_snapshot(self) -> NetworkSnapshot:
        with self._lock:
            now = time.monotonic()
            elapsed = max(0.05, now - self._last_ts)
            per_nic_io = psutil.net_io_counters(pernic=True)
            if_addrs = psutil.net_if_addrs()
            if_stats = psutil.net_if_stats()

            interfaces: List[NetworkInterfaceMetric] = []
            total_dl_bps = 0.0
            total_ul_bps = 0.0
            total_recv = 0
            total_sent = 0
            lan_dl_bps = 0.0
            lan_ul_bps = 0.0
            primary_ip: Optional[str] = None
            active_iface: Optional[str] = None
            best_score = -1.0

            for name, stats in if_stats.items():
                addrs = if_addrs.get(name, [])
                ipv4s = [a.address for a in addrs if a.family == socket.AF_INET]
                is_loopback = "loopback" in name.lower() or any(ip.startswith("127.") for ip in ipv4s)
                is_wifi = "wi-fi" in name.lower() or "wlan" in name.lower() or "wireless" in name.lower()
                io = per_nic_io.get(name)
                prev_io = self._last_per_nic.get(name)

                dl_bps = 0.0
                ul_bps = 0.0
                bytes_recv = int(io.bytes_recv) if io else 0
                bytes_sent = int(io.bytes_sent) if io else 0
                if io and prev_io:
                    dl_bps = max(0.0, (io.bytes_recv - prev_io.bytes_recv) / elapsed)
                    ul_bps = max(0.0, (io.bytes_sent - prev_io.bytes_sent) / elapsed)

                if not is_loopback:
                    total_dl_bps += dl_bps
                    total_ul_bps += ul_bps
                    total_recv += bytes_recv
                    total_sent += bytes_sent
                    if any(_is_usable_lan_ipv4(ip) for ip in ipv4s) and stats.isup:
                        lan_dl_bps += dl_bps
                        lan_ul_bps += ul_bps
                        score = (2.0 if is_wifi else 1.0) + (dl_bps + ul_bps) / 1_000_000.0
                        if score > best_score:
                            best_score = score
                            active_iface = name
                            usable = [ip for ip in ipv4s if _is_usable_lan_ipv4(ip)]
                            primary_ip = usable[0] if usable else None

                interfaces.append(
                    NetworkInterfaceMetric(
                        name=name,
                        ipv4=ipv4s,
                        is_up=bool(stats.isup),
                        speed_mbps=int(stats.speed) if stats.speed and stats.speed > 0 else None,
                        is_wifi=is_wifi,
                        is_loopback=is_loopback,
                        bytes_sent=bytes_sent,
                        bytes_recv=bytes_recv,
                        upload_bps=round(ul_bps, 1),
                        download_bps=round(dl_bps, 1),
                        upload_mbps=round((ul_bps * 8.0) / 1_000_000.0, 3),
                        download_mbps=round((dl_bps * 8.0) / 1_000_000.0, 3),
                    )
                )

            self._last_per_nic = per_nic_io
            self._last_ts = now

            return NetworkSnapshot(
                download_bps=round(total_dl_bps, 1),
                upload_bps=round(total_ul_bps, 1),
                download_mbps=round((total_dl_bps * 8.0) / 1_000_000.0, 3),
                upload_mbps=round((total_ul_bps * 8.0) / 1_000_000.0, 3),
                total_bytes_recv=total_recv,
                total_bytes_sent=total_sent,
                lan_download_mbps=round((lan_dl_bps * 8.0) / 1_000_000.0, 3),
                lan_upload_mbps=round((lan_ul_bps * 8.0) / 1_000_000.0, 3),
                primary_local_ip=primary_ip,
                active_interface=active_iface,
                wifi_note="WLAN SSID metadata requires Windows Location Services + elevation; interface rates active",
                interfaces=interfaces,
            )
