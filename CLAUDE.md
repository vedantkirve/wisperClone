# wisperclone

An open source macOS (and eventually Windows) voice-to-text desktop app, modelled after Wispr Flow.
Press a hotkey, speak, release — transcribed text is injected wherever your cursor is focused.
Fully local, fully offline after setup. No subscriptions, no external API calls.

---

## Architecture

Two separate components that communicate over localhost:

```
HOST CLIENT (runs on Mac/Windows)
  - pystray        → system tray icon (idle / recording / processing states)
  - pynput         → global hotkey listener (Option+Space by default)
  - sounddevice    → mic recording
  - pyperclip      → text injection into focused app
  - httpx          → async calls to backend API

        ↕ HTTP (localhost:8000)

DOCKER BACKEND (docker compose up)
  - FastAPI        → REST API server
  - faster-whisper → speech-to-text (large-v3-turbo model)
  - ollama         → LLM text cleanup (gemma3:1b model)
```

---

## Folder Structure

```
wisperclone/
├── CLAUDE.md
├── docker-compose.yml
├── .env.example
│
├── backend/                        # runs inside Docker
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py                     # FastAPI app, defines /transcribe and /cleanup routes
│   ├── transcribe.py               # faster-whisper logic
│   └── cleanup.py                  # ollama logic
│
├── client/                         # runs on host machine
│   ├── requirements.txt
│   ├── main.py                     # entry point, wires everything together
│   ├── tray.py                     # pystray tray icon + state management
│   ├── hotkey.py                   # pynput listener, hold-to-record + toggle logic
│   ├── audio.py                    # sounddevice mic recording
│   ├── injector.py                 # clipboard + keyboard text injection
│   └── api.py                      # httpx calls to backend (/transcribe, /cleanup)
│
├── assets/
│   ├── icon_idle.png
│   ├── icon_recording.png
│   ├── icon_processing.png
│   ├── sound_start.wav
│   └── sound_stop.wav
│
└── config/
    └── settings.json               # hotkey combo, mode (hold/toggle), backend URL
```

---

## Tech Stack

| Layer | Tool | Reason |
|---|---|---|
| STT model | `faster-whisper` + `large-v3-turbo` | Lightweight INT8, fast on M1 Pro CPU, ~2.4GB RAM |
| LLM cleanup | `ollama` + `gemma3:1b` | Smallest capable model, ~800MB RAM, runs local |
| API server | `FastAPI` | Lightweight, async, easy to extend |
| Tray icon | `pystray` | Cross-platform (Mac + Windows), unlike rumps |
| Hotkey | `pynput` | Cross-platform global key listener |
| Audio | `sounddevice` | Clean API, cross-platform, built on PortAudio |
| Text inject | `pyperclip` + `pynput` | Clipboard paste trick, works in any focused field |
| HTTP client | `httpx` | Async-native, cleaner than requests for this use case |
| Packaging | `uv` | Fast dependency resolution, modern tooling |
| Containers | Docker + docker compose | Backend portability, easy open source distribution |

---

## Key Commands

### Backend
```bash
docker compose up --build       # first run
docker compose up               # subsequent runs
docker compose down             # stop
```

### Client (Mac/Windows)
```bash
uv venv                         # create virtual env
uv pip install -r client/requirements.txt
uv run client/main.py           # start the tray app
```

---

## Python Rules

These apply to every file in this project. Do not deviate.

**1. Dependency management**
- Always use `uv`. Never use `pip install` directly.
- Pin all dependencies in `requirements.txt`.

**2. Type annotations**
- All function signatures must have type annotations.
- Return types are mandatory, including `-> None`.
- Example: `def record(duration: int) -> bytes:`

**3. Logging**
- Use `print()` for all logging. No logging module.
- Format: `print(f"[component] message")` e.g. `print("[audio] recording started")`

**4. File responsibility**
- One responsibility per file. Do not bloat files.
- If a file exceeds ~150 lines, it likely needs splitting.

**5. No global mutable state**
- Do not use module-level mutable variables as shared state.
- Pass state explicitly or use a single shared dataclass/object.

**6. Concurrency**
- The client uses threads + async. Always comment why a thread or async call is used.
- pystray requires the main thread. pynput runs its own thread. Audio runs a third thread.
- API calls use async (httpx) so the UI never blocks.

**7. No tests for now**
- Do not create test files. This will be added in a later phase.

**8. Error handling**
- Only handle errors at system boundaries: mic access, HTTP calls, Docker not running.
- Do not wrap internal logic in try/except unless it can genuinely fail externally.

**9. Config over hardcoding**
- Hotkey, backend URL, mode (hold/toggle) must come from `config/settings.json`.
- Never hardcode these values inside logic files.

---

## Decisions Already Made — Do Not Re-question

- `pystray` over `rumps` — needed for cross-platform (Windows support planned)
- `faster-whisper` over `whisper.cpp` — easier Python integration, fast enough on M1 Pro
- LLM cleanup kept in — skip regex stripping, gemma3:1b handles it
- Docker backend split — makes open source distribution clean (docker compose up)
- English only — `large-v3-turbo` configured for English transcription only
- Hold-to-record + toggle both supported — user can switch modes via config

---

## Target Hardware (Current)

- Machine: MacBook Pro M1 Pro, 16GB RAM
- RAM budget: ~3.3GB total (2.4GB Whisper + 0.8GB ollama + 0.1GB client)
- Platform: macOS first, Windows second, Linux later

## Eventual Goals

- [ ] Windows support (client already uses cross-platform libs)
- [ ] Single `docker compose up` sets up everything
- [ ] Configurable hotkey via settings.json
- [ ] Open source release with clear setup README
