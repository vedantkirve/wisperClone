from contextlib import asynccontextmanager
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

import cleanup
import transcribe


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs on startup — load Whisper model and ensure ollama model is pulled.
    # Both must be ready before the server accepts requests.
    transcribe.load_model()
    await cleanup.ensure_model_ready()
    yield
    # Nothing to clean up on shutdown


app = FastAPI(lifespan=lifespan)


class CleanupRequest(BaseModel):
    text: str


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/transcribe")
async def transcribe_audio(audio: UploadFile = File(...)) -> dict:
    audio_bytes = await audio.read()

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file")

    text = transcribe.transcribe(audio_bytes)

    if not text:
        raise HTTPException(status_code=422, detail="No speech detected in audio")

    return {"text": text}


@app.post("/cleanup")
async def cleanup_text(request: CleanupRequest) -> dict:
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Empty text")

    cleaned = await cleanup.cleanup(request.text)
    return {"text": cleaned}
