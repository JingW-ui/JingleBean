#!/usr/bin/env python3
"""Synthesize the brand voice lines (welcome / outro) with Doubao TTS 3.0 (团子 3.0).

Reads text from episode.json:
  episode.json: hook_tts / title_tts 为实际送去 TTS 的读法（数字必须写成小写英文单词，
  例如 2027 → "twenty seven"，不要写 "2027" 或 "twenty-seven"，否则逐词对齐会把数字
  压成 ~30ms，导致截断句尾）；未填时退回 hook_en / title_en（若含数字，请务必填写）。

Outputs audio_brand/welcome_p1_hook.*, welcome_p2_topic.*, welcome_p3_title.*, outro.*，
并自动调用 build_welcome.py 生成 welcome.mp3 + welcome.meta.json。
"""
import base64, json, os, sys, time, uuid, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "audio_brand")
API = "https://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice}/streaming"
KEY = os.environ.get("TTS_API_KEY", "")
VOICE = "multi_female_tuanzi_v3_uranus_bigtts"
SPEED = 1.06


def synth(voice, text, speed=1.0):
    payload = {
        "text": text, "model_id": "doubao-seed-tts-3.0", "language_code": "en", "enable_subtitle": True,
        "output_format": {"format": "mp3", "sample_rate": 48000, "bit_rate": 160000},
        "voice_settings": {"speed": speed, "volume": 1.0, "pitch": 0},
    }
    req = urllib.request.Request(API.format(voice=voice), data=json.dumps(payload, ensure_ascii=False).encode(), method="POST",
                                 headers={"X-Api-Key": KEY, "Content-Type": "application/json", "X-Request-Id": uuid.uuid4().hex})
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


def phrases_from_episode(cfg):
    hook_tts = cfg.get("hook_tts") or cfg["hook_en"]
    title_tts = cfg.get("title_tts") or cfg["title_en"]
    if any(ch.isdigit() for ch in hook_tts + title_tts):
        print("[WARN] hook_tts/title_tts 仍包含数字，TTS 逐词对齐可能把数字压成 30ms；建议写成小写英文单词。", flush=True)
    return {
        "welcome_p1_hook": (" ".join(hook_tts.split()), SPEED),
        "welcome_p2_topic": ("Today's topic", 1.0),
        "welcome_p3_title": (" ".join(title_tts.split()), SPEED),
        "outro": (cfg.get("outro_voice") or "See you next time.", 1.0),
    }


def main():
    if not KEY:
        sys.exit("TTS_API_KEY required")
    cfg = json.load(open(os.path.join(BASE, "episode.json"), encoding="utf-8"))
    PHRASES = phrases_from_episode(cfg)
    os.makedirs(OUT, exist_ok=True)
    for tag, (text, speed) in PHRASES.items():
        for attempt in range(4):
            try:
                a, raw = synth(VOICE, text, speed)
                open(os.path.join(OUT, f"{tag}.mp3"), "wb").write(a)
                open(os.path.join(OUT, f"{tag}.jsonl"), "w", encoding="utf-8").write(raw)
                evs = [json.loads(l) for l in raw.splitlines() if l.strip()]
                words = [w for e in evs if e.get("event") == "alignment" for w in e["words"]]
                print(f"{tag}: bytes={len(a)} words={[(w['word'], round(w['startTime'], 2), round(w['endTime'], 2), round(w.get('confidence', 0), 2)) for w in words]}")
                break
            except Exception as e:
                print(f"{tag} attempt {attempt + 1} failed: {e}"); time.sleep(2 ** (attempt + 1))
        else:
            sys.exit(f"failed {tag}")
        time.sleep(0.3)
    if all(os.path.exists(os.path.join(OUT, f"welcome_p{i}_{n}.mp3")) for i, n in [(1, "hook"), (2, "topic"), (3, "title")]) and os.path.exists(os.path.join(BASE, "build_welcome.py")):
        sys.path.insert(0, BASE)
        import build_welcome
        build_welcome.main()


if __name__ == "__main__":
    main()
