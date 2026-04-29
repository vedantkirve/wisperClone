from typing import Callable

import pystray
from PIL import Image, ImageDraw


def _make_circle_icon(color: str) -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4, 4, size - 4, size - 4], fill=color)
    return img


# Icons generated at import time — no file I/O needed
_ICONS: dict[str, Image.Image] = {
    "idle":       _make_circle_icon("#888888"),  # grey
    "recording":  _make_circle_icon("#FF3B30"),  # red
    "processing": _make_circle_icon("#FF9500"),  # orange
}

_LABELS: dict[str, str] = {
    "idle":       "wisperclone — idle",
    "recording":  "wisperclone — recording",
    "processing": "wisperclone — processing...",
}


class TrayApp:
    """
    Wraps pystray to show a status-bar icon with three visual states.

    Concurrency note:
    pystray requires run() to be called from the main thread — it blocks there.
    All other threads interact with this class only via set_state(), which is
    safe to call from any thread.
    """

    def __init__(
        self,
        on_quit: Callable[[], None],
        on_toggle_mode: Callable[[], None],
        initial_mode: str = "hold",
    ) -> None:
        self._on_quit = on_quit
        self._on_toggle_mode = on_toggle_mode
        self._current_mode = initial_mode
        self._backend_ok = False

        # pystray supports callable text for dynamic menu items
        menu = pystray.Menu(
            pystray.MenuItem(self._mode_label, None, enabled=False),
            pystray.MenuItem(self._backend_label, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Switch mode", self._menu_toggle_mode),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._menu_quit),
        )

        self._icon = pystray.Icon(
            name="wisperclone",
            icon=_ICONS["idle"],
            title=_LABELS["idle"],
            menu=menu,
        )

    def _mode_label(self, item: pystray.MenuItem) -> str:
        return f"Mode: {self._current_mode}"

    def _backend_label(self, item: pystray.MenuItem) -> str:
        return "Backend: ✓ connected" if self._backend_ok else "Backend: ✗ not running"

    def _menu_quit(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        icon.stop()
        self._on_quit()

    def _menu_toggle_mode(self, icon: pystray.Icon, item: pystray.MenuItem) -> None:
        self._on_toggle_mode()

    def set_state(self, state: str) -> None:
        # Safe to call from any thread — pystray handles the update internally
        self._icon.icon = _ICONS[state]
        self._icon.title = _LABELS[state]

    def set_mode(self, mode: str) -> None:
        self._current_mode = mode

    def set_backend_status(self, ok: bool) -> None:
        self._backend_ok = ok

    def run(self) -> None:
        # Blocks the main thread — must be the last call in main()
        print("[tray] running")
        self._icon.run()
