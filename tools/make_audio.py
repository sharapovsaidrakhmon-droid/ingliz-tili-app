"""Make the pronunciation audio for lessons/packs: build/audio/<id>.json (slug -> base64 MP3).

  python3 -I tools/make_audio.py p11          only the listed ids (what a weekly pack needs)
  python3 -I tools/make_audio.py --all        every lesson, pack and the alphabet
  python3 -I tools/make_audio.py --say "Guten Tag!" out.mp3 [--second]     one test clip

Voices: Piper (ONNX). Main voice (words, sentences, questions, dialog A lines): de_DE-thorsten-medium, a man.
Second voice ('m-' keys: answers and dialog B lines): de_DE-kerstin-low, a woman. Length scale 1.1, MP3 48 kbit/s.
Words listed in common.PHON are fed to the voice as raw phonemes (espeak stresses them wrongly).
Run tools/setup.sh first (installs piper-tts and downloads both voices into $TTS_DIR, default ~/.cache/de-tts).
"""
import base64, hashlib, json, os, subprocess, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # this folder only (python3 -I drops it)
import numpy as np
from piper_tts.config import SynthesisConfig
from piper_tts.voice import PiperVoice
from common import BUILD, PHON, load_course, slug, speakable, tts_text

TTS = os.environ.get("TTS_DIR", os.path.expanduser("~/.cache/de-tts"))
OUT = os.path.join(BUILD, "audio")
CACHE = os.path.join(BUILD, "cache")
VOICE, SECOND, SCALE = "de_DE-thorsten-medium", "de_DE-kerstin-low", 1.1
TEXT = {}                        # text -> what to feed the TTS when its default reading is wrong
# German names of the letters, read before the example word in the alphabet
NAMES = {"a": "A", "b": "Be", "c": "Ze", "d": "De", "e": "E", "f": "Eff", "g": "Ge", "h": "Ha", "i": "I", "j": "Jott",
         "k": "Ka", "l": "Ell", "m": "Emm", "n": "Enn", "o": "O", "p": "Pe", "q": "Ku", "r": "Err", "s": "Ess", "t": "Te",
         "u": "U", "v": "Vau", "w": "We", "x": "Ix", "y": "Ypsilon", "z": "Zett", "ä": "Ä", "ö": "Ö", "ü": "Ü",
         "ß": "Eszett"}

_voices = {}


def voice(name):
    if name not in _voices:
        v = _voices[name] = PiperVoice.load(os.path.join(TTS, name + ".onnx"))
        # Piper splits ç into c + a combining cedilla; a voice whose map lacks the cedilla (kerstin) would then say
        # «c» in ich/nicht. Join such a mark back onto its letter when the joined letter is in the voice's map.
        m, to_ids = v.config.phoneme_id_map, v.phonemes_to_ids

        def ids(phonemes):
            out = []
            for p in phonemes:
                if out and p not in m and unicodedata.combining(p):
                    c = unicodedata.normalize("NFC", out[-1] + p)
                    if len(c) == 1 and c in m:
                        out[-1] = c
                        continue
                out.append(p)
            return to_ids(out)
        v.phonemes_to_ids = ids
    return _voices[name]


def pcm(text, name):
    v = voice(name)
    parts = [c.audio_float_array for c in v.synthesize(text, SynthesisConfig(length_scale=SCALE))]
    sr = v.config.sample_rate
    gap = np.zeros(int(sr * 0.25), dtype=np.float32)          # a short pause between sentences
    s = np.concatenate([x for p in parts for x in (p, gap)][:-1]) if parts else np.zeros(1, np.float32)
    return np.concatenate([np.zeros(int(sr * 0.06)), s, np.zeros(int(sr * 0.12))]).astype(np.float32), sr


def mp3_file(text, name, path):
    s, sr = pcm(tts_text(TEXT.get(text, text)), name)
    tmp = path + ".part"
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
                        "-codec:a", "libmp3lame", "-b:a", "48k", "-f", "mp3", tmp], input=s.tobytes())
    if r.returncode:
        sys.exit("ffmpeg failed for " + text)
    os.replace(tmp, path)


def mp3(text, second=False):
    name = SECOND if second else VOICE
    fix = "|c2" if second else ""            # second-voice clips made before the ç fix are not reused
    h = hashlib.sha1(f"{name}|{SCALE}{fix}|{tts_text(TEXT.get(text, text))}".encode()).hexdigest()[:16]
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
        sp, de = d.split("|")[:2]
        b[("m-" if sp == "B" else "") + slug(speakable(de))] = mp3(speakable(de), sp == "B")
    return b


def main():
    if "--say" in sys.argv:
        i = sys.argv.index("--say")
        mp3_file(sys.argv[i + 1], SECOND if "--second" in sys.argv else VOICE, sys.argv[i + 2])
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
                b["abc-" + letter.lower()] = mp3(f"{NAMES[letter.lower()]}. {word}.")
            for si, snd in enumerate(course["sounds"]):          # own keys, one per example
                for xi, (de, *_) in enumerate(snd["x"]):
                    b[f"snd-{si}-{xi}"] = mp3(de)
        elif i in items:
            b = lesson_bundle(items[i])
        else:
            sys.exit(f"unknown id: {i}")
        with open(os.path.join(OUT, i + ".json"), "w") as f:
            json.dump(b, f, separators=(",", ":"))
        print(i, len(b), "clips", flush=True)


if __name__ == "__main__":
    main()
