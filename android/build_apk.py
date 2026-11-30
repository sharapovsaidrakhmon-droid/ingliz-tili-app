"""Build the offline Android APK from the web build in /home/claude/app/dist."""
import glob, json, os, secrets, shutil, subprocess, sys

ROOT = "/home/claude/android"
DIST = "/home/claude/app/dist"
PROJ = f"{ROOT}/proj"
BT = f"{ROOT}/sdk/build-tools/35.0.0"
PLAT = f"{ROOT}/sdk/platforms/android-34/android.jar"
B = f"{ROOT}/build"
OUT = f"{ROOT}/IngilizTili.apk"
VERSION_CODE, VERSION_NAME = "2", "1.1"
# Course content version. Bump it (and publish feed/www) to update installed apps over the internet.
CONTENT_VERSION = 2
APK_PAGE = "https://github.com/sharapovsaidrakhmon-droid/ingliz-tili-app/releases/latest"

def run(*cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        print("FAILED:", " ".join(cmd)[:200]); print(r.stdout[-3000:]); print(r.stderr[-3000:]); sys.exit(1)
    return r.stdout

# 1) web assets for offline use
www = f"{PROJ}/assets/www"
shutil.rmtree(f"{www}/audio", ignore_errors=True); os.makedirs(f"{www}/audio")
html = open(f"{DIST}/index.html", encoding="utf-8").read()
links = ['<link rel="preconnect" href="https://fonts.googleapis.com">\n',
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n']
for l in links:
    assert html.count(l) == 1, l
    html = html.replace(l, "")
start = html.index('<link href="https://fonts.googleapis.com/css2')
end = html.index(">", start) + 1
html = html[:start] + ('<style>@font-face{font-family:"Lexend";src:url(fonts/lexend.woff2) format("woff2");font-weight:100 900;font-display:swap}'
                       '@font-face{font-family:"Caveat";src:url(fonts/caveat.woff2) format("woff2");font-weight:400 700;font-display:swap}</style>') + html[end:]
assert html.count("const IS_APP = /*APP*/false;") == 1
html = html.replace("const IS_APP = /*APP*/false;", "const IS_APP = true;")
assert "fonts.googleapis" not in html
open(f"{www}/index.html", "w", encoding="utf-8").write(html)
n = 0
for p in sorted(glob.glob(f"{DIST}/audio/*.json")):
    j = open(p).read(); json.loads(j)
    open(f"{www}/audio/{os.path.basename(p)[:-5]}.js", "w").write("__A(" + j + ");\n"); n += 1
print("assets: index.html +", n, "audio bundles")

# manifest.txt: what the updater compares against the feed (sha-256 + size of every file)
import hashlib
lines = [f"version {CONTENT_VERSION}", f"apk {VERSION_CODE} {APK_PAGE}"]
for p in sorted(glob.glob(f"{www}/**/*", recursive=True)):
    rel = os.path.relpath(p, www)
    if os.path.isfile(p) and rel != "manifest.txt":
        data = open(p, "rb").read()
        lines.append(f"f {hashlib.sha256(data).hexdigest()} {len(data)} {rel}")
open(f"{www}/manifest.txt", "w").write("\n".join(lines) + "\n")
print("manifest:", len(lines) - 2, "files, content version", CONTENT_VERSION)
# the same folder, ready to publish as the update feed
shutil.rmtree(f"{ROOT}/feed/www", ignore_errors=True); shutil.copytree(www, f"{ROOT}/feed/www")

# 2) compile resources, link manifest + assets
shutil.rmtree(B, ignore_errors=True)
for d in ("res", "gen", "classes", "dex"): os.makedirs(f"{B}/{d}")
run(f"{BT}/aapt2", "compile", "--dir", f"{PROJ}/res", "-o", f"{B}/res/res.zip")
run(f"{BT}/aapt2", "link", "-o", f"{B}/base.apk", "-I", PLAT, "--manifest", f"{PROJ}/AndroidManifest.xml",
    "--java", f"{B}/gen", "--min-sdk-version", "21", "--target-sdk-version", "34",
    "--version-code", VERSION_CODE, "--version-name", VERSION_NAME, "-A", f"{PROJ}/assets", f"{B}/res/res.zip")

# 3) Java -> dex
srcs = glob.glob(f"{PROJ}/src/**/*.java", recursive=True) + glob.glob(f"{B}/gen/**/*.java", recursive=True)
run("javac", "-source", "8", "-target", "8", "-nowarn", "-Xlint:-options", "-encoding", "UTF-8",
    "-bootclasspath", PLAT, "-classpath", PLAT, "-d", f"{B}/classes", *srcs)
classes = glob.glob(f"{B}/classes/**/*.class", recursive=True)
run(f"{BT}/d8", "--release", "--min-api", "21", "--lib", PLAT, "--output", f"{B}/dex", *classes)

# 4) add dex, align, sign
shutil.copy(f"{B}/base.apk", f"{B}/unsigned.apk")
run("zip", "-q", "-j", f"{B}/unsigned.apk", f"{B}/dex/classes.dex")
run(f"{BT}/zipalign", "-p", "-f", "4", f"{B}/unsigned.apk", f"{B}/aligned.apk")
ks, pw_file = f"{ROOT}/release.jks", f"{ROOT}/release.pass"
if not os.path.exists(ks):
    pw = secrets.token_urlsafe(18); open(pw_file, "w").write(pw)
    run("keytool", "-genkeypair", "-keystore", ks, "-storepass", pw, "-keypass", pw, "-alias", "ingliz",
        "-keyalg", "RSA", "-keysize", "2048", "-validity", "12000", "-dname", "CN=Ingliz tili, O=Ingliz tili, C=UZ")
pw = open(pw_file).read().strip()
run(f"{BT}/apksigner", "sign", "--ks", ks, "--ks-pass", f"pass:{pw}", "--key-pass", f"pass:{pw}",
    "--ks-key-alias", "ingliz", "--out", OUT, f"{B}/aligned.apk")

# 5) checks
print(run(f"{BT}/apksigner", "verify", "--verbose", OUT).strip().splitlines()[:5])
badge = run(f"{BT}/aapt2", "dump", "badging", OUT)
print("\n".join(l for l in badge.splitlines() if l.startswith(("package:", "sdkVersion", "targetSdkVersion", "application-label:", "launchable-activity"))))
print("APK size:", round(os.path.getsize(OUT) / 1e6, 2), "MB")
