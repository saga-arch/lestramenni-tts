"""Verified open-source Piper ONNX voice catalog for Lestramenni (2 IS + 2 EN)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, TypedDict

HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"


class VoiceSpec(TypedDict):
    id: str
    name: str
    lang: str
    gender: str
    hf_path: str


VOICES: List[VoiceSpec] = [
    {
        "id": "is_IS-salka-medium",
        "name": "Hún",
        "lang": "is",
        "gender": "female",
        "hf_path": "is/is_IS/salka/medium/is_IS-salka-medium.onnx",
    },
    {
        "id": "is_IS-steinn-medium",
        "name": "Hann",
        "lang": "is",
        "gender": "male",
        "hf_path": "is/is_IS/steinn/medium/is_IS-steinn-medium.onnx",
    },
    {
        "id": "en_US-amy-medium",
        "name": "Her",
        "lang": "en",
        "gender": "female",
        "hf_path": "en/en_US/amy/medium/en_US-amy-medium.onnx",
    },
    {
        "id": "en_US-ryan-medium",
        "name": "Him",
        "lang": "en",
        "gender": "male",
        "hf_path": "en/en_US/ryan/medium/en_US-ryan-medium.onnx",
    },
]

VOICES_BY_ID: Dict[str, VoiceSpec] = {v["id"]: v for v in VOICES}

ALIASES: Dict[str, str] = {
    "hun": "is_IS-salka-medium",
    "hún": "is_IS-salka-medium",
    "hann": "is_IS-steinn-medium",
    "her": "en_US-amy-medium",
    "him": "en_US-ryan-medium",
    "salka": "is_IS-salka-medium",
    "is-is-gudrunneural": "is_IS-salka-medium",
    "gudrun": "is_IS-salka-medium",
    "steinn": "is_IS-steinn-medium",
    "is-is-gunnarneural": "is_IS-steinn-medium",
    "gunnar": "is_IS-steinn-medium",
    "mia": "en_US-amy-medium",
    "amy": "en_US-amy-medium",
    "en-us-avaneural": "en_US-amy-medium",
    "milo": "en_US-ryan-medium",
    "ryan": "en_US-ryan-medium",
    "en-us-andrewneural": "en_US-ryan-medium",
}

DEFAULT_VOICE_ID = "is_IS-salka-medium"


def models_dir() -> Path:
    return Path(os.environ.get("PIPER_MODELS_DIR", Path(__file__).resolve().parent / "models"))


def resolve_voice_id(requested: str | None) -> str:
    if not requested:
        return DEFAULT_VOICE_ID
    raw = str(requested).strip()
    if raw in VOICES_BY_ID:
        return raw
    low = raw.lower()
    if low in ALIASES:
        return ALIASES[low]
    for vid in VOICES_BY_ID:
        if vid.lower() == low:
            return vid
    return DEFAULT_VOICE_ID


def model_paths(voice_id: str) -> tuple[Path, Path]:
    base = models_dir()
    onnx_path = base / f"{voice_id}.onnx"
    cfg_path = base / f"{voice_id}.onnx.json"
    return onnx_path, cfg_path


def download_urls(spec: VoiceSpec) -> tuple[str, str]:
    onnx_url = f"{HF_BASE}/{spec['hf_path']}"
    cfg_url = f"{HF_BASE}/{spec['hf_path']}.json"
    return onnx_url, cfg_url
