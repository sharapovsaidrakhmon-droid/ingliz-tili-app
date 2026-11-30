"""Make the pronunciation audio for lessons/packs: build/audio/<id>.json (slug -> base64 MP3).

  python3 tools/make_audio.py p11          only the listed ids (what a weekly pack needs)
  python3 tools/make_audio.py --all        every lesson, pack and the alphabet

Voice: Kokoro-82M (af_heart, male lines am_michael), speed 0.9, MP3 48 kbit/s — the same as all existing audio.
Run tools/setup.sh first (installs kokoro-onnx and downloads the model into $TTS_DIR, default ~/.cache/ingliz-tts).
"""
import base64, hashlib, json, os, subprocess, sys
import numpy as np
from kokoro_onnx import Kokoro
from common import BUILD, load_course, slug, speakable

TTS = os.environ.get("TTS_DIR", os.path.expanduser("~/.cache/ingliz-tts"))
OUT = os.path.join(BUILD, "audio")
CACHE = os.path.join(BUILD, "cache")
VOICE, MALE, SPEED = "af_heart", "am_michael", 0.9
PHON = {"Excuse me": "ɪkskjˈuːz mˌiː"}   # text -> phonemes override (fixes a wrong default reading)
TEXT = {"OK": "Okay"}                      # text -> what to feed the TTS

os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True)
k = Kokoro(os.path.join(TTS, "kokoro-v1.0.onnx"), os.path.join(TTS, "voices-v1.0.bin"))


def mp3(text, voice=None):
    voice = voice or VOICE
    h = hashlib.sha1(f"{voice}|{SPEED}|{text}".encode()).hexdigest()[:16]
    p = os.path.join(CACHE, h + ".mp3")
    if not os.path.exists(p):
        if text in PHON:
            s, sr = k.create(PHON[text], voice=voice, speed=SPEED, lang="en-us", is_phonemes=True)
        else:
            s, sr = k.create(TEXT.get(text, text), voice=voice, speed=SPEED, lang="en-us")
        s = np.concatenate([np.zeros(int(sr * 0.06)), s, np.zeros(int(sr * 0.12))]).astype(np.float32)
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
                            "-codec:a", "libmp3lame", "-b:a", "48k", "-f", "mp3", p], input=s.tobytes())
        if r.returncode:
            sys.exit("ffmpeg failed for " + text)
    with open(p, "rb") as f:
        return base64.b64encode(f.read()).decode()


def lesson_bundle(L):
    b = {}
    for t in [w.split("|")[0] for w in L["w"]] + [s.split("|")[1] for s in L.get("s", [])]:
        t = speakable(t); b[slug(t)] = mp3(t)
    for q in L.get("qa", []):
        qq, aa = q.split("|")[:2]
        b[slug(speakable(qq))] = mp3(speakable(qq)); b["m-" + slug(speakable(aa))] = mp3(speakable(aa), MALE)
    for d in L.get("d", []):
        sp, en = d.split("|")[:2]
        b[("m-" if sp == "B" else "") + slug(speakable(en))] = mp3(speakable(en), MALE if sp == "B" else None)
    return b


def main():
    course = load_course()
    items = {L["id"]: L for L in course["lessons"] + course.get("packs", [])}
    ids = list(items) + ["abc"] if "--all" in sys.argv else [a for a in sys.argv[1:] if not a.startswith("-")]
    if not ids:
        sys.exit(__doc__)
    for i in ids:
        if i == "abc":
            b = {}
            for letter, _, word, *_ in course["abc"]:
                b["abc-" + letter.lower()] = mp3(f"{letter}. {word[0].upper() + word[1:]}.")
            for snd in course["sounds"]:
                for en, *_ in snd["x"]:
                    b[slug(en)] = mp3(en)
        elif i in items:
            b = lesson_bundle(items[i])
        else:
            sys.exit(f"unknown id: {i}")
        with open(os.path.join(OUT, i + ".json"), "w") as f:
            json.dump(b, f, separators=(",", ":"))
        print(i, len(b), "clips", flush=True)


if __name__ == "__main__":
    main()
