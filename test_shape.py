"""Verify style, softness, emphasis, and energy produce valid shaped WAVs."""

from __future__ import annotations

import io
import resource
import wave

from starlette.testclient import TestClient

from server import app, shape_params

CASES = [
    {"style": "formal", "softness": 0, "emphasis": 0, "energy": 0},
    {"style": "friendly", "softness": 2, "emphasis": -1, "energy": -2},
    {"style": "informal", "softness": -2, "emphasis": 2, "energy": 2},
    {"style": "formal", "softness": 1, "emphasis": 1, "energy": -1},
]


def wav_info(data: bytes) -> tuple[float, int]:
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    with wave.open(io.BytesIO(data), "rb") as wf:
        dur = wf.getnframes() / float(wf.getframerate())
        frames = wf.readframes(wf.getnframes())
    return dur, len(frames)


def main() -> None:
    formal = shape_params("formal", 0, 0, 0, 1.0)
    friendly = shape_params("friendly", 2, 0, 0, 1.0)
    energetic = shape_params("informal", 0, 2, 2, 1.0)
    assert formal["noise_scale"] < friendly["noise_scale"] or formal["length_scale"] != friendly["length_scale"]
    assert friendly["warmth"] > formal["warmth"]
    assert energetic["length_scale"] < formal["length_scale"]
    print("SHAPE MAP OK", {"formal": formal, "friendly_soft": friendly, "informal_energy": energetic})

    client = TestClient(app)
    text = "Þriðjudaginn 12. janúar lesum við þennan texta rólega."
    outputs = []
    for case in CASES:
        payload = {"text": text, "voice": "is_IS-salka-medium", "rate": 1.0, **case}
        resp = client.post("/api/tts", json=payload)
        assert resp.status_code == 200, resp.text
        assert resp.headers["content-type"].startswith("audio/wav")
        dur, pcm = wav_info(resp.content)
        assert dur > 0.8, dur
        outputs.append((case, len(resp.content), round(dur, 2), resp.content))
        print(f"SHAPE SYNTH OK {case} | {len(resp.content):,} bytes | {dur:.2f}s | pcm {pcm}")

    # Different shaping should not produce identical audio.
    assert outputs[0][3] != outputs[1][3], "formal and soft friendly audio were identical"
    assert outputs[1][3] != outputs[2][3], "soft friendly and energetic informal audio were identical"

    en = client.post(
        "/api/tts",
        json={
            "text": "Tuesday, January 12. Please review the invoice.",
            "voice": "en_US-amy-medium",
            "rate": 1.0,
            "style": "formal",
            "softness": -1,
            "emphasis": 2,
            "energy": 1,
        },
    )
    assert en.status_code == 200
    dur, _ = wav_info(en.content)
    assert dur > 0.8
    print(f"EN SHAPE OK | {len(en.content):,} bytes | {dur:.2f}s")

    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"PEAK RSS {peak_mb:.1f} MB")
    assert peak_mb < 450.0, peak_mb


if __name__ == "__main__":
    main()
