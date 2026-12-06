"""Windows SMTC media session control and master audio volume via pycaw."""

from __future__ import annotations

import asyncio
import threading
from typing import Optional, Tuple

from host.app.models.schemas import MediaStatusResponse

try:
    import winrt.windows.media.control as wmc
    _HAS_WINRT_MEDIA = True
except Exception:
    wmc = None  # type: ignore[assignment]
    _HAS_WINRT_MEDIA = False

try:
    import comtypes
    from pycaw.pycaw import AudioUtilities
    _HAS_PYCAW = True
except Exception:
    comtypes = None  # type: ignore[assignment]
    AudioUtilities = None  # type: ignore[assignment]
    _HAS_PYCAW = False


class MediaService:
    """Integrates with Windows SMTC media sessions and master audio endpoint."""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def _get_volume_state(self) -> Tuple[Optional[int], Optional[bool]]:
        if not _HAS_PYCAW:
            return None, None
        with self._lock:
            try:
                comtypes.CoInitialize()
                endpoint = AudioUtilities.GetSpeakers().EndpointVolume
                scalar = float(endpoint.GetMasterVolumeLevelScalar())
                muted = bool(endpoint.GetMute())
                return int(round(scalar * 100)), muted
            except Exception:
                return None, None
            finally:
                try:
                    comtypes.CoUninitialize()
                except Exception:
                    pass

    def _set_volume(self, action: str, volume_percent: Optional[int] = None) -> Tuple[bool, str]:
        if not _HAS_PYCAW:
            return False, "Audio volume control (pycaw) is unavailable."
        with self._lock:
            try:
                comtypes.CoInitialize()
                endpoint = AudioUtilities.GetSpeakers().EndpointVolume
                current = float(endpoint.GetMasterVolumeLevelScalar())
                if action == "volume_up":
                    new_val = min(1.0, current + 0.05)
                    endpoint.SetMasterVolumeLevelScalar(new_val, None)
                    return True, f"Volume set to {int(round(new_val * 100))}%."
                if action == "volume_down":
                    new_val = max(0.0, current - 0.05)
                    endpoint.SetMasterVolumeLevelScalar(new_val, None)
                    return True, f"Volume set to {int(round(new_val * 100))}%."
                if action == "volume_set":
                    if volume_percent is None:
                        return False, "volume_percent (0-100) is required."
                    clamped = max(0, min(100, int(volume_percent)))
                    endpoint.SetMasterVolumeLevelScalar(clamped / 100.0, None)
                    return True, f"Volume set to {clamped}%."
                if action == "mute":
                    endpoint.SetMute(1, None)
                    return True, "System audio muted."
                if action == "unmute":
                    endpoint.SetMute(0, None)
                    return True, "System audio unmuted."
                if action == "toggle_mute":
                    new_mute = 0 if endpoint.GetMute() else 1
                    endpoint.SetMute(new_mute, None)
                    return True, "System audio muted." if new_mute else "System audio unmuted."
                return False, f"Unknown volume action: {action}"
            except Exception as exc:
                return False, f"Audio control error: {exc}"
            finally:
                try:
                    comtypes.CoUninitialize()
                except Exception:
                    pass

    async def get_status(self) -> MediaStatusResponse:
        vol_pct, muted = await asyncio.to_thread(self._get_volume_state)
        if not _HAS_WINRT_MEDIA:
            return MediaStatusResponse(
                supported=False,
                has_session=False,
                status="unsupported",
                volume_percent=vol_pct,
                muted=muted,
                note="Windows SMTC library is unavailable.",
            )
        try:
            mgr = await wmc.GlobalSystemMediaTransportControlsSessionManager.request_async()
            session = mgr.get_current_session()
            if session is None:
                return MediaStatusResponse(
                    supported=True,
                    has_session=False,
                    status="no_session",
                    volume_percent=vol_pct,
                    muted=muted,
                    note="No active Windows media session found.",
                )

            playback = session.get_playback_info()
            status_str = str(playback.playback_status.name).lower() if playback and playback.playback_status else "unknown"
            props = await session.try_get_media_properties_async()
            title = (props.title or "").strip() if props else ""
            artist = (props.artist or "").strip() if props else ""
            album = (props.album_title or "").strip() if props else ""
            app_id = (session.source_app_user_model_id or "").strip()

            return MediaStatusResponse(
                supported=True,
                has_session=True,
                status=status_str,
                title=title or None,
                artist=artist or None,
                album=album or None,
                app_id=app_id or None,
                volume_percent=vol_pct,
                muted=muted,
            )
        except Exception as exc:
            return MediaStatusResponse(
                supported=True,
                has_session=False,
                status="error",
                volume_percent=vol_pct,
                muted=muted,
                note=f"Failed to query media session: {exc}",
            )

    async def perform_action(self, action: str, volume_percent: Optional[int] = None) -> Tuple[bool, str]:
        if action in {"volume_up", "volume_down", "volume_set", "mute", "unmute", "toggle_mute"}:
            return await asyncio.to_thread(self._set_volume, action, volume_percent)

        if not _HAS_WINRT_MEDIA:
            return False, "Windows SMTC media session control is unavailable."

        try:
            mgr = await wmc.GlobalSystemMediaTransportControlsSessionManager.request_async()
            session = mgr.get_current_session()
            if session is None:
                return False, "No compatible Windows media session is currently active."

            if action == "play":
                ok = await session.try_play_async()
            elif action == "pause":
                ok = await session.try_pause_async()
            elif action == "play_pause":
                ok = await session.try_toggle_play_pause_async()
            elif action == "next":
                ok = await session.try_skip_next_async()
            elif action == "previous":
                ok = await session.try_skip_previous_async()
            else:
                return False, f"Unsupported media action: {action}"

            if ok:
                return True, f"Media command '{action}' confirmed by host session."
            return False, f"Host media session rejected or could not execute '{action}'."
        except Exception as exc:
            return False, f"Media control error: {exc}"
