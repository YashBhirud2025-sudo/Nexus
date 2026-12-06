"""Windows system tray icon for NEXUS host status, pairing PIN, and clean shutdown."""

from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageDraw

from host.app.config import PROJECT_ROOT

try:
    import pystray
    _HAS_PYSTRAY = True
except Exception:
    pystray = None  # type: ignore[assignment]
    _HAS_PYSTRAY = False


def load_tray_icon_image() -> Image.Image:
    """Load the NEXUS PNG icon or draw a fallback green N badge."""
    icon_path = PROJECT_ROOT / "phone-ui" / "assets" / "icon-192.png"
    if icon_path.exists():
        try:
            return Image.open(icon_path).convert("RGBA").resize((64, 64))
        except Exception:
            pass
    img = Image.new("RGBA", (64, 64), (6, 9, 8, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([3, 3, 60, 60], radius=10, outline=(0, 255, 136, 255), width=3)
    d.line([(18, 48), (18, 16), (46, 48), (46, 16)], fill=(0, 255, 136, 255), width=6)
    return img


def run_tray_icon(
    *,
    local_url: str,
    lan_url: str,
    on_new_pin: Callable[[], str],
    on_quit: Callable[[], None],
    tray_ref: Optional[list] = None,
) -> Optional["pystray.Icon"]:
    """Start the Windows system tray icon loop (blocking on main thread)."""
    if not _HAS_PYSTRAY:
        return None

    image = load_tray_icon_image()

    def handle_open(_icon, _item) -> None:
        webbrowser.open(local_url)

    def handle_new_pin(icon, _item) -> None:
        pin = on_new_pin()
        print(f"\n[NEXUS] New Pairing PIN: {pin}\n")
        try:
            icon.notify(f"Pairing PIN: {pin}\nURL: {lan_url}", "NEXUS Pairing")
        except Exception:
            pass

    def handle_quit(icon, _item) -> None:
        on_quit()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(f"NEXUS Running ({lan_url})", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Open Local Dashboard", handle_open, default=True),
        pystray.MenuItem("Generate Pairing PIN", handle_new_pin),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit NEXUS", handle_quit),
    )

    icon = pystray.Icon("NEXUS", image, f"NEXUS ({lan_url})", menu)
    if tray_ref is not None:
        tray_ref.append(icon)
    icon.run()
    return icon
