"""Compare every stress mark in src/course.json with espeak-ng's own guess (the phonemizer Piper uses).

  python3 -I tools/stress_check.py

espeak is right most of the time but not always, so a difference is something to look at, not an error.
Words without a mark (one vowel or ё) are skipped.
"""
import os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from piper_tts.voice import EspeakPhonemizer
from common import ACUTE, load_course

VOW = set("аеёиоуыэюя")
PVOW = set("aɑʌɐeɛiɪoɵuʊyɨəæ")
ph = EspeakPhonemizer()


def mine(w):
    """index of the stressed vowel (0-based, counting vowels) or None"""
    k = 0
    for i, c in enumerate(w):
        if c in VOW:
            if w[i + 1:i + 2] == ACUTE:
                return k
            k += 1
    return None


def espeak(plain):
    p = [x for sent in ph.phonemize("ru", plain) for x in sent]
    k, stress = 0, None
    for x in p:
        if x == "ˈ":
            stress = k
        elif x in PVOW:
            k += 1
    return stress, "".join(p)


def texts(c):
    for L in c["lessons"] + c["packs"]:
        yield L["id"], L["e"]
        yield L["id"], L["tip"]
        for w in L["w"]:
            yield L["id"], w.split("|")[0]
        for s in L.get("s", []):
            f = s.split("|"); yield L["id"], f[1]; yield L["id"], f[2]
        for q in L.get("qa", []):
            f = q.split("|"); yield L["id"], f[0]; yield L["id"], f[1]; yield L["id"], f[4]
        for d in L.get("d", []):
            yield L["id"], d.split("|")[1]
    for a in c["abc"]:
        yield "abc", a[2]
    for s in c["sounds"]:
        for x in s["x"]:
            yield "abc", x[0]


def main():
    seen, diff = set(), []
    for where, t in texts(load_course()):
        for w in re.findall(r"[а-яё" + ACUTE + r"]+", unicodedata.normalize("NFC", t).lower()):
            m = mine(w)
            if m is None or w in seen:
                continue
            seen.add(w)
            plain = w.replace(ACUTE, "")
            e, phon = espeak(plain)
            if e != m:
                diff.append((where, w, phon))
    for where, w, phon in diff:
        print(f"{where:5} {w:24} espeak: {phon}")
    print(f"{len(seen)} stressed words checked, {len(diff)} differ from espeak")


if __name__ == "__main__":
    main()
