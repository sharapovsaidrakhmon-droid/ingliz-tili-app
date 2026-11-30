"""Check a new vocabulary pack and add it to src/course.json.

  python3 tools/add_pack.py build/new_pack.json            check + add
  python3 tools/add_pack.py build/new_pack.json --check    check only

The pack must look exactly like the existing ones (see WEEKLY.md). Any problem stops with a list of errors
and nothing is written.
"""
import json, re, sys
from common import clash, load_course, save_course, slug

N_WORDS, N_SENTS, N_QA = 16, 4, 2
PR_OK = re.compile(r"^[a-z' :\-]+$")          # Uzbek-letter reading: latin letters, ' (o‘/g‘), : = long vowel
EN_OK = re.compile(r"^[A-Za-z][A-Za-z' .?!\-]{0,23}$")  # a word or a short phrase such as "Could you ...?"


def tokens(en):
    return [re.sub(r"^[^A-Za-z0-9']+|[^A-Za-z0-9']+$", "", t) for t in en.split(" ") if t.strip()]


def check(p, course):
    err = []
    lesson_ids = [L["id"] for L in course["lessons"]]
    packs = course.get("packs", [])
    want_id = "p%d" % (max([int(x["id"][1:]) for x in packs] or [0]) + 1)
    if p.get("id") != want_id: err.append(f"id must be {want_id}")
    if p.get("after") not in lesson_ids: err.append(f"after must be a lesson id (l1..l{len(lesson_ids)})")
    for k in ("t", "e", "tip"):
        if not isinstance(p.get(k), str) or not p[k].strip(): err.append(f"'{k}' is missing")
    if set(p) - {"id", "after", "t", "e", "tip", "w", "s", "qa"}: err.append(f"unknown keys: {set(p) - {'id', 'after', 't', 'e', 'tip', 'w', 's', 'qa'}}")
    existing = {w.split("|")[0].lower(): L["id"] for L in course["lessons"] + packs for w in L["w"]}
    ws = p.get("w", [])
    if len(ws) != N_WORDS: err.append(f"need exactly {N_WORDS} words, got {len(ws)}")
    parsed = []
    for w in ws:
        a = w.split("|")
        if len(a) != 4 or not all(x.strip() for x in a): err.append(f"word must be 'en|pr|uz|emoji': {w}"); continue
        en, pr, uz, em = a
        if not EN_OK.match(en) or len(en) > 24: err.append(f"bad English word: {en}")
        if not PR_OK.match(pr): err.append(f"reading must use lowercase Uzbek latin letters, ' and : only: {en} -> {pr}")
        if em.isascii(): err.append(f"emoji missing: {en}")
        if en.lower() in existing: err.append(f"'{en}' is already taught in {existing[en.lower()]} — choose a new word")
        parsed.append((en, uz))
    for i in range(len(parsed)):
        for j in range(i + 1, len(parsed)):
            if clash(parsed[i][0], parsed[i][1], parsed[j][0], parsed[j][1]):
                err.append(f"'{parsed[i][0]}' and '{parsed[j][0]}' mean the same in Uzbek ({parsed[i][1]} / {parsed[j][1]}) — make the Uzbek distinct, e.g. add a note in brackets to both")
    if len({slug(en) for en, _ in parsed}) != len(parsed): err.append("two words give the same audio key")
    ss = p.get("s", [])
    if len(ss) != N_SENTS: err.append(f"need exactly {N_SENTS} sentences, got {len(ss)}")
    for s in ss:
        a = s.split("|")
        if len(a) != 3: err.append(f"sentence must be 'uz|en|tile1 tile2': {s}"); continue
        uz, en, dx = a
        if not en.strip() or en.strip()[-1] not in ".?!": err.append(f"English sentence must end with . ? or !: {en}")
        if len(tokens(en)) > 9: err.append(f"sentence too long for a beginner (max 9 words): {en}")
        low = [t.lower() for t in tokens(en)]
        d = dx.split()
        if len(d) != 2 or any(x.lower() in low for x in d): err.append(f"give 2 extra wrong tiles that are NOT in the sentence: {s}")
    qs = p.get("qa", [])
    if len(qs) != N_QA: err.append(f"need exactly {N_QA} question/answer items, got {len(qs)}")
    for q in qs:
        a = q.split("|")
        if len(a) != 5 or len([x for x in a[4].split(";") if x.strip()]) != 2 or not all(x.strip() for x in a[:4]):
            err.append(f"qa must be 'Q|A|uzQ|uzA|wrong1;wrong2': {q}")
        elif a[1].strip() in a[4].split(";"): err.append(f"a wrong answer equals the right one: {q}")
    return err


def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    p = json.load(open(sys.argv[1], encoding="utf-8"))
    course = load_course()
    err = check(p, course)
    if err:
        print("PACK REJECTED:"); [print(" -", e) for e in err]; sys.exit(1)
    if "--check" in sys.argv:
        print("pack OK:", p["id"], p["t"]); return
    course.setdefault("packs", []).append({k: p[k] for k in ("id", "after", "t", "e", "tip", "w", "s", "qa")})
    save_course(course)
    print(f"added {p['id']} «{p['t']}» ({len(p['w'])} words) after {p['after']}")


if __name__ == "__main__":
    main()
