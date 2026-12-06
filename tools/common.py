"""Shared helpers for the lesson tools. Paths are relative to the repository root.

German text in the course is written as normal German (nouns with a capital letter, ä ö ü ß). The reading in Uzbek
letters is made from the pronunciation espeak-ng gives (the same one the Piper voice uses), so it follows what the
learner hears: Guten Tag -> [gUten tak], ich -> [ix], Straße -> [shtrAse].
"""
import json, os, re, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
WWW = os.path.join(ROOT, "www")
BUILD = os.path.join(ROOT, "build")
COURSE = os.path.join(SRC, "course.json")
LETTERS = "a-zA-ZäöüÄÖÜß"


def load_course():
    with open(COURSE, encoding="utf-8") as f:
        return json.load(f)


def save_course(c):
    with open(COURSE, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
        f.write("\n")


def plain(s):
    """A German word or title for comparing: NFC, lower case, no article (der Tisch -> tisch)."""
    s = unicodedata.normalize("NFC", s).strip().lower()
    return re.sub(r"^(der|die|das) ", "", s)


def speakable(s):
    return re.sub(r"\s+", " ", s.replace("...", "").replace("…", "")).strip()


def slug(s):
    """Same rule as slug() in src/app.html: audio keys must match it exactly."""
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[’'‘]", "", s)
    s = re.sub(r"[^a-z0-9äöüß]+", "-", s)
    return s.strip("-")


def audio_keys(L):
    """Every audio clip a lesson or pack needs (main voice; 'm-' = the second voice, used for answers and B lines)."""
    keys = [slug(speakable(w.split("|")[0])) for w in L["w"]]
    keys += [slug(speakable(s.split("|")[1])) for s in L.get("s", [])]
    for q in L.get("qa", []):
        qq, aa = q.split("|")[:2]
        keys += [slug(speakable(qq)), "m-" + slug(speakable(aa))]
    for d in L.get("d", []):
        sp, de = d.split("|")[:2]
        keys.append(("m-" if sp == "B" else "") + slug(speakable(de)))
    return keys


def read_audio_js(path):
    """www/audio/<id>.js is '__A({...});' — return the dict."""
    with open(path, encoding="utf-8") as f:
        t = f.read().strip()
    assert t.startswith("__A(") and t.endswith(");"), path
    return json.loads(t[4:-2])


# words that mean the same thing must not be offered as each other's wrong answer (same rule as clash() in app.html)
def _norm(s):
    s = s.lower().replace("’", "'").replace("‘", "'").replace("`", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9äöüßé' ]+", " ", s)).strip()


def _norm_uz(s):
    return re.sub(r"[‘’'`ʻʼ]", "'", s.lower()).strip()


def _uz_core(s):
    s = _norm_uz(re.sub(r"\([^)]*\)", " ", s))
    return re.sub(r"[^a-z0-9'äöüß]+", " ", s).strip()


def _uz_parts(s):
    return {p for p in (_uz_core(x) for x in re.split(r"[;,]", re.sub(r"\([^)]*\)", " ", s))) if p}


def clash(a_de, a_uz, b_de, b_uz):
    """True when one word could be taken for the other: same German, same Uzbek, or one shared meaning
    ('Iltimos; Marhamat' vs 'Marhamat'), unless both carry a note in brackets that tells them apart."""
    notes = "(" in a_uz and "(" in b_uz
    return (_norm(a_de) == _norm(b_de) or _norm_uz(a_uz) == _norm_uz(b_uz)
            or (not notes and (_uz_core(a_uz) == _uz_core(b_uz) or bool(_uz_parts(a_uz) & _uz_parts(b_uz)))))


# ---------------------------------------------------------------------------------------------------------------
# Reading in Uzbek letters, made from espeak-ng's German pronunciation (IPA), word by word.
#   capital vowel = stressed (urg‘u) in words of two or more syllables: gUten, vOnung;
#   ü and ö stay as they are (no such sounds in Uzbek); ch is x (ix, axt); -er at the end is heard «a» (lEra);
#   ei -> ay, eu/äu -> oy, au -> au, sch -> sh, z -> ts, v -> f, w -> v; long vowels are not marked.
# PHON: words espeak stresses or says wrongly — the IPA given here is used for the reading AND fed to the voice.
PHON = {
    "wiedersehen": "vˈiːdɜzˌeːən", "wiederhören": "vˈiːdɜhˌøːrən", "delfin": "dɛlfˈiːn", "studentin": "ʃtudˈɛntɪn",
    "flughafen": "flˈuːkhˌaːfən", "mechaniker": "meçˈaːnɪkɜ", "geradeaus": "ɡəraːdəˈaʊs",
    "t-shirt": "tˈiːʃœɾt", "zukunft": "tsˈuːkʊnft", "tablette": "tablˈɛtə", "nervös": "nɛrvˈøːs", "hotel": "hotˈɛl",
    "überstunden": "ˈyːbɜʃtˌʊndən",
    # word packs: compounds stressed on the first part, h kept after t, st = sht inside compounds
    "rathaus": "rˈaːthaʊs", "achthundert": "ˈaxthʊndɜt", "karotte": "karˈɔtə", "orange": "orˈaŋʒə",
    "erdbeere": "ˈeːrtbeːrə", "erdbeeren": "ˈeːrtbeːrən", "stadion": "ʃtˈaːdiɔn", "bohrmaschine": "bˈoːrmaʃiːnə",
    "kontostand": "kˈɔntoʃtant", "wechselkurs": "vˈɛksəlkʊrs", "patientin": "patsjˈɛntɪn",
    "quadratmeter": "kvadrˈaːtmeːtɜ", "geldautomat": "ɡˈɛltaʊtomaːt", "krankenversicherung": "krˈaŋkənfɛrzɪçərʊŋ",
    "ausländerbehörde": "ˈaʊslɛndɜbəhøːrdə", "aufenthaltserlaubnis": "ˈaʊfənthaltsɛrlaʊpnɪs",
    "arbeitserlaubnis": "ˈarbaɪtsɛrlaʊpnɪs",
    # Uzbek names, said the Uzbek way (espeak reads z as ts and puts the stress first)
    "dilnoza": "dilnˈoːza", "rahimova": "rahˈiːmova", "karimova": "karˈiːmova", "karimov": "karˈiːmɔf",
    "saidova": "saˈiːdova",
}
# EXCEPT: a ready reading for a word (lowercase) when the automatic one is not what a teacher would write
EXCEPT = {"entschuldigung": "entshUldigung", "entschuldigen": "entshUldigen", "e-mail": "imeyl", "gurke": "gUrke",
          "restaurant": "restorAn", "hamburg": "hAmburk", "kopfschmerzen": "kOpfshmertsen",
          "bauchschmerzen": "bAuxshmertsen", "fitnessstudio": "fItnesshtudio", "zahnschmerzen": "tsAnshmertsen",
          "handschuhe": "hAntshue", "nachtschicht": "nAxtshixt"}

_V = {"a": "a", "ɑ": "a", "ɐ": "a", "ɜ": "a", "e": "e", "ɛ": "e", "ə": "e", "i": "i", "ɪ": "i", "o": "o", "ɔ": "o",
      "u": "u", "ʊ": "u", "y": "ü", "ʏ": "ü", "ø": "ö", "œ": "ö", "æ": "e", "ɒ": "o", "ʌ": "a",
      "ɘ": "e", "ɵ": "ö", "ɨ": "i"}
_DIPH = {("a", "ɪ"): "ay", ("a", "ʊ"): "au", ("ɔ", "ø"): "oy", ("ɔ", "ʏ"): "oy", ("ɔ", "ɪ"): "oy", ("ɑ", "ɪ"): "ay"}
_C = {"b": "b", "d": "d", "f": "f", "ɡ": "g", "g": "g", "h": "h", "j": "y", "k": "k", "l": "l", "m": "m", "n": "n",
      "ŋ": "ng", "p": "p", "r": "r", "ɾ": "r", "ʁ": "r", "ʀ": "r", "s": "s", "z": "z", "ʃ": "sh", "ʒ": "j", "t": "t",
      "v": "v", "x": "x", "c": "x", "w": "v", "ç": "x"}
_SKIP = set("ːˌʔ̯̩̃‿") | {"̧", "̃", "̩", "̯", "-"}
_ph = None


def ipa(word):
    """espeak-ng IPA for one German word (a list of phoneme characters, stress marks included)."""
    global _ph
    w = word.lower()
    if w in PHON:
        return list(PHON[w])
    if _ph is None:
        from piper_tts.voice import EspeakPhonemizer
        _ph = EspeakPhonemizer()
    out = []
    for sent in _ph.phonemize("de", word):
        out += [p for p in sent if p.strip() and p not in ".,!?;:"]
    return out


def _from_ipa(P):
    units = []                                   # [text, is_vowel, stressed]
    stress, i = False, 0
    while i < len(P):
        c = P[i]
        if c == "ˈ":
            stress = True; i += 1; continue
        if c in _SKIP or c.isspace():
            i += 1; continue
        nxt = next((x for x in P[i + 1:] if x not in _SKIP), "")
        if c in _V:
            if (c, nxt) in _DIPH:
                units.append([_DIPH[(c, nxt)], True, stress])
                j = P.index(nxt, i + 1); i = j + 1
            else:
                units.append([_V[c], True, stress]); i += 1
            stress = False; continue
        if c == "t" and nxt == "ʃ":
            units.append(["ch", False, False]); i = P.index("ʃ", i + 1) + 1; continue
        if c == "d" and nxt == "ʒ":
            units.append(["j", False, False]); i = P.index("ʒ", i + 1) + 1; continue
        if c == "ŋ" and nxt in ("k", "ɡ", "g"):
            units.append(["n", False, False]); i += 1; continue
        if c in _C:
            units.append([_C[c], False, False])
        i += 1
    nv = sum(1 for u in units if u[1])
    first = next((k for k, u in enumerate(units) if u[1] and u[2]), None)      # only the first main stress counts
    if first is None and nv > 1:                     # espeak left it unstressed (habe, eine): German stresses the 1st syllable
        first = next(k for k, u in enumerate(units) if u[1])
    out = []
    for k, (t, v, st) in enumerate(units):
        out.append(t[0].upper() + t[1:] if k == first and nv > 1 else t)
    s = "".join(out)
    return re.sub(r"(.)\1{2,}", r"\1\1", s)       # no triple letters


def reading(text):
    """German ('Guten Tag, wie geht's?') -> Uzbek-letter reading ('gUten tak, vi gets?')."""
    t = unicodedata.normalize("NFC", text)
    parts = re.split(r"([" + LETTERS + r"’'][" + LETTERS + r"’'\-]*)", t)
    out = []
    for p in parts:
        if not p or not re.match(r"[" + LETTERS + r"]", p):
            out.append(p); continue
        w = p.lower()
        if w in EXCEPT:
            out.append(EXCEPT[w]); continue
        out.append(_from_ipa(ipa(p)))
    return "".join(out).strip()


def tts_text(text):
    """What the voice reads: words with a PHON entry go in as [[raw phonemes]]."""
    if not PHON:
        return text
    def rep(m):
        w = m.group(0)
        return "[[ " + PHON[w.lower()] + " ]]" if w.lower() in PHON else w
    return re.sub(r"[" + LETTERS + r"][" + LETTERS + r"’'\-]*", rep, text)
