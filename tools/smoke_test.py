"""Open www/index.html in headless Chrome like the Android app does and work through a pack:
learn it, pass its test, and check it is marked as mastered with no page errors.
Packs need a subscription in the app; the test switches it on with window.__ingliz_test_pro.

  python3 tools/smoke_test.py p11
"""
import json, os, re, shutil, sys
from common import WWW, load_course, slug

pid = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("playwright is not installed: pip install --break-system-packages playwright")

course = load_course()
WORDS, UZ2EN, SENTS, QA, ID2EN = {}, {}, {}, {}, {}
for L in course["lessons"] + course.get("packs", []):
    for w in L["w"]:
        en, pr, uz, em = w.split("|"); WORDS.setdefault(en, []).append(uz); UZ2EN.setdefault(uz, en); ID2EN[L["id"] + ":" + slug(en)] = en
    for s in L.get("s", []):
        uz, en, *_ = s.split("|"); SENTS[uz] = en
    for q in L.get("qa", []):
        a = q.split("|"); QA[a[0]] = a[1]
assert pid in [p["id"] for p in course.get("packs", [])], f"{pid} is not in src/course.json"


def answer(page):
    b = page.locator("#stBody")
    if b.locator(".ask").count():
        target = [QA[b.locator(".ask b").inner_text().strip()]]
    elif b.locator(".opt").count():
        if b.locator(".en.md").count(): target = WORDS[b.locator(".en.md").inner_text().strip()]
        elif b.locator(".ear").count(): target = [ID2EN[b.locator(".ear").get_attribute("data-v")]]
        else: target = [UZ2EN[b.locator(".uz.lg").inner_text().strip()]]
    else:
        target = None
    if b.locator(".opt").count():
        opts = b.locator(".opt"); texts = [opts.nth(i).inner_text().split("\n")[-1].strip() for i in range(opts.count())]
        opts.nth(next(i for i, t in enumerate(texts) if t in target)).click(); return "q"
    if b.locator(".mi").count():
        left = page.locator(".match .col").nth(0).locator(".mi"); right = page.locator(".match .col").nth(1).locator(".mi")
        rt = [right.nth(i).inner_text().strip() for i in range(right.count())]
        for i in range(left.count()):
            en = left.nth(i).inner_text().strip(); uz = [u for u in WORDS[en] if u in rt][0]
            left.nth(i).click(); right.nth(rt.index(uz)).click()
        return "q"
    if page.locator("#bank").count():
        en = SENTS[page.locator(".srcs p").inner_text().strip()]
        for t in [re.sub(r"^[^A-Za-z0-9']+|[^A-Za-z0-9']+$", "", t) for t in en.split(" ")]:
            if not t: continue
            tiles = page.locator("#bank .tile:not(.used)")
            for i in range(tiles.count()):
                if tiles.nth(i).inner_text().strip() == t: tiles.nth(i).click(); break
        page.click("#chk"); return "q"
    if page.locator("#tin").count():
        page.fill("#tin", ID2EN[b.locator(".sbtn[data-act=sayw]").get_attribute("data-v")]); page.click("#chk"); return "q"
    if page.locator("#stFoot .btn[data-act=next]").count():
        page.click("#stFoot .btn[data-act=next]"); return "next"
    return "unknown"


def run_session(page, name):
    stuck = 0
    for _ in range(200):
        if page.locator("#stBody > .done").count(): return True
        kind = answer(page); page.wait_for_timeout(40)
        if kind != "next" and page.locator("#stFoot .btn[data-act=next]").count() and not page.locator("#stBody > .done").count():
            page.click("#stFoot .btn[data-act=next]")
        stuck = stuck + 1 if kind == "unknown" else 0
        if stuck > 5: break
        page.wait_for_timeout(30)
    page.screenshot(path=os.path.join(os.path.dirname(WWW), "build", f"smoke_{name}.png"))
    print(f"{name} did not finish; screen saved to build/smoke_{name}.png; step text:", page.locator("#stBody").inner_text()[:300])
    return False


errors = []
chrome = next((p for p in ["/usr/bin/google-chrome", shutil.which("chromium") or "", shutil.which("google-chrome") or ""] if p and os.path.exists(p)), None)
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
    ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    ctx.add_init_script("window.__ingliz_test_pro = true; window.AndroidApp = {info: () => '{\"content\":0,\"code\":2}', checkUpdate: () => {}, reload: () => {}, copy: () => {}, load: () => '', store: () => {}};")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("file://" + os.path.join(WWW, "index.html")); page.wait_for_timeout(800)
    n = len(course["lessons"])
    page.evaluate("n => { const lv = {}; for (let i = 1; i <= n; i++) lv['l' + i] = 3; localStorage.setItem('ingliz-noldan-1', JSON.stringify({v: 1, t: Date.now(), lv})); }", n)
    page.reload(); page.wait_for_timeout(800)
    row = page.locator(f".row[data-v={pid}]")
    ok = row.count() == 1 and row.get_attribute("data-act") == "lesson"
    print("pack row shown and open:", ok)
    if ok:
        row.scroll_into_view_if_needed(); row.click(); page.wait_for_timeout(200); page.click(".shf .btn"); page.wait_for_timeout(300)
        learned = run_session(page, "learn")
        tested = False
        if learned:
            page.click("#stFoot .btn[data-act=test]"); page.wait_for_timeout(300)
            tested = run_session(page, "test")
        st = page.evaluate("JSON.parse(localStorage.getItem('ingliz-noldan-1')).lv")
        ok = learned and tested and st.get(pid) == 3
        print("learn + test done, pack mastered:", ok, "| audio loaded:", page.locator(f"script[src='audio/{pid}.js']").count() == 1)
    br.close()
if errors: print("page errors:", errors[:5])
print("SMOKE TEST", "PASSED" if ok and not errors else "FAILED")
sys.exit(0 if ok and not errors else 1)
