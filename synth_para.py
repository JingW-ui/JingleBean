#!/usr/bin/env python3
"""Synthesize each paragraph (with all its sentences) as one Doubao TTS 3.0 stream.

Outputs audio_para/pXX.mp3 + .jsonl + .meta.json (word-level alignment).
Usage: TTS_API_KEY=... python3 synth_para.py [--only 1,4]
"""
import base64, json, os, sys, time, uuid, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "audio_para")
API = "https://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice}/streaming"
KEY = os.environ.get("TTS_API_KEY", "")


def synth(voice, text):
    payload = {
        "text": text, "model_id": "doubao-seed-tts-3.0", "language_code": "en",
        "enable_subtitle": True,
        "output_format": {"format": "mp3", "sample_rate": 48000, "bit_rate": 160000},
        "voice_settings": {"speed": 1.0, "volume": 1.0, "pitch": 0},
    }
    req = urllib.request.Request(API.format(voice=voice), data=json.dumps(payload, ensure_ascii=False).encode(),
                                 method="POST", headers={"X-Api-Key": KEY, "Content-Type": "application/json",
                                                         "X-Request-Id": uuid.uuid4().hex})
    raw = urllib.request.urlopen(req, timeout=180).read().decode("utf-8")
    audio = bytearray(); evs = []
    for line in raw.splitlines():
        if line.strip():
            e = json.loads(line); evs.append(e)
            if e.get("event") == "audio":
                audio.extend(base64.b64decode(e["audio"]))
            elif e.get("event") == "error":
                raise RuntimeError(str(e))
    return bytes(audio), raw


def main():
    if not KEY:
        sys.exit("TTS_API_KEY required")
    os.makedirs(OUT, exist_ok=True)
    sc = json.load(open(os.path.join(BASE, "script.json"), encoding="utf-8"))
    only = None
    if len(sys.argv) > 2 and sys.argv[1] == "--only":
        only = {int(x) for x in sys.argv[2].split(",")}
    for p in sc["paragraphs"]:
        pn = p["para"]
        if only and pn not in only:
            continue
        text = " ".join(s["en"] for s in p["sentences"])
        for attempt in range(4):
            try:
                a, raw = synth(sc["voice_id"], text)
                open(os.path.join(OUT, f"p{pn:02d}.mp3"), "wb").write(a)
                open(os.path.join(OUT, f"p{pn:02d}.jsonl"), "w", encoding="utf-8").write(raw)
                evs = [json.loads(l) for l in raw.splitlines() if l.strip()]
                words = [w for e in evs if e.get("event") == "alignment" for w in e.get("words", [])]
                fin = [e for e in evs if e.get("event") == "final"]
                meta = {"para": pn, "bytes": len(a), "text": text, "words": words,
                        "usage": fin[-1].get("usage") if fin else None}
                json.dump(meta, open(os.path.join(OUT, f"p{pn:02d}.meta.json"), "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
                print(f"p{pn:02d} ok chars={len(text)} bytes={len(a)} words={len(words)} usage={meta['usage']}", flush=True)
                break
            except Exception as e:
                print(f"p{pn:02d} attempt {attempt+1} failed: {e}", flush=True); time.sleep(2 ** (attempt + 1))
        else:
            sys.exit(f"failed paragraph {pn}")
        time.sleep(0.3)


if __name__ == "__main__":
    main()
