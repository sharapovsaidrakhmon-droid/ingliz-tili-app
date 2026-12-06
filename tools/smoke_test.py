"""Open www/index.html in headless Chrome like the Android app does and work through a lesson or a pack:
learn it, pass its test(s), and check it is marked as mastered with no page errors.
Later lessons and packs need a subscription in the app; the test switches it on with window.__nemis_test_pro.

  python3 -I tools/smoke_test.py p11          a pack: learn + final test
  python3 -I tools/smoke_test.py l24          a lesson: learn + both tests (dialog, replies, tiles, letters)
"""
import os, re, shutil, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BUILD, WWW, load_course, slug

KEY = "nemis-noldan-1"
pid = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("playwright is not installed: pip install --break-system-packages playwright")

course = load_course()
WORDS, UZ2DE, SENTS, QA, ID2DE = {}, {}, {}, {}, {}
for L in course["lessons"] + course.get("packs", []):
    for w in L["w"]:
        de, pr, uz, em = w.split("|"); WORDS.setdefault(de, []).append(uz); UZ2DE.setdefault(uz, de); ID2DE[L["id"] + ":" + slug(de)] = de
    for s in L.get("s", []):
        uz, de, *_ = s.split("|"); SENTS[uz] = de
    for q in L.get("qa", []):
        a = q.split("|"); QA.setdefault(a[0], []).append(a[1])     # the same question can be asked in two lessons
ids = [L["id"] for L in course["lessons"]]
is_pack = pid in [p["id"] for p in course.get("packs", [])]
assert is_pack or pid in ids, f"{pid} is not in src/course.json"
nfc = lambda t: unicodedata.normalize("NFC", t.strip())


def answer(page):
    b = page.locator("#stBody")
    if b.locator(".ask").count():
        target = QA[nfc(b.locator(".ask b").inner_text())]
    elif b.locator(".opt").count():
        if b.locator(".en.md").count(): target = WORDS[nfc(b.locator(".en.md").inner_text())]
        elif b.locator(".ear").count(): target = [ID2DE[b.locator(".ear").get_attribute("data-v")]]
        else: target = [UZ2DE[nfc(b.locator(".uz.lg").inner_text())]]
    else:
        target = None
    if b.locator(".opt").count():
        opts = b.locator(".opt"); texts = [nfc(opts.nth(i).inner_text().split("\n")[-1]) for i in range(opts.count())]
        opts.nth(next(i for i, t in enumerate(texts) if t in target)).click(); return "q"
    if b.locator(".mi").count():
        left = page.locator(".match .col").nth(0).locator(".mi"); right = page.locator(".match .col").nth(1).locator(".mi")
        rt = [nfc(right.nth(i).inner_text()) for i in range(right.count())]
        for i in range(left.count()):
            de = nfc(left.nth(i).inner_text()); uz = [u for u in WORDS[de] if u in rt][0]
            left.nth(i).click(); right.nth(rt.index(uz)).click()
        return "q"
    if page.locator("#bank.lw").count():                       # write a word: tap its letters (a noun without its article)
        word = re.sub(r"^(der|die|das) ", "", ID2DE[b.locator(".sbtn[data-act=sayw]").get_attribute("data-v")])
        for ch in word:
            tiles = page.locator("#bank .tile:not(.used)")
            for i in range(tiles.count()):
                if tiles.nth(i).inner_text().strip() == ch: tiles.nth(i).click(); break
        page.click("#chk"); return "q"
    if page.locator("#bank").count():                          # build a sentence from word tiles
        de = SENTS[nfc(page.locator(".srcs p").inner_text())]
        for t in [re.sub(r"^[^\w’]+|[^\w’]+$", "", x) for x in de.split(" ")]:
            if not t: continue
            tiles = page.locator("#bank .tile:not(.used)")
            for i in range(tiles.count()):
                if nfc(tiles.nth(i).inner_text()) == t: tiles.nth(i).click(); break
        page.click("#chk"); return "q"
    if page.locator("#stFoot .btn[data-act=next]").count():
        page.click("#stFoot .btn[data-act=next]"); return "next"
    return "unknown"


def run_session(page, name):
    stuck = 0
    for _ in range(260):
        if page.locator("#stBody > .done").count(): return True
        kind = answer(page); page.wait_for_timeout(40)
        if kind != "next" and page.locator("#stFoot .btn[data-act=next]").count() and not page.locator("#stBody > .done").count():
            page.click("#stFoot .btn[data-act=next]")
        stuck = stuck + 1 if kind == "unknown" else 0
        if stuck > 5: break
        page.wait_for_timeout(30)
    os.makedirs(BUILD, exist_ok=True)
    page.screenshot(path=os.path.join(BUILD, f"smoke_{name}.png"))
    print(f"{name} did not finish; screen saved to build/smoke_{name}.png; step text:", page.locator("#stBody").inner_text()[:300])
    return False


errors = []
chrome = next((p for p in ["/usr/bin/google-chrome", shutil.which("chromium") or "", shutil.which("google-chrome") or ""] if p and os.path.exists(p)), None)
with sync_playwright() as p:
    br = p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
    ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    ctx.add_init_script("window.__nemis_test_pro = true; window.AndroidApp = {info: () => '{\"content\":0,\"code\":1}', checkUpdate: () => {}, reload: () => {}, copy: () => {}, load: () => '', store: () => {}};")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("file://" + os.path.join(WWW, "index.html")); page.wait_for_timeout(800)
    upto = len(ids) if is_pack else ids.index(pid)              # lessons before this one count as mastered
    page.evaluate("([n, key]) => { const lv = {}; for (let i = 1; i <= n; i++) lv['l' + i] = 3; localStorage.setItem(key, JSON.stringify({v: 1, t: Date.now(), lv})); }", [upto, KEY])
    page.reload(); page.wait_for_timeout(800)
    row = page.locator(f".row[data-v={pid}]")
    ok = row.count() == 1 and row.get_attribute("data-act") == "lesson"
    print("row shown and open:", ok)
    if ok:
        row.scroll_into_view_if_needed(); row.click(); page.wait_for_timeout(200); page.click(".shf .btn"); page.wait_for_timeout(300)
        done = run_session(page, "learn")
        for t in range(1 if is_pack else 2):
            if not done: break
            page.click("#stFoot .btn[data-act=test]"); page.wait_for_timeout(300)
            done = run_session(page, f"test{t + 1}")
        st = page.evaluate(f"JSON.parse(localStorage.getItem('{KEY}')).lv")
        ok = done and st.get(pid) == 3
        print("learn + tests done, mastered:", ok, "| audio loaded:", page.locator(f"script[src='audio/{pid}.js']").count() == 1)
    br.close()
if errors: print("page errors:", errors[:5])
print("SMOKE TEST", "PASSED" if ok and not errors else "FAILED")
sys.exit(0 if ok and not errors else 1)
