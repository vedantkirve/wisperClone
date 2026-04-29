# wisperclone

A free, fully local, open source alternative to Wispr Flow.

Press `Option+Space` → speak → transcribed text appears wherever your cursor is.
No subscription. No internet after setup. Runs entirely on your machine.

---

## How it works

```
Hotkey pressed → mic records → audio sent to local Docker backend
→ faster-whisper transcribes → gemma3:1b cleans up text → injected into focused app
```

Two components:
- **Docker backend** — runs the heavy AI models (Whisper + Ollama)
- **Host client** — lightweight Python app for hotkey, mic, tray icon, text injection

---

## Requirements

- Docker Desktop
- Python 3.11+
- `uv` (`pip install uv`)
- macOS (M1/M2/M3 recommended) — Windows support in progress

**First run downloads ~1.7GB of models** (Whisper large-v3-turbo + gemma3:1b). Cached after that.

---

## Setup

### 1. Clone
```bash
git clone https://github.com/your-username/wisperclone
cd wisperclone
```

### 2. Start the backend
```bash
docker compose up
```

Wait for both lines to appear in logs:
```
[transcribe] large-v3-turbo ready
[cleanup] gemma3:1b ready
```

### 3. Install and run the client
```bash
cd client
uv venv
uv pip install -r requirements.txt
uv run main.py
```

### 4. Grant permissions (macOS — first run only)
- **Accessibility** — required for global hotkey + text injection
- **Microphone** — required for recording

Both prompts appear automatically on first use.

---

## Usage

| Action | Result |
|---|---|
| `Option+Space` (hold) | Record while held, transcribe on release |
| `Option+Space` (toggle) | First press starts, second press stops |
| Click tray icon → Switch mode | Toggle between hold and toggle mode |
| Click tray icon → Quit | Exit |

**Tray icon states:**
- Grey circle — idle, ready
- Red circle — recording
- Orange circle — transcribing / cleaning up

---

## Configuration

Edit `config/settings.json`:

```json
{
  "hotkey": "alt+space",
  "mode": "hold",
  "backend_url": "http://localhost:8000",
  "min_recording_seconds": 0.3
}
```

| Key | Values | Description |
|---|---|---|
| `mode` | `"hold"` / `"toggle"` | Recording mode |
| `min_recording_seconds` | float | Recordings shorter than this are discarded |
| `backend_url` | URL | Where the Docker backend is running |

---

## Models used

| Model | Size | Purpose |
|---|---|---|
| `openai/whisper-large-v3-turbo` | ~900MB (INT8) | Speech → text |
| `gemma3:1b` | ~800MB | Text cleanup / punctuation |

---

## RAM usage

| Component | RAM |
|---|---|
| Whisper backend | ~2.4GB |
| Ollama + gemma3:1b | ~800MB |
| Client | ~50MB |
| **Total** | **~3.3GB** |

Comfortable on any machine with 8GB+. Tested on M1 Pro 16GB.

---

## Roadmap

- [x] macOS support
- [x] Hold-to-record and toggle modes
- [x] Local Whisper + LLM — fully offline
- [ ] Windows support
- [ ] Configurable hotkey via settings
- [ ] Linux support
