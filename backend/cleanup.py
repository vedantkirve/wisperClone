import asyncio
import os
import httpx

_OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://ollama:11434")
_OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:1b")

_PROMPT = """\
Clean up this speech transcript. Remove filler words (um, uh, like, you know), \
fix grammar, and add proper punctuation. Return only the cleaned text, no explanation.

Transcript: {text}

Cleaned:"""


async def ensure_model_ready() -> None:
    """
    Called once at startup. Waits for ollama to be reachable,
    then pulls the model if it isn't already cached.
    """
    print(f"[cleanup] waiting for ollama at {_OLLAMA_HOST}...")

    async with httpx.AsyncClient() as client:
        # Retry until ollama is up (docker depends_on only checks health, not model availability)
        for attempt in range(30):
            try:
                await client.get(f"{_OLLAMA_HOST}/api/tags", timeout=2.0)
                break
            except Exception:
                await asyncio.sleep(2)
                print(f"[cleanup] ollama not ready yet, retrying ({attempt + 1}/30)...")

        print(f"[cleanup] pulling {_OLLAMA_MODEL} (skipped if already cached)...")
        # stream=False makes this a single blocking call instead of a stream of progress events
        await client.post(
            f"{_OLLAMA_HOST}/api/pull",
            json={"name": _OLLAMA_MODEL, "stream": False},
            timeout=300.0,  # 5 min — first pull downloads ~800MB
        )
        print(f"[cleanup] {_OLLAMA_MODEL} ready")


async def cleanup(text: str) -> str:
    prompt = _PROMPT.format(text=text)

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{_OLLAMA_HOST}/api/generate",
            json={"model": _OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=30.0,
        )
        response.raise_for_status()

    result: str = response.json()["response"].strip()
    print(f"[cleanup] result: {result[:100]}")
    return result
