import httpx


def check_backend(backend_url: str) -> bool:
    try:
        response = httpx.get(f"{backend_url}/health", timeout=3.0)
        return response.status_code == 200
    except Exception:
        return False


def transcribe_audio(audio_bytes: bytes, backend_url: str) -> str | None:
    try:
        response = httpx.post(
            f"{backend_url}/transcribe",
            files={"audio": ("recording.wav", audio_bytes, "audio/wav")},
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()["text"]
    except Exception as e:
        print(f"[api] transcribe failed: {e}")
        return None


def cleanup_text(text: str, backend_url: str) -> str | None:
    try:
        response = httpx.post(
            f"{backend_url}/cleanup",
            json={"text": text},
            timeout=15.0,
        )
        response.raise_for_status()
        return response.json()["text"]
    except Exception as e:
        print(f"[api] cleanup failed: {e}")
        return None
