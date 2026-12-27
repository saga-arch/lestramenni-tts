"""Download all 4 verified Piper ONNX voice models for Lestramenni."""

from __future__ import annotations

import shutil
import sys
import urllib.request
from pathlib import Path

from voices import VOICES, download_urls, model_paths, models_dir

MIN_ONNX_BYTES = 10_000_000
MIN_JSON_BYTES = 500


def fetch_file(url: str, dest: Path, min_bytes: int) -> None:
    if dest.exists() and dest.stat().st_size >= min_bytes:
        print(f"[ok] {dest.name} ({dest.stat().st_size:,} bytes) already present")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"[dl] {url} -> {dest.name}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Lestramenni-Piper-TTS/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp, tmp.open("wb") as out:
        shutil.copyfileobj(resp, out, length=1024 * 256)
    size = tmp.stat().st_size
    if size < min_bytes:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"Downloaded {dest.name} too small ({size} bytes)")
    tmp.replace(dest)
    print(f"[done] {dest.name} ({size:,} bytes)", flush=True)


def ensure_all_models() -> None:
    models_dir().mkdir(parents=True, exist_ok=True)
    for spec in VOICES:
        onnx_path, cfg_path = model_paths(spec["id"])
        onnx_url, cfg_url = download_urls(spec)
        fetch_file(onnx_url, onnx_path, MIN_ONNX_BYTES)
        fetch_file(cfg_url, cfg_path, MIN_JSON_BYTES)


if __name__ == "__main__":
    try:
        ensure_all_models()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
