"""Remote input (trackpad, keyboard, screenshot, clipboard) without live screen streaming."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import io
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

import pyperclip
from PIL import ImageGrab

from host.app.models.schemas import DisplayInfo

user32 = ctypes.windll.user32

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x01000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MAPVK_VK_TO_VSC = 0

EXTENDED_KEYS = frozenset({"up", "down", "left", "right", "home", "end", "delete", "del", "pgup", "pgdn", "win"})

ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wt.DWORD),
        ("wParamL", wt.WORD),
        ("wParamH", wt.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("union", _INPUT_UNION)]


VIRTUAL_KEYS: Dict[str, int] = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "alt": 0x12,
    "escape": 0x1B,
    "esc": 0x1B,
    "space": 0x20,
    "pgup": 0x21,
    "pgdn": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "delete": 0x2E,
    "del": 0x2E,
    "win": 0x5B,
    "f1": 0x70,
    "f2": 0x71,
    "f3": 0x72,
    "f4": 0x73,
    "f5": 0x74,
    "f6": 0x75,
    "f7": 0x76,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "f11": 0x7A,
    "f12": 0x7B,
}
for _ch in "abcdefghijklmnopqrstuvwxyz0123456789":
    VIRTUAL_KEYS[_ch] = ord(_ch.upper())


class RemoteInputService:
    """Provides session-gated trackpad, keyboard, clipboard, and on-demand screenshot support."""

    def __init__(self, send_input_fn: Optional[Callable[[List[INPUT]], int]] = None) -> None:
        self._lock = threading.Lock()
        self._session_active = False
        self._activated_by: Optional[str] = None
        self._activated_at: Optional[float] = None
        self._held_keys: set[str] = set()
        self._held_mouse: set[str] = set()
        self._send_input_fn = send_input_fn or self._win32_send_input

    @staticmethod
    def _win32_send_input(inputs: List[INPUT]) -> int:
        arr = (INPUT * len(inputs))(*inputs)
        return int(user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)))

    def get_session_state(self) -> dict:
        with self._lock:
            return {
                "active": self._session_active,
                "activated_by": self._activated_by,
                "activated_at": self._activated_at,
            }

    def set_session(self, enabled: bool, actor: str) -> dict:
        was_active = False
        with self._lock:
            was_active = self._session_active
            self._session_active = bool(enabled)
            if enabled:
                self._activated_by = actor
                self._activated_at = time.time()
            else:
                self._activated_by = None
                self._activated_at = None
        if was_active and not enabled:
            self.release_all()
        return {
            "active": bool(enabled),
            "activated_by": actor if enabled else None,
            "activated_at": self._activated_at,
        }

    def _require_active(self) -> None:
        with self._lock:
            if not self._session_active:
                raise PermissionError("Remote control session is disabled. Enable a control session first.")

    def move_mouse(self, dx: float, dy: float) -> None:
        self._require_active()
        inp = INPUT(
            type=INPUT_MOUSE,
            union=_INPUT_UNION(mi=MOUSEINPUT(dx=int(round(dx)), dy=int(round(dy)), mouseData=0, dwFlags=MOUSEEVENTF_MOVE, time=0, dwExtraInfo=0)),
        )
        self._send_input_fn([inp])

    def click_mouse(self, button: str = "left", double: bool = False) -> None:
        self._require_active()
        flags_map = {
            "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
            "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
            "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
        }
        down_flag, up_flag = flags_map[button]
        clicks = 2 if double else 1
        seq: List[INPUT] = []
        for _ in range(clicks):
            seq.append(INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, down_flag, 0, 0))))
            seq.append(INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, up_flag, 0, 0))))
        self._send_input_fn(seq)

    def scroll_mouse(self, dx: int = 0, dy: int = 0) -> None:
        self._require_active()
        seq: List[INPUT] = []
        if dy != 0:
            seq.append(
                INPUT(
                    type=INPUT_MOUSE,
                    union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, wt.DWORD(dy).value, MOUSEEVENTF_WHEEL, 0, 0)),
                )
            )
        if dx != 0:
            seq.append(
                INPUT(
                    type=INPUT_MOUSE,
                    union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, wt.DWORD(dx).value, MOUSEEVENTF_HWHEEL, 0, 0)),
                )
            )
        if seq:
            self._send_input_fn(seq)

    def _key_event(self, key_name: str, vk: int, is_up: bool) -> INPUT:
        scan = int(user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC))
        flags = KEYEVENTF_KEYUP if is_up else 0
        if key_name in EXTENDED_KEYS:
            flags |= KEYEVENTF_EXTENDEDKEY
        return INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(vk, scan, flags, 0, 0)))

    def mouse_button_state(self, button: str, state: str) -> None:
        self._require_active()
        flags_map = {
            "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
            "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
            "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
        }
        down_flag, up_flag = flags_map[button]
        flag = down_flag if state == "down" else up_flag
        with self._lock:
            if state == "down":
                self._held_mouse.add(button)
            else:
                self._held_mouse.discard(button)
        self._send_input_fn([INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, flag, 0, 0)))])

    def release_all(self) -> None:
        with self._lock:
            keys = list(self._held_keys)
            buttons = list(self._held_mouse)
            self._held_keys.clear()
            self._held_mouse.clear()
        seq: List[INPUT] = []
        for k in keys:
            vk = VIRTUAL_KEYS.get(k)
            if vk is not None:
                seq.append(self._key_event(k, vk, is_up=True))
        flags_map = {
            "left": MOUSEEVENTF_LEFTUP,
            "right": MOUSEEVENTF_RIGHTUP,
            "middle": MOUSEEVENTF_MIDDLEUP,
        }
        for b in buttons:
            if b in flags_map:
                seq.append(INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, flags_map[b], 0, 0))))
        if seq:
            self._send_input_fn(seq)

    def send_keyboard(
        self,
        text: Optional[str] = None,
        key: Optional[str] = None,
        modifiers: Optional[List[str]] = None,
        state: str = "tap",
    ) -> None:
        self._require_active()
        seq: List[INPUT] = []
        mod_names = [m for m in (modifiers or []) if m in VIRTUAL_KEYS]

        if key:
            key_norm = key.strip().lower()
            vk = VIRTUAL_KEYS.get(key_norm)
            if vk is None:
                raise ValueError(f"Unsupported key: {key}")
            if state == "down":
                with self._lock:
                    self._held_keys.add(key_norm)
                seq.append(self._key_event(key_norm, vk, is_up=False))
            elif state == "up":
                with self._lock:
                    self._held_keys.discard(key_norm)
                seq.append(self._key_event(key_norm, vk, is_up=True))
            else:
                for m in mod_names:
                    seq.append(self._key_event(m, VIRTUAL_KEYS[m], is_up=False))
                seq.append(self._key_event(key_norm, vk, is_up=False))
                seq.append(self._key_event(key_norm, vk, is_up=True))
                for m in reversed(mod_names):
                    seq.append(self._key_event(m, VIRTUAL_KEYS[m], is_up=True))
        elif text:
            for ch in text:
                if ch in ("\n", "\r"):
                    vk_ret = VIRTUAL_KEYS["enter"]
                    seq.append(self._key_event("enter", vk_ret, is_up=False))
                    seq.append(self._key_event("enter", vk_ret, is_up=True))
                    continue
                code = ord(ch)
                seq.append(INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, 0))))
                seq.append(INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0))))

        if seq:
            self._send_input_fn(seq)

    def list_displays(self) -> List[DisplayInfo]:
        displays: List[DisplayInfo] = []

        class MONITORINFOEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.DWORD),
                ("rcMonitor", wt.RECT),
                ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD),
                ("szDevice", wt.WCHAR * 32),
            ]

        MonitorEnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)

        def callback(hmon: int, _hdc: int, _lprect: object, _lparam: int) -> bool:
            info = MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(MONITORINFOEXW)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
                rect = info.rcMonitor
                idx = len(displays)
                displays.append(
                    DisplayInfo(
                        index=idx,
                        name=info.szDevice.strip() or f"Display {idx + 1}",
                        left=int(rect.left),
                        top=int(rect.top),
                        width=int(rect.right - rect.left),
                        height=int(rect.bottom - rect.top),
                        is_primary=bool(info.dwFlags & 1),
                    )
                )
            return True

        user32.EnumDisplayMonitors(0, 0, MonitorEnumProc(callback), 0)
        return displays

    def capture_screenshot_bytes(self, display_index: Optional[int] = None, max_width: int = 1280) -> Tuple[bytes, str]:
        displays = self.list_displays()
        if display_index is not None and 0 <= display_index < len(displays):
            d = displays[display_index]
            bbox = (d.left, d.top, d.left + d.width, d.top + d.height)
            img = ImageGrab.grab(bbox=bbox, all_screens=True)
        else:
            img = ImageGrab.grab(all_screens=False)

        if max_width > 0 and img.width > max_width:
            ratio = max_width / float(img.width)
            new_h = max(1, int(img.height * ratio))
            img = img.resize((max_width, new_h))

        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=80, optimize=True)
        return buf.getvalue(), "image/jpeg"

    def get_clipboard(self) -> str:
        return str(pyperclip.paste() or "")

    def set_clipboard(self, text: str) -> None:
        pyperclip.copy(text)
