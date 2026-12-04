"""Shared helpers for the lesson tools. Paths are relative to the repository root.

Russian text in the course carries stress marks: the combining acute accent U+0301 after the stressed vowel
("приве́т"). Lesson sources and weekly packs may write it as "+" before the vowel ("прив+ет"); to_acute() turns that
into the accent. The accent stays in the text the voice reads (espeak-ng follows it), and is dropped for audio keys
and for answer checks.
"""
import json, os, re, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
WWW = os.path.join(ROOT, "www")
BUILD = os.path.join(ROOT, "build")
COURSE = os.path.join(SRC, "course.json")
ACUTE = "́"
VOWELS = "аеёиоуыэюя"


def load_course():
    with open(COURSE, encoding="utf-8") as f:
        return json.load(f)


def save_course(c):
    with open(COURSE, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
        f.write("\n")


def to_acute(s):
    """'прив+ет' -> 'приве́т' (stress mark after the vowel)."""
    s = re.sub(r"\+([аеёиоуыэюяАЕЁИОУЫЭЮЯ])", lambda m: m.group(1) + ACUTE, s)
    if "+" in s:
        raise ValueError(f"'+' must stand right before a vowel: {s}")
    return unicodedata.normalize("NFC", s)


def strip_stress(s):
    return s.replace(ACUTE, "").replace("+", "")


def speakable(s):
    return re.sub(r"\s+", " ", s.replace("...", "")).strip()


def slug(s):
    """Same rule as slug() in src/app.html: audio keys must match it exactly."""
    s = strip_stress(s).lower()
    s = re.sub(r"[’'‘]", "", s)
    s = re.sub(r"[^a-z0-9а-яё]+", "-", s)
    return s.strip("-")


def audio_keys(L):
    """Every audio clip a lesson or pack needs (female voice, 'm-' = male voice)."""
    keys = [slug(speakable(w.split("|")[0])) for w in L["w"]]
    keys += [slug(speakable(s.split("|")[1])) for s in L.get("s", [])]
    for q in L.get("qa", []):
        qq, aa = q.split("|")[:2]
        keys += [slug(speakable(qq)), "m-" + slug(speakable(aa))]
    for d in L.get("d", []):
        sp, ru = d.split("|")[:2]
        keys.append(("m-" if sp == "B" else "") + slug(speakable(ru)))
    return keys


def read_audio_js(path):
    """www/audio/<id>.js is '__A({...});' — return the dict."""
    with open(path, encoding="utf-8") as f:
        t = f.read().strip()
    assert t.startswith("__A(") and t.endswith(");"), path
    return json.loads(t[4:-2])


# words that mean the same thing must not be offered as each other's wrong answer (same rule as clash() in app.html)
def _norm(s):
    s = strip_stress(s).lower().replace("ё", "е").replace("’", "'").replace("‘", "'").replace("`", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9а-я' ]+", " ", s)).strip()


def _norm_uz(s):
    return re.sub(r"[‘’'`ʻʼ]", "'", s.lower()).strip()


def _uz_core(s):
    s = _norm_uz(re.sub(r"\([^)]*\)", " ", s))
    return re.sub(r"[^a-z0-9'Ѐ-ӿ]+", " ", s).strip()


def _uz_parts(s):
    return {p for p in (_uz_core(x) for x in re.split(r"[;,]", re.sub(r"\([^)]*\)", " ", s))) if p}


def clash(a_ru, a_uz, b_ru, b_uz):
    """True when one word could be taken for the other: same Russian, same Uzbek, or one shared meaning
    ('Iltimos; Arzimaydi' vs 'Arzimaydi'), unless both carry a note in brackets that tells them apart."""
    notes = "(" in a_uz and "(" in b_uz
    return (_norm(a_ru) == _norm(b_ru) or _norm_uz(a_uz) == _norm_uz(b_uz)
            or (not notes and (_uz_core(a_uz) == _uz_core(b_uz) or bool(_uz_parts(a_uz) & _uz_parts(b_uz)))))


# ---------------------------------------------------------------------------------------------------------------
# Reading in Uzbek letters, made from the stressed Russian spelling.
#   capital vowel = stressed (urg‘u): privEt; «ы» stays as it is (no such sound in Uzbek); ' = soft sign (mat');
#   unstressed о is read «a» (malakO), ж/ш/ц + и is read «ы» (mashЫna), voiced consonants go voiceless at the end
#   and before voiceless ones (xlep, zAftra), -ого/-его -> -ova/-eva, -тся/-ться -> -tsa.
EXCEPT = {
    "что": "shto", "чтобы": "shtObы", "конечно": "kanEshna", "скучно": "skUshna", "скучный": "skUshnыy",
    "здравствуйте": "zdrAstvuyte", "здравствуй": "zdrAstvuy", "солнце": "sOntse", "сердце": "sErtse",
    "праздник": "prAznik", "сегодня": "sevOdnya", "его": "yevO", "ничего": "nichevO", "чего": "chevO",
    "сегодняшний": "sevOdnyashniy", "лестница": "lEsnitsa", "мужчина": "mush'Ina", "пожалуйста": "pajAlusta",
    "чувствовать": "chUstvavat'", "чувствую": "chUstvuyu", "легко": "lexkO", "мягкий": "myAxkiy",
    "счастье": "sh'Ast'ye", "счастлив": "sh'Asliv", "счастлива": "sh'Asliva", "тысяча": "tЫsicha",
    "девятнадцать": "devitnAtsat'", "пятнадцать": "pitnAtsat'", "шестнадцать": "shesnAtsat'",
    "двадцать": "dvAtsat'", "тридцать": "trItsat'", "одиннадцать": "adInatsat'", "двенадцать": "dvenAtsat'",
    "тринадцать": "trinAtsat'", "четырнадцать": "chetЫrnatsat'", "семнадцать": "semnAtsat'",
    "восемнадцать": "vasemnAtsat'", "шестьдесят": "shezdesyAt", "пятьдесят": "pidesyAt", "семьдесят": "sEmdesyat",
    "восемьдесят": "vOsemdesyat", "девяносто": "devinOsta", "сколько": "skOl'ka",
    "из": "iz", "без": "bez", "под": "pod", "над": "nad", "перед": "pered", "до": "da", "по": "pa",
    "лёгкий": "lyOxkiy", "лёгкая": "lyOxkaya", "шестьсот": "shes'sOt", "позже": "pOjje", "чувствуете": "chUstvuyete",
    "чувствуешь": "chUstvuyesh", "мягко": "myAxka", "сделать": "zdElat'",
}
_V = set("аеёиоуыэюя")
_SOFTV = {"е": "e", "ё": "o", "ю": "u", "я": "a"}
_BASE = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k",
         "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
         "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh'", "ы": "ы", "э": "e", "ь": "'", "ъ": ""}
_DEVOICE = {"б": "п", "в": "ф", "г": "к", "д": "т", "ж": "ш", "з": "с"}
_VOICE = {"п": "б", "ф": "в", "к": "г", "т": "д", "ш": "ж", "с": "з"}
_VOICELESS = set("пфктшсхцчщ")
_VOICING = set("бгджз")
_HARD = set("жшц")


OGO_KEEP = {"много", "немного", "дорого", "недорого", "строго", "убого"}


def _word(w):
    """One lowercase Russian word with an optional ACUTE after the stressed vowel."""
    plain = w.replace(ACUTE, "")
    if plain in EXCEPT:
        return EXCEPT[plain]
    L = []                                   # [letter, stressed?]
    for ch in w:
        if ch == ACUTE:
            if L: L[-1][1] = True
        else:
            L.append([ch, False])
    if not any(f for _, f in L):
        for x in L:
            if x[0] == "ё": x[1] = True; break
    nv = sum(1 for c, _ in L if c in _V)
    if not any(f for _, f in L) and nv == 1:
        for x in L:
            if x[0] in _V: x[1] = True
    s = "".join(c for c, _ in L)
    m = re.search(r"ть?ся$", s)
    if m:                                    # -тся / -ться are read «-tsa»
        L = L[:m.start()] + [["ц", False], ["а", False]]
    i = 0
    while i < len(L) - 1:                    # сч, зч -> щ; стн -> сн, здн -> зн (silent т, д)
        a, b = L[i][0], L[i + 1][0]
        if a in "сз" and b == "ч": L[i:i + 2] = [["щ", False]]
        elif a in "сз" and b in "тд" and i + 2 < len(L) and L[i + 2][0] == "н": del L[i + 1]
        i += 1
    s = "".join(c for c, _ in L)
    if re.search(r"[ое]го$", s) and len(s) > 3 and s not in OGO_KEEP:
        L[-2][0] = "в"                       # большо́го -> bal'shOva
    out = []
    for i, (c, st) in enumerate(L):
        prev = L[i - 1][0] if i else ""
        if c == "ь" and prev in "жшщ":              # ь after ж, ш (always hard) and щ (already sh') is not heard
            continue
        up = st and nv > 1
        if c in _V:
            if c in _SOFTV:
                start = i == 0 or prev in _V or prev in "ьъ"
                if c == "ё" and prev in _HARD | set("чщ"):
                    v = "o"
                elif c == "е" and not start:
                    v = "e"
                else:
                    v = "y" + _SOFTV[c]
            elif c == "о":
                v = "o" if st else "a"
            elif c == "и" and prev in _HARD:
                v = "ы"
            else:
                v = _BASE[c]
            out.append(v[:-1] + v[-1].upper() if up else v)
            continue
        nxt = next((x for x, _ in L[i + 1:] if x != "ь"), "")
        end = all(x == "ь" for x, _ in L[i + 1:])
        if c in _DEVOICE and (end or nxt in _VOICELESS):
            c = _DEVOICE[c]
        elif c in _VOICE and nxt in _VOICING:
            c = _VOICE[c]
        out.append(_BASE[c])
    return "".join(out)


_PREP = {"в": ("v", "f", "пфктшсхцчщ"), "с": ("s", "z", "бгджз"), "к": ("k", "g", "бгджз")}


def translit(text):
    """Stressed Russian ('Приве́т, как дела́?') -> Uzbek-letter reading ('privEt, kak delA?').
    The one-letter prepositions в, с, к sound like the next word's first consonant (f shkOle, z drUgom)."""
    t = unicodedata.normalize("NFC", to_acute(text) if "+" in text else text)
    parts = re.split(r"([а-яёА-ЯЁ́]+)", t)
    out = []
    for i, p in enumerate(parts):
        if not re.match(r"[а-яёА-ЯЁ]", p):
            out.append(p); continue
        w = p.lower()
        if w in _PREP and parts[i + 1:i + 2] == [" "] and i + 2 < len(parts):
            plain, other, before = _PREP[w]
            out.append(other if parts[i + 2][:1].lower() in before else plain); continue
        out.append(_word(w))
    return "".join(out).strip()
