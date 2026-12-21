#!/usr/bin/env python3
"""Synthesize Part 2 (10 long-sentence explanations + summary + closing) with Doubao TTS 3.0.

English sentences / chunks use language_code=en, Chinese explanations use language_code=zh,
all with the same host voice (团子 3.0). We do NOT rely on alignment here; every clip is one
self-contained phrase, and build_part2.py places clips on the timeline with fixed beats.
"""
import base64, json, os, subprocess, sys, time, uuid, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "audio_part2")
API = "https://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice}/streaming"
KEY = os.environ.get("TTS_API_KEY", "")
VOICE = "multi_female_tuanzi_v3_uranus_bigtts"


def synth(text, lang, speed, dst):
    payload = {
        "text": text, "model_id": "doubao-seed-tts-3.0", "language_code": lang,
        "enable_subtitle": True,
        "output_format": {"format": "mp3", "sample_rate": 48000, "bit_rate": 160000},
        "voice_settings": {"speed": speed, "volume": 1.0, "pitch": 0},
    }
    req = urllib.request.Request(API.format(voice=VOICE), data=json.dumps(payload, ensure_ascii=False).encode(),
                                 method="POST", headers={"X-Api-Key": KEY, "Content-Type": "application/json",
                                                         "X-Request-Id": uuid.uuid4().hex})
    raw = urllib.request.urlopen(req, timeout=180).read().decode("utf-8")
    audio = bytearray()
    for line in raw.splitlines():
        if line.strip():
            e = json.loads(line)
            if e.get("event") == "audio":
                audio.extend(base64.b64decode(e["audio"]))
            elif e.get("event") == "error":
                raise RuntimeError(str(e))
    open(dst, "wb").write(bytes(audio))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=nw=1:nk=1", dst], capture_output=True, text=True, check=True).stdout.strip())
    return dur, bytes(audio), raw


def main():
    if not KEY:
        sys.exit("TTS_API_KEY required")
    os.makedirs(OUT, exist_ok=True)
    sc = json.load(open(os.path.join(BASE, "part2_script.json"), encoding="utf-8"))
    sp = sc["speeds"]
    jobs = []
    for it in sc["items"]:
        k = it["id"]
        jobs.append((f"{k:02d}_en_full", it["en_full"], "en", sp["en_full"]))
        jobs.append((f"{k:02d}_zh", it["zh"], "zh", sp["zh"]))
        jobs.append((f"{k:02d}_en_chunk", it["en_chunk"], "en", sp["en_chunk"]))
    jobs.append(("summary_zh", sc["summary"]["zh"], "zh", sp["summary"]))
    jobs.append(("closing_en", sc["summary"]["closing_en"], "en", sp["closing"]))

    meta = {}
    for tag, text, lang, speed in jobs:
        dst = os.path.join(OUT, f"{tag}.mp3")
        for attempt in range(4):
            try:
                dur, raw_audio, raw = synth(text, lang, speed, dst)
                open(os.path.join(OUT, f"{tag}.jsonl"), "w", encoding="utf-8").write(raw)
                meta[tag] = {"lang": lang, "speed": speed, "dur": round(dur, 4), "chars": len(text)}
                print(f"{tag:14s} {lang} {speed:.2f}  dur={dur:6.2f}s  chars={len(text)}", flush=True)
                break
            except Exception as e:
                print(f"{tag} attempt {attempt+1} failed: {e}", flush=True)
                time.sleep(2 ** (attempt + 1))
        else:
            sys.exit(f"failed {tag}")
        time.sleep(0.25)
    json.dump(meta, open(os.path.join(OUT, "part2_tts_meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("done", len(jobs), "clips")


if __name__ == "__main__":
    main()
