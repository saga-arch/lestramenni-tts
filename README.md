# Lestramenni Sovereign TTS (Piper)

100% self-hosted, open-source Icelandic and English text-to-speech HTTP server for [Lestramenni](https://rekstrarlausnir.is/lestramenni/).
Zero external API keys and zero Microsoft/Azure dependencies.

## Voices (2 Icelandic + 2 English)

| ID | Name | Language | Source Model |
|---|---|---|---|
| `is_IS-salka-medium` | Salka | Icelandic | `rhasspy/piper-voices` |
| `is_IS-steinn-medium` | Steinn | Icelandic | `rhasspy/piper-voices` |
| `en_US-amy-medium` | Mia | English | `rhasspy/piper-voices` |
| `en_US-ryan-medium` | Milo | English | `rhasspy/piper-voices` |

## Endpoints

- `GET /health` — service status and available voices
- `GET /voices` — voice catalog
- `POST /api/tts` (alias `POST /api/speak`) — JSON `{ "text": "...", "voice": "is_IS-salka-medium", "rate": 1.0 }` → `audio/wav`

## Memory design

Keeps at most one ONNX voice loaded in RAM at a time (evicting and running `gc.collect()` on voice switch) so peak memory stays comfortably below Render's 512 MB free tier limit.

## Local run

```bash
python download_models.py
uvicorn server:app --host 0.0.0.0 --port 8080
```
