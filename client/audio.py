import time
from io import BytesIO

import numpy as np
import sounddevice as sd
import soundfile as sf

SAMPLE_RATE = 16000  # Whisper expects 16kHz mono audio


class AudioRecorder:
    def __init__(self, min_duration_seconds: float = 0.3) -> None:
        self._min_duration = min_duration_seconds
        self._frames: list[np.ndarray] = []
        self._recording: bool = False
        self._stream: sd.InputStream | None = None
        self._start_time: float = 0.0

    def start(self) -> None:
        self._frames = []
        self._recording = True
        self._start_time = time.time()

        # InputStream runs its _callback in sounddevice's internal audio thread.
        # We never block here — audio accumulates in _frames asynchronously.
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            callback=self._callback,
        )
        self._stream.start()
        print("[audio] recording started")

    def _callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: object,
        status: sd.CallbackFlags,
    ) -> None:
        # Called from sounddevice's audio thread — keep this fast, no blocking calls
        if self._recording:
            self._frames.append(indata.copy())

    def stop(self) -> bytes | None:
        self._recording = False
        duration = time.time() - self._start_time

        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        if duration < self._min_duration:
            print(f"[audio] too short ({duration:.2f}s), discarded")
            return None

        if not self._frames:
            print("[audio] no frames captured")
            return None

        audio_data = np.concatenate(self._frames, axis=0)
        buffer = BytesIO()
        sf.write(buffer, audio_data, SAMPLE_RATE, format="WAV")
        buffer.seek(0)
        print(f"[audio] stopped ({duration:.2f}s, {len(self._frames)} frames)")
        return buffer.read()
