import platform
import threading
import time
from typing import Callable

from pynput.keyboard import Key, KeyCode, Listener

# Map config string keys → pynput Key enums
_KEY_MAP: dict[str, Key] = {
    "alt":     Key.alt,
    "alt_l":   Key.alt_l,
    "alt_r":   Key.alt_r,
    "ctrl":    Key.ctrl,
    "ctrl_l":  Key.ctrl_l,
    "ctrl_r":  Key.ctrl_r,
    "cmd":     Key.cmd,
    "shift":   Key.shift,
    "shift_l": Key.shift_l,
    "shift_r": Key.shift_r,
}

# pynput has no Key.fn — fn/Globe key on macOS has virtual key code 63
_FN_VK = 63

HOLD_THRESHOLD = 0.4      # seconds — hold longer than this = hold-to-record
DOUBLE_TAP_WINDOW = 0.35  # seconds — two taps within this = double-tap


def _is_fn(key: Key | KeyCode) -> bool:
    return isinstance(key, KeyCode) and key.vk == _FN_VK


def default_hotkey() -> str:
    return "ctrl+shift+space" if platform.system() == "Windows" else "fn"


def _make_darwin_intercept() -> object | None:
    """
    Returns a darwin_intercept callback for pynput's Listener on macOS.
    This suppresses the fn key's OS-level behavior (emoji picker, Globe menu)
    so our app handles it exclusively — same behaviour as Wispr Flow.
    Returns None on non-Mac or if Quartz is unavailable.
    """
    if platform.system() != "Darwin":
        return None
    try:
        from Quartz import CGEventGetIntegerValueField, kCGKeyboardEventKeycode

        def intercept(event_type: int, event: object) -> object | None:
            keycode = CGEventGetIntegerValueField(event, kCGKeyboardEventKeycode)
            if keycode == _FN_VK:
                return None  # suppress emoji picker / Globe menu
            return event

        return intercept
    except Exception as e:
        print(f"[hotkey] darwin_intercept unavailable: {e}")
        return None


