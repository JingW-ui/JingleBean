#!/usr/bin/env python3
"""Synthesize each sentence of script.json with Doubao TTS 3.0 (HTTP streaming API).

Saves audio/sXX.mp3 + audio/sXX.jsonl (raw events incl. word alignment).
"""
import base64
import json
import os
import sys
import time
import urllib.request
import urllib.error

BASE = os.path.dirname(os.path.abspath(__file__))
API = "https://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice}/streaming"
KEY = os.environ.get("TTS_API_KEY", "")


def synthesize(voice: str, text: str, language: str = "en"):
    url = API.format(voice=voice)
    payload = {
        "text": text,
        "model_id": "doubao-seed-tts-3.0",
        "language_code": language,
        "enable_subtitle": True,
        "output_format": {"format": "mp3", "sample_rate": 48000, "bit_rate": 160000},
        "voice_settings": {"speed": 1.0, "volume": 1.0, "pitch": 0},
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={"X-Api-Key": KEY, "Content-Type": "application/json",
                 "X-Request-Id": __import__("uuid").uuid4().hex},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        raw = resp.read().decode("utf-8")
    events = []
    audio = bytearray()
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        ev = json.loads(line)
        events.append(ev)
        if ev.get("event") == "audio":
            audio.extend(base64.b64decode(ev["audio"]))
        elif ev.get("event") == "error":
            raise RuntimeError(f"API error event: {ev}")
    return bytes(audio), raw


def main():
    if not KEY:
        sys.exit("TTS_API_KEY env var is required")
    with open(os.path.join(BASE, "script.json"), encoding="utf-8") as f:
        script = json.load(f)
    voice = script["voice_id"]
    items = []
    idx = 0
    for p in script["paragraphs"]:
        for s in p["sentences"]:
            idx += 1
            items.append((idx, p["para"], s["en"], s["zh"]))

    only = None
    if len(sys.argv) > 1 and sys.argv[1] == "--only":
        only = {int(x) for x in sys.argv[2].split(",")}

    for idx, para, en, zh in items:
        if only and idx not in only:
            continue
        mp3_path = os.path.join(BASE, "audio", f"s{idx:02d}.mp3")
        jsonl_path = os.path.join(BASE, "audio", f"s{idx:02d}.jsonl")
        meta_path = os.path.join(BASE, "audio", f"s{idx:02d}.meta.json")
        if os.path.exists(mp3_path) and os.path.exists(meta_path) and not only:
            print(f"s{idx:02d} cached")
            continue
        for attempt in range(4):
            try:
                t0 = time.time()
                audio, raw = synthesize(voice, en)
                with open(mp3_path, "wb") as f:
                    f.write(audio)
                with open(jsonl_path, "w", encoding="utf-8") as f:
                    f.write(raw)
                align = [e for e in map(json.loads, raw.splitlines()) if e.get("event") == "alignment"]
                final = [e for e in map(json.loads, raw.splitlines()) if e.get("event") == "final"]
                words = []
                for a in align:
                    words.extend(a.get("words", []))
                meta = {
                    "idx": idx, "para": para, "en": en, "zh": zh,
                    "bytes": len(audio),
                    "align_text": [a.get("text") for a in align],
                    "words": words,
                    "usage": (final[-1].get("usage") if final else None),
                    "elapsed": round(time.time() - t0, 2),
                }
                with open(meta_path, "w", encoding="utf-8") as f:
                    json.dump(meta, f, ensure_ascii=False, indent=1)
                n_words = len(words)
                first = words[0]["startTime"] if words else None
                last = words[-1]["endTime"] if words else None
                print(f"s{idx:02d} p{para} ok chars={len(en)} bytes={len(audio)} words={n_words} "
                      f"first={first} last={last} usage={meta['usage']} t={meta['elapsed']}s")
                break
            except Exception as e:  # noqa: BLE001
                wait = 2 ** attempt * 2
                print(f"s{idx:02d} attempt {attempt+1} failed: {e}; retry in {wait}s", flush=True)
                time.sleep(wait)
        else:
            sys.exit(f"failed on sentence {idx}")
        time.sleep(0.25)


if __name__ == "__main__":
    main()