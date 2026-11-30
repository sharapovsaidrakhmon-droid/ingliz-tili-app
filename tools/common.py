"""Shared helpers for the lesson tools. Paths are relative to the repository root."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
WWW = os.path.join(ROOT, "www")
BUILD = os.path.join(ROOT, "build")
COURSE = os.path.join(SRC, "course.json")


def load_course():
    with open(COURSE, encoding="utf-8") as f:
        return json.load(f)


def save_course(c):
    with open(COURSE, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
        f.write("\n")


def speakable(s):
    return re.sub(r"\s+", " ", s.replace("...", "")).strip()


def slug(s):
    """Same rule as slug() in src/app.html: audio keys must match it exactly."""
    s = re.sub(r"[’'‘]", "", s.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def audio_keys(L):
    """Every audio clip a lesson or pack needs (female voice, 'm-' = male voice)."""
    keys = [slug(speakable(w.split("|")[0])) for w in L["w"]]
    keys += [slug(speakable(s.split("|")[1])) for s in L.get("s", [])]
    for q in L.get("qa", []):
        qq, aa = q.split("|")[:2]
        keys += [slug(speakable(qq)), "m-" + slug(speakable(aa))]
    for d in L.get("d", []):
        sp, en = d.split("|")[:2]
        keys.append(("m-" if sp == "B" else "") + slug(speakable(en)))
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
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]+", " ", s)).strip()


def _norm_uz(s):
    return re.sub(r"[‘’'`ʻʼ]", "'", s.lower()).strip()


def _uz_core(s):
    s = _norm_uz(re.sub(r"\([^)]*\)", " ", s))
    return re.sub(r"[^a-z0-9'Ѐ-ӿ]+", " ", s).strip()


def clash(a_en, a_uz, b_en, b_uz):
    return (_norm(a_en) == _norm(b_en) or _norm_uz(a_uz) == _norm_uz(b_uz)
            or (_uz_core(a_uz) == _uz_core(b_uz) and not ("(" in a_uz and "(" in b_uz)))