class HotkeyHandler:
    """
    Supports two hotkey styles depending on config:

    1. "fn" — fn/Globe key with hold + double-tap (Wispr-style):
         Hold fn  (>0.4s)   → records while held, stops on release
         Double-tap fn      → starts toggle recording
         Double-tap fn again → stops toggle recording

    2. "modifier+key" (e.g. "alt+space", "ctrl+shift+space"):
         Key combo down → fires on_start
         Key combo up   → fires on_stop (hold mode) or toggles (toggle mode)

    Concurrency note:
    pynput's Listener runs in its own background thread automatically.
    on_press / on_release are called from that thread.
    Keep callbacks non-blocking — hand off to another thread (done in main.py).
    """

    def __init__(
        self,
        mode: str,
        on_start: Callable[[], None],
        on_stop: Callable[[], None],
        hotkey_str: str | None = None,
    ) -> None:
        self._mode = mode
        self._on_start = on_start
        self._on_stop = on_stop
        self._hotkey_str = hotkey_str or default_hotkey()

        if self._hotkey_str == "fn":
            self._use_fn = True
            self._setup_fn_state()
        else:
            self._use_fn = False
            self._setup_combo_state()

        print(f"[hotkey] configured: {self._hotkey_str}")

    # ── fn key state ──────────────────────────────────────────────────────────

    def _setup_fn_state(self) -> None:
        self._fn_press_time: float = 0.0
        self._last_tap_release_time: float = 0.0
        self._is_hold_recording: bool = False
        self._is_toggle_recording: bool = False
        self._hold_timer: threading.Timer | None = None

    def _fn_on_press(self, key: Key | KeyCode) -> None:
        if not _is_fn(key):
            return

        self._fn_press_time = time.time()

        # Start a timer — if fn is still held after HOLD_THRESHOLD, begin hold-to-record.
        # Using a timer means we don't block the listener thread.
        self._hold_timer = threading.Timer(HOLD_THRESHOLD, self._begin_hold_recording)
        self._hold_timer.start()

    def _begin_hold_recording(self) -> None:
        # Fired from the timer thread after HOLD_THRESHOLD seconds
        if not self._is_toggle_recording:
            self._is_hold_recording = True
            self._on_start()
            print("[hotkey] hold recording started")

    def _fn_on_release(self, key: Key | KeyCode) -> None:
        if not _is_fn(key):
            return

        # Cancel hold timer if it hasn't fired yet (was a quick tap, not a hold)
        if self._hold_timer:
            self._hold_timer.cancel()
            self._hold_timer = None

        if self._is_hold_recording:
            # Was a hold — stop recording now
            self._is_hold_recording = False
            self._on_stop()
            print("[hotkey] hold recording stopped")
            return

        # Was a quick tap — check for double-tap
        now = time.time()
        if now - self._last_tap_release_time < DOUBLE_TAP_WINDOW:
            # Double-tap detected
            self._last_tap_release_time = 0.0  # reset so triple-tap doesn't re-trigger
            if not self._is_toggle_recording:
                self._is_toggle_recording = True
                self._on_start()
                print("[hotkey] toggle recording started")
            else:
                self._is_toggle_recording = False
                self._on_stop()
                print("[hotkey] toggle recording stopped")
        else:
            self._last_tap_release_time = now

    # ── modifier+key combo state ──────────────────────────────────────────────

    def _setup_combo_state(self) -> None:
        parts = [p.strip().lower() for p in self._hotkey_str.split("+")]
        self._modifiers: list[Key] = []
        self._trigger: str | None = None

        for part in parts:
            if part in _KEY_MAP:
                self._modifiers.append(_KEY_MAP[part])
            else:
                self._trigger = part

        self._modifier_states: dict[Key, bool] = {m: False for m in self._modifiers}
        self._hotkey_active: bool = False
        self._is_recording: bool = False

    def _is_modifier_key(self, key: Key | KeyCode) -> Key | None:
        for m in self._modifiers:
            if key == m:
                return m
            if m == Key.alt and key in (Key.alt_l, Key.alt_r):
                return m
            if m == Key.ctrl and key in (Key.ctrl_l, Key.ctrl_r):
                return m
            if m == Key.shift and key in (Key.shift_l, Key.shift_r):
                return m
        return None

    def _trigger_matches(self, key: Key | KeyCode) -> bool:
        if self._trigger is None:
            return False
        if self._trigger == "space":
            return key == Key.space or (hasattr(key, "char") and key.char == " ")
        if len(self._trigger) == 1:
            return hasattr(key, "char") and key.char == self._trigger
        special = getattr(Key, self._trigger, None)
        return special is not None and key == special

    def _combo_on_press(self, key: Key | KeyCode) -> None:
        matched = self._is_modifier_key(key)
        if matched:
            self._modifier_states[matched] = True

        all_mods = all(self._modifier_states.values())
        if all_mods and self._trigger_matches(key) and not self._hotkey_active:
            self._hotkey_active = True
            if self._mode == "hold":
                self._is_recording = True
                self._on_start()
            elif self._mode == "toggle":
                if not self._is_recording:
                    self._is_recording = True
                    self._on_start()
                else:
                    self._is_recording = False
                    self._on_stop()

    def _combo_on_release(self, key: Key | KeyCode) -> None:
        matched = self._is_modifier_key(key)
        if matched:
            self._modifier_states[matched] = False

        trigger_released = self._trigger_matches(key)
        if (not all(self._modifier_states.values()) or trigger_released) and self._hotkey_active:
            self._hotkey_active = False
            if self._mode == "hold" and self._is_recording:
                self._is_recording = False
                self._on_stop()

    # ── public interface ──────────────────────────────────────────────────────

    @property
    def mode(self) -> str:
        return self._mode

    @mode.setter
    def mode(self, value: str) -> None:
        self._mode = value
        print(f"[hotkey] mode → {value}")

    def on_press(self, key: Key | KeyCode) -> None:
        if self._use_fn:
            self._fn_on_press(key)
        else:
            self._combo_on_press(key)

    def on_release(self, key: Key | KeyCode) -> None:
        if self._use_fn:
            self._fn_on_release(key)
        else:
            self._combo_on_release(key)

    def start_listener(self) -> Listener:
        # Pass darwin_intercept to suppress fn key OS behavior (emoji picker)
        # on non-Mac or if Quartz unavailable, darwin_intercept is None and ignored
        intercept = _make_darwin_intercept()

        if intercept:
            listener = Listener(
                on_press=self.on_press,
                on_release=self.on_release,
                darwin_intercept=intercept,
            )
            print("[hotkey] fn key OS suppression active (emoji picker blocked)")
        else:
            listener = Listener(on_press=self.on_press, on_release=self.on_release)

        listener.start()
        return listener
