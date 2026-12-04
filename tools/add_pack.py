"""Check a new weekly vocabulary pack and add it to the course.

  python3 -I tools/add_pack.py build/new_pack.txt            check + add (content/5_weekly.txt, then src/course.json)
  python3 -I tools/add_pack.py build/new_pack.txt --check    check only

build/new_pack.txt holds ONE pack in the lesson-source format (see content/4_packs.txt and WEEKLY.md):
  @pack p12 l30 | Uzbek title | Russian title with stress
  tip: ...            (1-3 lines)
  w: Russian | Uzbek | emoji      x 16
  s: Uzbek | Russian | wrong1 wrong2      x 4
  qa: question | answer | Uzbek question | Uzbek answer | wrong1 ; wrong2      x 2
Any problem stops with a list of errors and nothing is written.
"""
import os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, load_course, strip_stress

WEEKLY = os.path.join(ROOT, "content", "5_weekly.txt")
COMPILE = [sys.executable, "-I", os.path.join(ROOT, "tools", "compile_course.py")]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    text = open(sys.argv[1], encoding="utf-8").read().strip() + "\n"
    course = load_course()
    err = []
    heads = re.findall(r"^@pack\s+(\S+)\s+(\S+)\s*\|", text, re.M)
    if len(heads) != 1 or re.search(r"^@(lesson|unit|abc|shop|sound)", text, re.M):
        err.append("the file must hold exactly one @pack block and nothing else")
    else:
        pid, after = heads[0]
        want = "p%d" % (max(int(p["id"][1:]) for p in course["packs"]) + 1)
        if pid != want: err.append(f"pack id must be {want}, not {pid}")
        if after not in [L["id"] for L in course["lessons"]]: err.append(f"after must be a lesson id l1..l{len(course['lessons'])}")
        taught = {strip_stress(w.split("|")[0]).lower(): L["id"] for L in course["lessons"] + course["packs"] for w in L["w"]}
        for line in re.findall(r"^w:\s*([^|]+)\|", text, re.M):
            k = strip_stress(line.replace("+", "")).strip().lower()
            if k in taught: err.append(f"«{line.strip()}» is already taught in {taught[k]} — choose a new word")
        for key, n in (("w", 16), ("s", 4), ("qa", 2)):
            got = len(re.findall(rf"^{key}:", text, re.M))
            if got != n: err.append(f"need exactly {n} '{key}:' lines, got {got}")
        if not re.search(r"^tip:", text, re.M): err.append("a 'tip:' line is missing")
    if err:
        print("PACK REJECTED:"); [print(" -", e) for e in err]; sys.exit(1)
    # the full course check (stress marks, tiles, wrong answers, clashes...) with the pack added
    old = open(WEEKLY, encoding="utf-8").read() if os.path.exists(WEEKLY) else "# Weekly packs, added by tools/add_pack.py (see WEEKLY.md)\n"
    with open(WEEKLY, "w", encoding="utf-8") as f:
        f.write(old.rstrip("\n") + "\n\n" + text)
    r = subprocess.run(COMPILE + (["--check"] if "--check" in sys.argv else []), capture_output=True, text=True)
    print(r.stdout[-4000:], r.stderr[-2000:], sep="")
    if r.returncode or "--check" in sys.argv:
        with open(WEEKLY, "w", encoding="utf-8") as f:
            f.write(old)
        if r.returncode:
            print("PACK REJECTED: fix the errors above"); sys.exit(1)
        print("pack OK:", heads[0][0]); return
    print(f"added {heads[0][0]} after {heads[0][1]} — next: python3 -I tools/stress_check.py, then make_audio.py {heads[0][0]}")


if __name__ == "__main__":
    main()
