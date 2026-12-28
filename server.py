"""Sovereign self-hosted Piper TTS HTTP service for Lestramenni (zero external APIs)."""

from __future__ import annotations

import array
import gc
import io
import os
import threading
import wave
from typing import Optional

import anyio
from piper_tts.config import SynthesisConfig
from piper_tts.voice import PiperVoice
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from download_models import fetch_file, MIN_JSON_BYTES, MIN_ONNX_BYTES
from normalize import normalize_for_speech
from voices import VOICES, VOICES_BY_ID, download_urls, model_paths, resolve_voice_id

MAX_TEXT_LEN = 2000

_lock = threading.Lock()
_loaded_id: Optional[str] = None
_loaded_voice: Optional[PiperVoice] = None


def _ensure_model_files(voice_id: str) -> tuple[str, str]:
    spec = VOICES_BY_ID[voice_id]
    onnx_path, cfg_path = model_paths(voice_id)
    if not onnx_path.exists() or not cfg_path.exists():
        onnx_url, cfg_url = download_urls(spec)
        fetch_file(onnx_url, onnx_path, MIN_ONNX_BYTES)
        fetch_file(cfg_url, cfg_path, MIN_JSON_BYTES)
    return str(onnx_path), str(cfg_path)


def _get_voice(voice_id: str) -> PiperVoice:
    """Keep at most 1 ONNX voice model in memory so peak RAM stays well below 512 MB."""
    global _loaded_id, _loaded_voice
    if _loaded_voice is not None and _loaded_id == voice_id:
        return _loaded_voice
    _loaded_voice = None
    _loaded_id = None
    gc.collect()
    onnx_path, cfg_path = _ensure_model_files(voice_id)
    voice = PiperVoice.load(onnx_path, config_path=cfg_path, use_cuda=False)
    _loaded_voice = voice
    _loaded_id = voice_id
    return voice


STYLE_PRESETS = {
    "friendly": {"length": 1.04, "noise": 0.95, "noise_w": 1.06, "warmth": 0.18},
    "informal": {"length": 0.96, "noise": 1.04, "noise_w": 1.08, "warmth": 0.04},
    "formal": {"length": 1.07, "noise": 0.86, "noise_w": 0.88, "warmth": 0.08},
}


def _clamp_step(value: object) -> int:
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        return 0
    return max(-2, min(2, n))


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def shape_params(style: str, softness: int, emphasis: int, energy: int, rate: float) -> dict:
    preset = STYLE_PRESETS.get(style, STYLE_PRESETS["friendly"])
    length = (1.0 / rate) * preset["length"] * (1.0 - 0.045 * energy) * (1.0 + 0.02 * softness)
    noise = 0.667 * preset["noise"] * (1.0 - 0.07 * softness)
    noise_w = 0.8 * preset["noise_w"] * (1.0 + 0.09 * emphasis)
    warmth = preset["warmth"] + 0.16 * softness
    volume = 1.0 + 0.05 * energy
    return {
        "length_scale": _clamp(length, 0.62, 1.7),
        "noise_scale": _clamp(noise, 0.28, 0.95),
        "noise_w_scale": _clamp(noise_w, 0.35, 1.15),
        "warmth": _clamp(warmth, 0.0, 0.7),
        "volume": _clamp(volume, 0.82, 1.16),
    }


