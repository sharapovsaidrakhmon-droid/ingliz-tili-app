"""Print the next planned weekly pack (the first entry of plan/topics.json not yet in the course).
Exit code 3 when the plan is used up (then add new topics to plan/topics.json first)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, load_course, strip_stress

plan = json.load(open(os.path.join(ROOT, "plan", "topics.json"), encoding="utf-8"))
course = load_course()
have = {strip_stress(p["e"]).lower() for p in course.get("packs", [])}
nxt = "p%d" % (max([int(p["id"][1:]) for p in course.get("packs", [])] or [0]) + 1)
for t in plan:
    if strip_stress(t["e"].replace("+", "")).lower() not in have:
        print(json.dumps(dict(t, id=nxt), ensure_ascii=False, indent=1))
        sys.exit(0)
print("plan/topics.json is used up — add new topics", file=sys.stderr)
sys.exit(3)
