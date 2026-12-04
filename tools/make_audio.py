"""Make the pronunciation audio for lessons/packs: build/audio/<id>.json (slug -> base64 MP3).

  python3 -I tools/make_audio.py p11          only the listed ids (what a weekly pack needs)
  python3 -I tools/make_audio.py --all        every lesson, pack and the alphabet
  python3 -I tools/make_audio.py --say "Приве́т!" out.mp3 [--male]     one test clip

Voice: Piper (ONNX), female ru_RU-irina-medium, male lines ru_RU-dmitri-medium, length scale 1.1, MP3 48 kbit/s.
The text keeps its stress marks (U+0301): espeak-ng, which Piper uses for phonemes, puts the stress there.
Run tools/setup.sh first (installs piper-tts and downloads both voices into $TTS_DIR, default ~/.cache/rus-tts).
"""
import base64, hashlib, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # this folder only (python3 -I drops it)
import numpy as np
from piper_tts.config import SynthesisConfig
from piper_tts.voice import PiperVoice
from common import BUILD, load_course, slug, speakable, to_acute

TTS = os.environ.get("TTS_DIR", os.path.expanduser("~/.cache/rus-tts"))
OUT = os.path.join(BUILD, "audio")
CACHE = os.path.join(BUILD, "cache")
VOICE, MALE, SCALE = "ru_RU-irina-medium", "ru_RU-dmitri-medium", 1.1
TEXT = {}                        # text -> what to feed the TTS when its default reading is wrong
# Russian names of the letters, read before the example word in the alphabet
NAMES = {"а": "а", "б": "бэ", "в": "вэ", "г": "гэ", "д": "дэ", "е": "е", "ё": "ё", "ж": "жэ", "з": "зэ", "и": "и",
         "й": "и кра́ткое", "к": "ка", "л": "эль", "м": "эм", "н": "эн", "о": "о", "п": "пэ", "р": "эр", "с": "эс",
         "т": "тэ", "у": "у", "ф": "эф", "х": "ха", "ц": "цэ", "ч": "чэ", "ш": "ша", "щ": "ща",
         "ъ": "твёрдый знак", "ы": "ы", "ь": "мя́гкий знак", "э": "э", "ю": "ю", "я": "я"}

_voices = {}


def voice(name):
    if name not in _voices:
        _voices[name] = PiperVoice.load(os.path.join(TTS, name + ".onnx"))
    return _voices[name]


def pcm(text, name):
    v = voice(name)
    parts = [c.audio_float_array for c in v.synthesize(text, SynthesisConfig(length_scale=SCALE))]
    sr = v.config.sample_rate
    gap = np.zeros(int(sr * 0.25), dtype=np.float32)          # a short pause between sentences
    s = np.concatenate([x for p in parts for x in (p, gap)][:-1]) if parts else np.zeros(1, np.float32)
    return np.concatenate([np.zeros(int(sr * 0.06)), s, np.zeros(int(sr * 0.12))]).astype(np.float32), sr


def mp3_file(text, name, path):
    s, sr = pcm(TEXT.get(text, text), name)
    tmp = path + ".part"
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
                        "-codec:a", "libmp3lame", "-b:a", "48k", "-f", "mp3", tmp], input=s.tobytes())
    if r.returncode:
        sys.exit("ffmpeg failed for " + text)
    os.replace(tmp, path)


def mp3(text, male=False):
    name = MALE if male else VOICE
    h = hashlib.sha1(f"{name}|{SCALE}|{text}".encode()).hexdigest()[:16]
    p = os.path.join(CACHE, h + ".mp3")
    if not os.path.exists(p):
        mp3_file(text, name, p)
    with open(p, "rb") as f:
        return base64.b64encode(f.read()).decode()


def lesson_bundle(L):
    b = {}
    for t in [w.split("|")[0] for w in L["w"]] + [s.split("|")[1] for s in L.get("s", [])]:
        t = speakable(t); b[slug(t)] = mp3(t)
    for q in L.get("qa", []):
        qq, aa = q.split("|")[:2]
        b[slug(speakable(qq))] = mp3(speakable(qq)); b["m-" + slug(speakable(aa))] = mp3(speakable(aa), True)
    for d in L.get("d", []):
        sp, ru = d.split("|")[:2]
        b[("m-" if sp == "B" else "") + slug(speakable(ru))] = mp3(speakable(ru), sp == "B")
    return b


def main():
    if "--say" in sys.argv:
        i = sys.argv.index("--say")
        text, path = to_acute(sys.argv[i + 1]), sys.argv[i + 2]
        mp3_file(text, MALE if "--male" in sys.argv else VOICE, path)
        return
    course = load_course()
    items = {L["id"]: L for L in course["lessons"] + course.get("packs", [])}
    ids = list(items) + ["abc"] if "--all" in sys.argv else [a for a in sys.argv[1:] if not a.startswith("-")]
    if not ids:
        sys.exit(__doc__)
    os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True)
    for i in ids:
        if i == "abc":
            b = {}
            for letter, _, word, *_ in course["abc"]:
                b["abc-" + letter.lower()] = mp3(f"{NAMES[letter.lower()]}. {word[0].upper() + word[1:]}.")
            for si, snd in enumerate(course["sounds"]):          # own keys: за́мок and замо́к must not share a clip
                for xi, (ru, *_) in enumerate(snd["x"]):
                    b[f"snd-{si}-{xi}"] = mp3(ru)
        elif i in items:
            b = lesson_bundle(items[i])
        else:
            sys.exit(f"unknown id: {i}")
        with open(os.path.join(OUT, i + ".json"), "w") as f:
            json.dump(b, f, separators=(",", ":"))
        print(i, len(b), "clips", flush=True)


if __name__ == "__main__":
    main()