def _warm_pcm(wav_bytes: bytes, warmth: float, volume: float) -> bytes:
    """Gentle one-pole low-pass for softness, plus a small energy gain."""
    if warmth <= 0.02 and abs(volume - 1.0) < 0.01:
        return wav_bytes
    with wave.open(io.BytesIO(wav_bytes), "rb") as src:
        channels = src.getnchannels()
        width = src.getsampwidth()
        rate = src.getframerate()
        frames = src.readframes(src.getnframes())
    if width != 2 or channels != 1:
        return wav_bytes
    samples = array.array("h")
    samples.frombytes(frames)
    if warmth > 0.02:
        alpha = _clamp(1.0 - warmth * 0.55, 0.42, 0.98)
        prev = float(samples[0]) if samples else 0.0
        for i, sample in enumerate(samples):
            prev = prev + alpha * (float(sample) - prev)
            samples[i] = int(max(-32768, min(32767, round(prev))))
    if abs(volume - 1.0) >= 0.01:
        for i, sample in enumerate(samples):
            samples[i] = int(max(-32768, min(32767, round(sample * volume))))
    out = io.BytesIO()
    with wave.open(out, "wb") as dst:
        dst.setnchannels(1)
        dst.setsampwidth(2)
        dst.setframerate(rate)
        dst.writeframes(samples.tobytes())
    return out.getvalue()


def synthesize_sync(
    text: str,
    voice_id: str,
    rate: float,
    style: str = "friendly",
    softness: int = 0,
    emphasis: int = 0,
    energy: int = 0,
) -> bytes:
    shaped = shape_params(style, softness, emphasis, energy, rate)
    syn_config = SynthesisConfig(
        length_scale=shaped["length_scale"],
        noise_scale=shaped["noise_scale"],
        noise_w_scale=shaped["noise_w_scale"],
        normalize_audio=True,
    )
    with _lock:
        voice = _get_voice(voice_id)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            voice.synthesize_wav(text, wf, syn_config=syn_config)
        wav_bytes = buf.getvalue()
    return _warm_pcm(wav_bytes, shaped["warmth"], shaped["volume"])


async def health(_request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "ok": True,
            "engine": "piper-sovereign",
            "voices": [v["id"] for v in VOICES],
            "loaded_voice": _loaded_id,
        }
    )


async def list_voices(_request: Request) -> JSONResponse:
    items = []
    for v in VOICES:
        onnx_path, cfg_path = model_paths(v["id"])
        items.append(
            {
                "id": v["id"],
                "name": v["name"],
                "lang": v["lang"],
                "gender": v["gender"],
                "ready": onnx_path.exists() and cfg_path.exists(),
            }
        )
    return JSONResponse({"engine": "piper-sovereign", "voices": items})


async def tts_endpoint(request: Request) -> Response:
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    if not isinstance(payload, dict):
        return JSONResponse({"error": "Body must be a JSON object"}, status_code=400)

    text = str(payload.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": "Missing text"}, status_code=400)
    if len(text) > MAX_TEXT_LEN:
        return JSONResponse({"error": f"Text exceeds {MAX_TEXT_LEN} characters"}, status_code=400)

    voice_id = resolve_voice_id(payload.get("voice"))
    try:
        rate = float(payload.get("rate", 1.0))
    except (TypeError, ValueError):
        rate = 1.0
    rate = max(0.65, min(1.5, rate))

    lang = "en" if voice_id.startswith("en_") else "is"
    spoken = normalize_for_speech(text, lang)

    style = str(payload.get("style") or "friendly").strip().lower()
    if style not in STYLE_PRESETS:
        style = "friendly"
    softness = _clamp_step(payload.get("softness", 0))
    emphasis = _clamp_step(payload.get("emphasis", 0))
    energy = _clamp_step(payload.get("energy", 0))

    try:
        wav_bytes = await anyio.to_thread.run_sync(
            synthesize_sync, spoken, voice_id, rate, style, softness, emphasis, energy
        )
    except Exception as exc:
        return JSONResponse({"error": f"Synthesis failed: {exc}"}, status_code=500)

    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={
            "Cache-Control": "no-store",
            "X-Voice-Id": voice_id,
            "X-Engine": "piper-sovereign",
        },
    )


app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/voices", list_voices, methods=["GET"]),
        Route("/api/tts", tts_endpoint, methods=["POST"]),
        Route("/api/speak", tts_endpoint, methods=["POST"]),
    ]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://rekstrarlausnir.is",
        "https://www.rekstrarlausnir.is",
        "https://alltmenni.app",
        "https://www.alltmenni.app",
    ],
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    max_age=86400,
)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
