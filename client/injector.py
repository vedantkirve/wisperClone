import platform
import time

import pyperclip
from pynput.keyboard import Controller, Key

_keyboard = Controller()


def inject_text(text: str) -> None:
    # Save whatever was in the clipboard before we hijack it
    try:
        original = pyperclip.paste()
    except Exception:
        original = ""

    pyperclip.copy(text)
    time.sleep(0.05)  # let clipboard settle before simulating paste

    # Cmd+V on Mac, Ctrl+V on Windows/Linux
    modifier = Key.cmd if platform.system() == "Darwin" else Key.ctrl
    with _keyboard.pressed(modifier):
        _keyboard.press("v")
        _keyboard.release("v")

    time.sleep(0.1)  # wait for paste to land before restoring original clipboard
    pyperclip.copy(original)
    print(f"[injector] injected: {text[:60]}...")
