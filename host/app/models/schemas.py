"""Typed Pydantic schemas for NEXUS API and WebSocket payloads."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"] = "ok"
    app: str = "NEXUS"
    version: str
    hostname: str
    os: str
    python_version: str
    uptime_seconds: float
    local_ips: List[str]
    tls_enabled: bool
    remote_input_session_active: bool
    paired_devices_count: int


# --- Phase 2: Telemetry, GPU, Sensors, Network ---


class CpuMetrics(BaseModel):
    utilization_percent: float
    per_core_percent: List[float] = Field(default_factory=list)
    frequency_mhz: Optional[float] = None
    frequency_max_mhz: Optional[float] = None
    physical_cores: Optional[int] = None
    logical_cores: int


class RamMetrics(BaseModel):
    total_bytes: int
    used_bytes: int
    available_bytes: int
    percent: float


class DiskPartitionMetric(BaseModel):
    device: str
    mountpoint: str
    fstype: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float


class DiskIoMetrics(BaseModel):
    read_bytes_per_sec: float = 0.0
    write_bytes_per_sec: float = 0.0
    read_count_total: int = 0
    write_count_total: int = 0


class BatteryMetrics(BaseModel):
    available: bool
    percent: Optional[float] = None
    power_plugged: Optional[bool] = None
    secs_left: Optional[int] = None
    status_label: str = "Unavailable"


class GpuMetrics(BaseModel):
    available: bool
    name: Optional[str] = None
    driver_version: Optional[str] = None
    utilization_percent: Optional[float] = None
    vram_total_mb: Optional[float] = None
    vram_used_mb: Optional[float] = None
    vram_free_mb: Optional[float] = None
    vram_percent: Optional[float] = None
    temperature_c: Optional[float] = None
    power_draw_w: Optional[float] = None
    fan_speed_percent: Optional[float] = None
    status_note: Optional[str] = None


class SensorReading(BaseModel):
    id: str
    label: str
    category: Literal["cpu", "gpu", "acpi", "fan", "other"]
    unit: Literal["C", "RPM", "%"]
    value: Optional[float] = None
    available: bool = False
    source: str
    status_note: Optional[str] = None


class SensorsSnapshot(BaseModel):
    cpu_temp_c: Optional[float] = None
    gpu_temp_c: Optional[float] = None
    acpi_temp_c: Optional[float] = None
    fan_rpm: Optional[float] = None
    readings: List[SensorReading] = Field(default_factory=list)


class NetworkInterfaceMetric(BaseModel):
    name: str
    ipv4: List[str] = Field(default_factory=list)
    is_up: bool
    speed_mbps: Optional[int] = None
    is_wifi: bool = False
    is_loopback: bool = False
    bytes_sent: int = 0
    bytes_recv: int = 0
    upload_bps: float = 0.0
    download_bps: float = 0.0
    upload_mbps: float = 0.0
    download_mbps: float = 0.0


class NetworkSnapshot(BaseModel):
    download_bps: float
    upload_bps: float
    download_mbps: float
    upload_mbps: float
    total_bytes_recv: int
    total_bytes_sent: int
    lan_download_mbps: float = 0.0
    lan_upload_mbps: float = 0.0
    primary_local_ip: Optional[str] = None
    active_interface: Optional[str] = None
    wifi_note: Optional[str] = None
    interfaces: List[NetworkInterfaceMetric] = Field(default_factory=list)


class TelemetrySnapshot(BaseModel):
    timestamp: float
    iso_time: str
    hostname: str
    uptime_seconds: float
    cpu: CpuMetrics
    ram: RamMetrics
    disks: List[DiskPartitionMetric]
    disk_io: DiskIoMetrics
    battery: BatteryMetrics
    gpu: GpuMetrics
    sensors: SensorsSnapshot
    network: NetworkSnapshot


class TelemetryHistoryPoint(BaseModel):
    timestamp: float
    cpu_percent: float
    ram_percent: float
    gpu_percent: Optional[float] = None
    gpu_temp_c: Optional[float] = None
    acpi_temp_c: Optional[float] = None
    download_mbps: float
    upload_mbps: float
    disk_read_bps: float
    disk_write_bps: float


class TelemetryHistoryResponse(BaseModel):
    range_seconds: int
    point_count: int
    peaks: Dict[str, Optional[float]]
    points: List[TelemetryHistoryPoint]


# --- Phase 4: Processes & Windows ---


class ProcessInfo(BaseModel):
    pid: int
    name: str
    status: str
    cpu_percent: float
    memory_mb: float
    memory_percent: float
    username: Optional[str] = None
    protected: bool = False
    has_window: bool = False
    window_titles: List[str] = Field(default_factory=list)


class WindowInfo(BaseModel):
    hwnd: int
    title: str
    pid: int
    process_name: str
    is_active: bool = False
    is_minimized: bool = False


class LaunchAppRequest(BaseModel):
    app_key: str = Field(min_length=1, max_length=64)


class WindowActionRequest(BaseModel):
    action: Literal["focus", "minimize", "maximize", "restore", "close"]
    confirm: bool = False


class TerminateProcessRequest(BaseModel):
    confirm: bool = False


# --- Phase 5: Media ---


class MediaStatusResponse(BaseModel):
    supported: bool
    has_session: bool
    status: str
    title: Optional[str] = None
    artist: Optional[str] = None
    album: Optional[str] = None
    app_id: Optional[str] = None
    volume_percent: Optional[int] = None
    muted: Optional[bool] = None
    note: Optional[str] = None


class MediaActionRequest(BaseModel):
    action: Literal["play", "pause", "play_pause", "next", "previous", "volume_up", "volume_down", "volume_set", "mute", "unmute", "toggle_mute"]
    volume_percent: Optional[int] = Field(default=None, ge=0, le=100)


# --- Phase 6: Remote Input / Desktop (No live streaming) ---


class DisplayInfo(BaseModel):
    index: int
    name: str
    left: int
    top: int
    width: int
    height: int
    is_primary: bool


class RemoteSessionRequest(BaseModel):
    enabled: bool


class MouseMoveRequest(BaseModel):
    dx: float = Field(ge=-2000, le=2000)
    dy: float = Field(ge=-2000, le=2000)


class MouseClickRequest(BaseModel):
    button: Literal["left", "right", "middle"] = "left"
    double: bool = False


class MouseScrollRequest(BaseModel):
    dx: int = Field(default=0, ge=-2400, le=2400)
    dy: int = Field(default=0, ge=-2400, le=2400)


class KeyboardInputRequest(BaseModel):
    text: Optional[str] = Field(default=None, max_length=500)
    key: Optional[str] = Field(default=None, max_length=32)
    modifiers: List[Literal["ctrl", "alt", "shift", "win"]] = Field(default_factory=list)
    state: Literal["tap", "down", "up"] = "tap"


class MouseButtonStateRequest(BaseModel):
    button: Literal["left", "right", "middle"] = "left"
    state: Literal["down", "up"]


class ClipboardRequest(BaseModel):
    text: str = Field(max_length=65536)


# --- Phase 7: System Controls ---


class SystemActionRequest(BaseModel):
    action: Literal[
        "lock",
        "sleep",
        "restart",
        "shutdown",
        "volume_up",
        "volume_down",
        "volume_mute",
        "volume_set",
        "brightness_set",
        "power_plan_set",
        "open_settings",
    ]
    confirm: bool = False
    value: Optional[Any] = None


class SystemCapabilitiesResponse(BaseModel):
    brightness_supported: bool
    brightness_percent: Optional[int] = None
    power_plans: List[Dict[str, Any]] = Field(default_factory=list)
    volume_percent: Optional[int] = None
    muted: Optional[bool] = None
    settings_pages: List[str] = Field(default_factory=list)


# --- Phase 8: Files ---


class FileEntry(BaseModel):
    name: str
    relative_path: str
    is_dir: bool
    size_bytes: int
    modified_iso: str


class FileListResponse(BaseModel):
    root_id: int
    root_label: str
    current_path: str
    entries: List[FileEntry]


# --- Phase 9: Auth, Pairing, Permissions, Audit ---


class PairingRequest(BaseModel):
    code: str = Field(min_length=4, max_length=12)
    device_name: str = Field(min_length=1, max_length=64)


class PairingResponse(BaseModel):
    device_id: str
    device_name: str
    token: str
    expires_at: float
    permissions: List[str]


class DeviceSessionInfo(BaseModel):
    device_id: str
    device_name: str
    permissions: List[str]
    created_at: float
    expires_at: float
    last_seen_at: Optional[float] = None
    last_ip: Optional[str] = None
    revoked: bool
    is_current: bool = False


class UpdatePermissionsRequest(BaseModel):
    permissions: List[str]


class AuditEvent(BaseModel):
    id: int
    timestamp: float
    iso_time: str
    actor: str
    ip_address: str
    action: str
    target: Optional[str] = None
    status: str
    detail: Optional[str] = None
