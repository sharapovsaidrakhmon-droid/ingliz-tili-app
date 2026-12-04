"""Rebuild www/ (the folder the Android app downloads updates from).

  python3 -I tools/build_feed.py          rebuild, keep the content version
  python3 -I tools/build_feed.py --bump   rebuild and raise the content version by 1 if anything changed

Steps: src/app.html + src/course.json -> www/index.html (offline app flavour), new audio from build/audio/<id>.json
-> www/audio/<id>.js, check that every lesson and pack has all its audio, then write www/manifest.txt
(sha-256 + size of every file). Installed apps compare that manifest with their own and download only what changed.
"""
import base64, glob, hashlib, json, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BUILD, SRC, WWW, audio_keys, load_course, read_audio_js

DEFAULT_APK = "apk 1 https://github.com/sharapovsaidrakhmon-droid/ingliz-tili-app/raw/rus/apk/Rus-tili-noldan.apk"
# Noto Sans (variable weight) in two files (Cyrillic with the stress mark U+0301; Latin, which has the Uzbek ‘ ’), split like Google Fonts does
NOTO = [("noto-cyrillic", "U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116"),
          ("noto-latin", "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")]


def page(course):
    html = open(os.path.join(SRC, "app.html"), encoding="utf-8").read()
    data = json.dumps(course, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    silent = base64.b64encode(open(os.path.join(SRC, "silent.mp3"), "rb").read()).decode()
    assert html.count("/*COURSE*/null") == 1 and html.count("/*SILENT*/") == 1
    html = html.replace("/*COURSE*/null", data).replace("/*SILENT*/", silent)
    # offline: local fonts instead of Google Fonts, and switch on the app mode
    for l in ['<link rel="preconnect" href="https://fonts.googleapis.com">\n',
              '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n']:
        assert html.count(l) == 1, l
        html = html.replace(l, "")
    start = html.index('<link href="https://fonts.googleapis.com/css2')
    end = html.index(">", start) + 1
    faces = "".join('@font-face{font-family:"Noto Sans";src:url(fonts/%s.woff2) format("woff2");font-weight:100 900;font-display:swap;unicode-range:%s}' % f
                    for f in NOTO)
    html = html[:start] + ('<style>' + faces +
                           '@font-face{font-family:"Caveat";src:url(fonts/caveat.woff2) format("woff2");font-weight:400 700;font-display:swap}</style>') + html[end:]
    assert html.count("const IS_APP = /*APP*/false;") == 1
    html = html.replace("const IS_APP = /*APP*/false;", "const IS_APP = true;")
    assert "fonts.googleapis" not in html
    return html


def check_script(html):
    node = shutil.which("node")
    if not node:
        print("note: node not found, script syntax not checked"); return
    js = re.findall(r"<script>(.*?)</script>", html, re.S)
    p = os.path.join(BUILD, "check.js"); open(p, "w", encoding="utf-8").write("\n;\n".join(js))
    r = subprocess.run([node, "--check", p], capture_output=True, text=True)
    if r.returncode: sys.exit("script syntax error:\n" + r.stderr[-2000:])


def main():
    bump = "--bump" in sys.argv
    os.makedirs(BUILD, exist_ok=True); os.makedirs(os.path.join(WWW, "audio"), exist_ok=True); os.makedirs(os.path.join(WWW, "fonts"), exist_ok=True)
    course = load_course()
    html = page(course); check_script(html)
    open(os.path.join(WWW, "index.html"), "w", encoding="utf-8").write(html)
    for f in glob.glob(os.path.join(SRC, "fonts", "*.woff2")):
        shutil.copyfile(f, os.path.join(WWW, "fonts", os.path.basename(f)))
    added = []
    for p in sorted(glob.glob(os.path.join(BUILD, "audio", "*.json"))):
        j = open(p).read(); json.loads(j)
        out = os.path.join(WWW, "audio", os.path.basename(p)[:-5] + ".js")
        new = "__A(" + j + ");\n"
        if not os.path.exists(out) or open(out, encoding="utf-8").read() != new:
            open(out, "w", encoding="utf-8").write(new); added.append(os.path.basename(out))

    missing = []
    for L in course["lessons"] + course.get("packs", []):
        p = os.path.join(WWW, "audio", L["id"] + ".js")
        have = read_audio_js(p) if os.path.exists(p) else {}
        missing += [(L["id"], k) for k in audio_keys(L) if k not in have]
    abc = read_audio_js(os.path.join(WWW, "audio", "abc.js"))
    missing += [("abc", r[0]) for r in course["abc"] if "abc-" + r[0].lower() not in abc]
    if missing:
        sys.exit(f"missing audio ({len(missing)}): {missing[:10]} — run tools/make_audio.py for those ids first")

    mpath = os.path.join(WWW, "manifest.txt")
    old = open(mpath).read().splitlines() if os.path.exists(mpath) else []
    # compare with the last committed manifest, so an earlier rebuild without --bump cannot hide a change
    try:
        old = subprocess.run(["git", "-C", os.path.dirname(WWW), "show", "HEAD:www/manifest.txt"],
                             capture_output=True, text=True, check=True).stdout.splitlines() or old
    except Exception:
        pass
    version = next((int(l.split()[1]) for l in old if l.startswith("version ")), 1)
    apk = next((l for l in old if l.startswith("apk ")), DEFAULT_APK)
    files = []
    for p in sorted(glob.glob(os.path.join(WWW, "**", "*"), recursive=True)):
        rel = os.path.relpath(p, WWW).replace(os.sep, "/")
        if os.path.isfile(p) and rel != "manifest.txt":
            data = open(p, "rb").read()
            files.append(f"f {hashlib.sha256(data).hexdigest()} {len(data)} {rel}")
    changed = sorted(set(files) ^ set(l for l in old if l.startswith("f ")))
    if changed and bump:
        version += 1
    open(mpath, "w").write("\n".join([f"version {version}", apk] + files) + "\n")
    print(f"www ready: content version {version}, {len(files)} files, changed entries: {len(changed)}, new/updated audio: {added or 'none'}")
    if changed and not bump:
        print("note: files changed but the version was not raised — installed apps will NOT pick this up. Use --bump.")


if __name__ == "__main__":
    main()
