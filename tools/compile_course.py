"""Build src/course.json from the lesson sources in content/*.txt (read in name order).

  python3 -I tools/compile_course.py          check everything and write src/course.json
  python3 -I tools/compile_course.py --check  only check

Source format (one item per line, fields separated by " | "):
  @unit  Title | A0 | l1 l2 l3 l4
  @lesson l1 | Uzbek title | Russian title
  @pack  p1 l10 | Uzbek title | Russian title          (p1 opens after lesson l10)
  tip: one paragraph of the teacher's note (several tip: lines = several paragraphs, **bold** allowed)
  w:   Russian | Uzbek | emoji or short label [| reading]
  s:   Uzbek | Russian | wrong1 wrong2                  (build the sentence from tiles)
  qa:  question | answer | Uzbek question | Uzbek answer | wrong1 ; wrong2
  who: name A | name B                                  (A = female voice, B = male voice)
  d:   A | Russian | Uzbek
Russian: write "+" right before the stressed vowel (прив+ет); one-syllable words and words with ё need none.
Uzbek: o' g' are turned into o‘ g‘, any other ' into ’ (ma'no -> ma’no).
The reading in Uzbek letters is made by common.translit(); a 4th w: field overrides it.
"""
import glob, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ACUTE, COURSE, ROOT, clash, slug, speakable, strip_stress, to_acute, translit

CONTENT = os.path.join(ROOT, "content")
CYR_VOW = "аеёиоуыэюя"
ERR, WARN = [], []


def uz(s):
    """Uzbek apostrophes; a reading in [square brackets] keeps its ' (soft sign)."""
    def fix(t):
        t = re.sub(r"([oOgG])'", lambda m: m.group(1) + "‘", t)
        return t.replace("'", "’")
    return "".join(p if p.startswith("[") else fix(p) for p in re.split(r"(\[[^\]]*\])", s)).strip()


def ru(s, where):
    try:
        t = to_acute(s.strip())
    except ValueError as e:
        ERR.append(f"{where}: {e}"); t = s.replace("+", "")
    for w in re.findall(r"[а-яёА-ЯЁ" + ACUTE + r"]+", t):
        n = sum(1 for c in w.lower() if c in CYR_VOW)
        k = w.count(ACUTE)
        if k > 1:
            ERR.append(f"{where}: two stress marks in «{w}»")
        if k and n == 1:
            WARN.append(f"{where}: stress mark on a one-syllable word «{w}»")
        if n > 1 and not k and "ё" not in w.lower() and strip_stress(w).lower() not in UNSTRESSED:
            ERR.append(f"{where}: no stress mark in «{w}»")
        if k and "ё" in w.lower():
            ERR.append(f"{where}: ё already shows the stress in «{w}»")
    return t


# multi-syllable words that are normally said without stress of their own
UNSTRESSED = {"или", "чтобы", "перед", "через", "между", "около", "нибудь", "либо", "будто", "ведь", "даже", "надцать"}


def tokens(s):
    return [t for t in (re.sub(r"^[^\wа-яё" + ACUTE + r"]+|[^\wа-яё" + ACUTE + r"]+$", "", x, flags=re.I)
                        for x in s.split(" ")) if t]


def low(t):
    return strip_stress(t).lower().replace("ё", "е")


