"""Unit tests for pronunciation normalization (ordinals vs cardinals)."""

from __future__ import annotations

import io
import wave

from normalize import normalize_for_speech
from starlette.testclient import TestClient

from server import app


def is_(text: str) -> str:
    return normalize_for_speech(text, "is")


def en_(text: str) -> str:
    return normalize_for_speech(text, "en")


def main() -> None:
    cases = []

    def check(name: str, got: str, pred, detail: str) -> None:
        ok = bool(pred(got))
        cases.append((name, ok, got, detail))
        print(("PASS" if ok else "FAIL"), name, "=>", got, "| want:", detail)

    got = is_("Þriðjudaginn 12. janúar")
    check("weekday dotted date", got, lambda s: "tólfta janúar" in s, "contains tólfta janúar")

    got = is_("Þriðjudaginn 12 janúar")
    check("weekday bare date", got, lambda s: "tólfta janúar" in s, "contains tólfta janúar")

    got = is_("Þeipjudagin 12 janúar")
    check("typo weekday", got, lambda s: "tólfta janúar" in s, "contains tólfta janúar")

    got = is_("6. febrúar")
    check("standalone 6 nominative", got, lambda s: s.startswith("sjötti") and "sexst" not in s, "sjötti febrúar")

    got = is_("föstudaginn 6. febrúar")
    check("weekday 6 oblique", got, lambda s: "sjötta febrúar" in s and "sexst" not in s, "sjötta febrúar")

    got = is_("Við bíðum í 12 mínútur")
    check("cardinal minutes", got, lambda s: "tólf mínútur" in s and "tólfta" not in s, "tólf mínútur")

    got = is_("12 krónur")
    check("cardinal kronur", got, lambda s: "tólf krónur" in s and "tólfta" not in s, "tólf krónur")

    got = is_("12 manns")
    check("cardinal people", got, lambda s: "tólf manns" in s and "tólfta" not in s, "tólf manns")

    got = is_("Verðið er 19.990 kr.")
    check("thousands and kr", got, lambda s: "nítján þúsund, níu hundruð og níutíu krónur" in s and "nítjánd" not in s, "nítján þúsund, níu hundruð og níutíu krónur")

    got = is_("kl. 13:00")
    check("time on the hour", got, lambda s: s == "klukkan þrettán", "klukkan þrettán")

    got = is_("kl. 13.00")
    check("time dotted", got, lambda s: s == "klukkan þrettán", "klukkan þrettán")

    got = is_("kl. 13:30")
    check("time half hour", got, lambda s: "klukkan þrettán þrjátíu" in s, "klukkan þrettán þrjátíu")

    got = is_("t.d. m.a. o.fl. o.s.frv. þ.e.")
    check(
        "abbreviations",
        got,
        lambda s: all(x in s for x in ("til dæmis", "meðal annars", "og fleira", "og svo framvegis", "það er")),
        "expanded abbreviations",
    )

    got = is_("1. sæti og 6. hæð og 12. fundur")
    check("general ordinals", got, lambda s: "fyrsta sæti" in s and "sjötta hæð" in s and "tólfta fundur" in s, "oblique ordinals")

    got = is_("Þetta er liður 12.")
    check("sentence-final number", got, lambda s: s.endswith("tólf.") and "tólfta" not in s, "tólf.")

    got = is_("Fundurinn er 12. janúar")
    check("nominative after er", got, lambda s: "tólfti janúar" in s, "tólfti janúar")

    got = is_("frá 12. janúar")
    check("oblique after preposition", got, lambda s: "tólfta janúar" in s, "tólfta janúar")

    got = is_("21. mars")
    check("compound nominative", got, lambda s: "tuttugasti og fyrsti mars" in s, "tuttugasti og fyrsti")

    got = is_("mánudaginn 22. apríl")
    check("compound oblique annan", got, lambda s: "tuttugasta og annan apríl" in s, "tuttugasta og annan")


    got = is_("29.900 kr.")
    check("29900 kronur", got, lambda s: "tuttugu og níu þúsund og níu hundruð krónur" in s, "tuttugu og níu þúsund og níu hundruð krónur")

    got = is_("1.500 kr.")
    check("1500 kronur", got, lambda s: "eitt þúsund og fimm hundruð krónur" in s, "eitt þúsund og fimm hundruð krónur")

    got = is_("220.000")
    check("220000", got, lambda s: s == "tvö hundruð og tuttugu þúsund", "tvö hundruð og tuttugu þúsund")

    got = is_("Árið 2026")
    check("2026", got, lambda s: "tvö þúsund tuttugu og sex" in s, "tvö þúsund tuttugu og sex")

    got = is_("Kennitala 280293-xxxx")
    check("kennitala untouched", got, lambda s: "280293-xxxx" in s, "280293-xxxx")

    got = is_("Sími +354 555 1234")
    check("phone untouched", got, lambda s: "+354 555 1234" in s, "+354 555 1234")

    got = en_("Tuesday, January 12")
    check("english month day", got, lambda s: s == "Tuesday, January twelfth", "Tuesday, January twelfth")

    got = en_("January 12th")
    check("english ordinal suffix", got, lambda s: "January twelfth" in s, "January twelfth")

    got = en_("12 January")
    check("english day month", got, lambda s: "twelfth of January" in s, "twelfth of January")

    got = en_("Tuesday, Jan 12")
    check("english short month", got, lambda s: "Jan twelfth" in s, "Jan twelfth")

    got = en_("We waited 12 minutes")
    check("english cardinal", got, lambda s: "12" in s and "twelfth" not in s, "keeps 12")

    got = en_("The price is $12")
    check("english dollars", got, lambda s: "$12" in s and "twelfth" not in s, "keeps $12")

    failed = [c for c in cases if not c[1]]
    if failed:
        raise SystemExit(f"{len(failed)} normalization checks failed")

    client = TestClient(app)
    resp = client.post(
        "/api/tts",
        json={"text": "Þriðjudaginn 12. janúar", "voice": "is_IS-salka-medium", "rate": 1.0},
    )
    assert resp.status_code == 200, resp.text
    data = resp.content
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    with wave.open(io.BytesIO(data), "rb") as wf:
        dur = wf.getnframes() / float(wf.getframerate())
    assert dur > 0.6, dur
    print(f"SYNTH OK: Þriðjudaginn 12. janúar | {len(data):,} bytes | {dur:.2f}s")
    print(f"ALL {len(cases)} NORMALIZATION CHECKS PASSED")


if __name__ == "__main__":
    main()
