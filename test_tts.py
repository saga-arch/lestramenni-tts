"""Automated verification of all 4 Piper voices, WAV integrity, CORS, and peak RAM."""

from __future__ import annotations

import io
import resource
import wave

from starlette.testclient import TestClient

from server import app

TESTS = [
    ("is_IS-salka-medium", "Góðan daginn. Lestramenni les þennan texta upphátt á íslensku.", 1.0),
    ("is_IS-steinn-medium", "Fundurinn verður haldinn þriðjudaginn 12. janúar klukkan 18.", 1.0),
    ("en_US-amy-medium", "Good day. Lestramenni reads your letters and documents aloud clearly.", 1.0),
    ("en_US-ryan-medium", "This sovereign voice runs locally with zero external dependencies.", 1.15),
]


def main() -> None:
    client = TestClient(app)

    r = client.get("/health")
    assert r.status_code == 200, r.text
    h = r.json()
    assert h["ok"] is True and h["engine"] == "piper-sovereign", h
    assert len(h["voices"]) == 4, h
    print("HEALTH OK:", h)

    r = client.get("/voices")
    assert r.status_code == 200, r.text
    v = r.json()
    assert len(v["voices"]) == 4 and all(x["ready"] for x in v["voices"]), v
    assert [x["name"] for x in v["voices"]] == ["Hún", "Hann", "Her", "Him"], v
    print("VOICES OK:", [(x["id"], x["name"], x["lang"]) for x in v["voices"]])

    # Check CORS header for rekstrarlausnir.is
    r_cors = client.options(
        "/api/tts",
        headers={
            "Origin": "https://rekstrarlausnir.is",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert r_cors.status_code == 200, r_cors.status_code
    assert r_cors.headers.get("access-control-allow-origin") == "https://rekstrarlausnir.is", dict(r_cors.headers)
    print("CORS OK: https://rekstrarlausnir.is")

    for voice_id, text, rate in TESTS:
        resp = client.post("/api/tts", json={"text": text, "voice": voice_id, "rate": rate})
        assert resp.status_code == 200, f"{voice_id}: {resp.status_code} {resp.text}"
        assert resp.headers["content-type"].startswith("audio/wav"), resp.headers
        data = resp.content
        assert data[:4] == b"RIFF" and data[8:12] == b"WAVE", f"{voice_id}: bad WAV header"
        with wave.open(io.BytesIO(data), "rb") as wf:
            frames = wf.getnframes()
            sr = wf.getframerate()
            ch = wf.getnchannels()
            dur = frames / float(sr)
        assert dur > 1.0, f"{voice_id}: duration too short ({dur:.2f}s)"
        rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
        print(f"SYNTH OK: {voice_id} | {len(data):,} bytes | {dur:.2f}s | {sr}Hz {ch}ch | peak RSS {rss_mb:.1f} MB")

    # Verify /api/speak alias + legacy voice alias
    resp_alias = client.post("/api/speak", json={"text": "Halló heimur.", "voice": "is-IS-GudrunNeural", "rate": 0.9})
    assert resp_alias.status_code == 200 and resp_alias.headers.get("x-voice-id") == "is_IS-salka-medium"
    print("ALIAS OK: /api/speak + legacy voice id -> is_IS-salka-medium")

    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"FINAL PEAK RSS: {peak_mb:.1f} MB (limit 512 MB)")
    assert peak_mb < 450.0, f"Peak RSS too high: {peak_mb:.1f} MB"


if __name__ == "__main__":
    main()