def parse():
    units, lessons, packs, abc, sounds, shop = [], [], [], [], [], {}
    cur, mode = None, None
    files = sorted(glob.glob(os.path.join(CONTENT, "*.txt")))
    for path in files:
        name = os.path.basename(path)
        for no, line in enumerate(open(path, encoding="utf-8"), 1):
            line = line.rstrip("\n")
            where = f"{name}:{no}"
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            f = [x.strip() for x in line.split("|")]
            if line.startswith("@abc"):
                mode, cur = "abc", None; continue
            if line.startswith("@shop"):
                mode, cur = "shop", None; continue
            if line.startswith("@sound"):
                mode, cur = None, None
                t, d, ex = f[0][6:].strip(), f[1], f[2]
                x = []
                for e in ex.split(";"):
                    if not e.strip():
                        continue
                    r_, u_ = [y.strip() for y in e.split("~")]
                    r_ = ru(r_, where)
                    x.append([r_, translit(r_), uz(u_)])
                sounds.append({"t": uz(t), "d": uz(d), "x": x}); continue
            if line.startswith("@unit"):
                mode, cur = None, None
                units.append({"t": uz(f[0][5:]), "ls": f[2].split(), "lv": f[1]}); continue
            if line.startswith("@lesson") or line.startswith("@pack"):
                mode = "item"
                head = f[0].split()
                cur = {"id": head[1], "t": uz(ru(f[1], where)) if "+" in f[1] else uz(f[1]), "e": ru(f[2], where), "tip": [], "w": [], "s": [], "qa": [], "d": []}
                if head[0] == "@pack":
                    cur["after"] = head[2]; packs.append(cur)
                else:
                    lessons.append(cur)
                cur["_where"] = where
                continue
            if mode == "abc":
                if len(f) != 6:
                    ERR.append(f"{where}: abc needs 6 fields"); continue
                word = ru(f[2], where)
                abc.append([f[0], f[1], word, translit(word) if f[3] == "~" else f[3], uz(f[4]), f[5]]); continue
            if mode == "shop":
                shop[f[0]] = f[1]; continue
            if cur is None:
                ERR.append(f"{where}: line outside a lesson"); continue
            key, _, rest = line.partition(":")
            key = key.strip(); f = [x.strip() for x in rest.split("|")]
            if key == "tip":
                cur["tip"].append(uz(ru(rest.strip(), where)) if "+" in rest else uz(rest.strip()))
            elif key == "w":
                if len(f) not in (3, 4):
                    ERR.append(f"{where}: w needs 3 or 4 fields"); continue
                r_ = ru(f[0], where)
                cur["w"].append([r_, f[3] if len(f) == 4 else translit(r_), uz(f[1]), f[2]])
            elif key == "s":
                if len(f) != 3:
                    ERR.append(f"{where}: s needs 3 fields"); continue
                r_ = ru(f[1], where)
                cur["s"].append([uz(f[0]), r_, [ru(x, where) for x in f[2].split()], where])
            elif key == "qa":
                if len(f) != 5:
                    ERR.append(f"{where}: qa needs 5 fields"); continue
                cur["qa"].append([ru(f[0], where), ru(f[1], where), uz(f[2]), uz(f[3]),
                                  [ru(x, where) for x in f[4].split(";") if x.strip()], where])
            elif key == "who":
                cur["who"] = [uz(x) for x in f]
            elif key == "d":
                if len(f) != 3 or f[0] not in ("A", "B"):
                    ERR.append(f"{where}: d needs A|B, Russian, Uzbek"); continue
                cur["d"].append([f[0], ru(f[1], where), uz(f[2])])
            else:
                ERR.append(f"{where}: unknown line «{key}»")
    return units, lessons, packs, abc, sounds, shop


