"""
wisperclone client — entry point

Thread layout (explained here once, not repeated per file):
  Main thread  → pystray tray icon (pystray demands the main thread)
  Thread 2     → pynput hotkey listener (pynput spins this up internally via start_listener)
  Thread 3     → background health check (polls /health every 30s, updates tray status)
  Thread 4+    → one short-lived daemon thread per recording, runs transcribe → cleanup → inject
                 spawned in on_stop() so the hotkey thread is never blocked waiting for the API
"""

import json
import sys
import threading
import time
from pathlib import Path

import numpy as np
import sounddevice as sd

from api import check_backend, cleanup_text, transcribe_audio
from audio import AudioRecorder
from hotkey import HotkeyHandler, default_hotkey
from injector import inject_text
from tray import TrayApp

CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.json"


def load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return json.load(f)


def save_config(config: dict) -> None:
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)
    print("[main] config saved")


def play_tone(frequency: int, duration: float = 0.08) -> None:
    t = np.linspace(0, duration, int(44100 * duration), endpoint=False)
    tone = (0.25 * np.sin(2 * np.pi * frequency * t)).astype(np.float32)
    sd.play(tone, samplerate=44100)


def start_health_check(backend_url: str, tray: TrayApp) -> None:
    """
    Thread 3 — polls /health every 30s and updates the tray backend status indicator.
    Daemon thread so it exits automatically when main thread exits.
    """
    def loop() -> None:
        while True:
            ok = check_backend(backend_url)
            tray.set_backend_status(ok)
            if not ok:
                print(f"[health] backend unreachable at {backend_url} — is docker compose up?")
            time.sleep(30)

    threading.Thread(target=loop, daemon=True).start()
    print("[health] background health check started (every 30s)")


def main() -> None:
    config = load_config()
    backend_url: str = config["backend_url"]

    print("[main] wisperclone starting...")

    # Upfront backend check before registering the hotkey
    if not check_backend(backend_url):
        print(f"[main] WARNING: backend not reachable at {backend_url}")
        print("[main] start it with: docker compose up")

    recorder = AudioRecorder(
        min_duration_seconds=config.get("min_recording_seconds", 0.3)
    )

    current_mode = config.get("mode", "hold")

    tray = TrayApp(
        on_quit=lambda: sys.exit(0),
        on_toggle_mode=lambda: None,  # placeholder, replaced below after hotkey_handler exists
        initial_mode=current_mode,
    )

    def on_toggle_mode() -> None:
        new_mode = "toggle" if hotkey_handler.mode == "hold" else "hold"
        hotkey_handler.mode = new_mode
        config["mode"] = new_mode
        tray.set_mode(new_mode)
        save_config(config)

    # Patch the real callback in after hotkey_handler is created
    tray._on_toggle_mode = on_toggle_mode

    def on_start() -> None:
        play_tone(880)  # high beep = recording started
        tray.set_state("recording")
        try:
            recorder.start()
        except Exception as e:
            print(f"[main] mic error: {e}")
            print("[main] check microphone permissions in System Settings → Privacy")
            tray.set_state("idle")

    def on_stop() -> None:
        play_tone(440)  # low beep = recording stopped
        audio_bytes = recorder.stop()

        if audio_bytes is None:
            tray.set_state("idle")
            return

        # Spawn a daemon thread for the API calls so:
        # 1. The hotkey listener thread (Thread 2) returns immediately and stays responsive
        # 2. The main thread (pystray) is never touched from here
        def process() -> None:
            tray.set_state("processing")
            print("[main] transcribing...")

            raw_text = transcribe_audio(audio_bytes, backend_url)
            if not raw_text:
                print("[main] no transcription returned — is the backend running?")
                tray.set_state("idle")
                return

            print(f"[main] raw: {raw_text[:80]}")

            cleaned = cleanup_text(raw_text, backend_url)
            final_text = cleaned if cleaned else raw_text

            inject_text(final_text)
            tray.set_state("idle")

        threading.Thread(target=process, daemon=True).start()

    hotkey_str = config.get("hotkey") or default_hotkey()

    hotkey_handler = HotkeyHandler(
        mode=current_mode,
        on_start=on_start,
        on_stop=on_stop,
        hotkey_str=hotkey_str,
    )

    # Thread 2 — pynput listener (pynput manages the thread internally)
    hotkey_handler.start_listener()

    # Thread 3 — background health check
    start_health_check(backend_url, tray)

    print(f"[main] ready — mode: {current_mode}, hotkey: {hotkey_str}")
    print("[main] press alt+space to record")

    # Blocks here on the main thread — pystray's requirement
    tray.run()


if __name__ == "__main__":
    main()