def check(units, lessons, packs, abc, sounds, shop):
    ids = [L["id"] for L in lessons]
    if sorted(ids, key=lambda x: int(x[1:])) != ids or len(set(ids)) != len(ids):
        ERR.append("lesson ids must be l1, l2, ... in order")
    inunits = [x for u in units for x in u["ls"]]
    if inunits != ids:
        ERR.append(f"units do not list the lessons in order: {set(ids) ^ set(inunits)}")
    seen = {}
    for L in lessons + packs:
        w0 = L["_where"]
        if not L["tip"]:
            ERR.append(f"{w0}: {L['id']} has no tip")
        if L["id"].startswith("p"):
            if L["after"] not in ids:
                ERR.append(f"{w0}: pack opens after unknown lesson {L['after']}")
            if len(L["w"]) != 16:
                ERR.append(f"{w0}: pack {L['id']} has {len(L['w'])} words, needs 16")
        slugs = set()
        for r_, pr, u_, em in L["w"]:
            k = slug(speakable(r_))
            if k in slugs:
                ERR.append(f"{w0}: word «{r_}» twice in {L['id']}")
            slugs.add(k)
            n = low(speakable(r_))
            if n in seen:
                WARN.append(f"{L['id']}: «{r_}» is also a word in {seen[n]}")
            seen[n] = L["id"]
            if not em:
                ERR.append(f"{w0}: «{r_}» has no emoji")
        for i, a in enumerate(L["w"]):                 # words that mean the same must not be each other's wrong answer
            for b in L["w"][i + 1:]:
                if clash(a[0], a[2], b[0], b[2]):
                    WARN.append(f"{L['id']}: «{a[0]}» and «{b[0]}» look like the same word")
        for u_, r_, dx, where in L["s"]:
            tk = tokens(r_)
            if len(tk) > 9:
                ERR.append(f"{where}: sentence has {len(tk)} words (max 9)")
            if len(dx) != 2:
                ERR.append(f"{where}: needs exactly 2 wrong tiles")
            lw = [low(t) for t in tk]
            for d in dx:
                if low(d) in lw:
                    ERR.append(f"{where}: wrong tile «{d}» is in the sentence")
        for q, a, uq, ua, wr, where in L["qa"]:
            if len(wr) != 2:
                ERR.append(f"{where}: qa needs 2 wrong answers")
            if any(low(x) == low(a) for x in wr):
                ERR.append(f"{where}: a wrong answer equals the answer")
        if L["d"] and not L.get("who"):
            ERR.append(f"{w0}: dialog without who:")
        if L["d"] and L["d"][0][0] != "A":
            ERR.append(f"{w0}: dialog must start with A")
    letters = [a[0] for a in abc]
    if len(letters) != 33:
        ERR.append(f"alphabet has {len(letters)} letters")
    for k in ("free", "tg", "tgName", "bot", "price_m", "price_y"):
        if k not in shop:
            ERR.append(f"shop: missing {k}")


def build(units, lessons, packs, abc, sounds, shop):
    def item(L):
        o = {"id": L["id"]}
        if "after" in L:
            o["after"] = L["after"]
        o.update({"t": L["t"], "e": L["e"], "tip": "\n".join(L["tip"]),
                  "w": ["|".join(w) for w in L["w"]]})
        if L["s"]:
            o["s"] = ["|".join([u_, r_, " ".join(dx), translit(r_)]) for u_, r_, dx, _ in L["s"]]
        if L["qa"]:
            o["qa"] = ["|".join([q, a, uq, ua, ";".join(wr), translit(q), translit(a)]) for q, a, uq, ua, wr, _ in L["qa"]]
        if L["d"]:
            o["who"] = L["who"]
            o["d"] = ["|".join([sp, r_, u_, translit(r_)]) for sp, r_, u_ in L["d"]]
        return o
    return {"units": units, "lessons": [item(L) for L in lessons], "abc": abc, "sounds": sounds,
            "packs": [item(P) for P in sorted(packs, key=lambda p: int(p["id"][1:]))],
            "shop": {"free": int(shop["free"]), "tg": shop["tg"], "bot": shop["bot"],
                     "price": {"m": int(shop["price_m"]), "y": int(shop["price_y"])}, "tgName": shop["tgName"]}}


def main():
    data = parse()
    check(*data)
    for w in WARN:
        print("warn:", w)
    for e in ERR:
        print("ERROR:", e)
    if ERR:
        sys.exit(f"{len(ERR)} errors")
    units, lessons, packs, *_ = data
    print(f"ok: {len(lessons)} lessons, {len(packs)} packs, "
          f"{sum(len(L['w']) for L in lessons)} lesson words, {sum(len(P['w']) for P in packs)} pack words, "
          f"{sum(len(L['s']) for L in lessons + packs)} sentences, {sum(len(L['qa']) for L in lessons + packs)} replies, "
          f"{sum(len(L['d']) for L in lessons)} dialog lines")
    if "--check" not in sys.argv:
        c = build(*data)
        with open(COURSE, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("wrote", os.path.relpath(COURSE, ROOT))


if __name__ == "__main__":
    main()
