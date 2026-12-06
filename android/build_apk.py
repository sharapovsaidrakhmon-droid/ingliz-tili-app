"""Build the offline Android APK «Nemis tili — noldan». Its bundled lessons are an exact copy of www/ on the `nemis` branch
(built by tools/build_feed.py), so a fresh install starts at the feed's current content version.
Work folder: ROOT (outside the repository) holds proj/ (a copy of this android/ folder), the SDK and the signing key
release.jks + release.pass — the key is made on the first build and must never be committed or lost: updates of
the installed app must be signed with the same key."""
import glob, json, os, secrets, shutil, subprocess, sys

ROOT = "/home/claude/android-de"
SDK = "/home/claude/android/sdk"          # shared with the English app's build
FEED = "/home/claude/nemis-tili-app/www"
PROJ = f"{ROOT}/proj"
BT = f"{SDK}/build-tools/35.0.0"
PLAT = f"{SDK}/platforms/android-34/android.jar"
B = f"{ROOT}/build"
OUT = f"{ROOT}/Nemis-tili-noldan.apk"
VERSION_CODE, VERSION_NAME = "1", "1.0"

def run(*cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        print("FAILED:", " ".join(cmd)[:200]); print(r.stdout[-3000:]); print(r.stderr[-3000:]); sys.exit(1)
    return r.stdout

# 1) the lessons: the update feed, unchanged (manifest.txt included)
www = f"{PROJ}/assets/www"
shutil.rmtree(www, ignore_errors=True); shutil.copytree(FEED, www)
mf = open(f"{www}/manifest.txt").read().splitlines()
assert mf[0].startswith("version ") and "IS_APP = true;" in open(f"{www}/index.html", encoding="utf-8").read()
print("assets: copied from the feed,", mf[0], "-", len([l for l in mf if l.startswith("f ")]), "files")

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
    run("keytool", "-genkeypair", "-keystore", ks, "-storepass", pw, "-keypass", pw, "-alias", "nemis",
        "-keyalg", "RSA", "-keysize", "2048", "-validity", "12000", "-dname", "CN=Nemis tili, O=Nemis tili, C=UZ")
pw = open(pw_file).read().strip()
run(f"{BT}/apksigner", "sign", "--ks", ks, "--ks-pass", f"pass:{pw}", "--key-pass", f"pass:{pw}",
    "--ks-key-alias", "nemis", "--out", OUT, f"{B}/aligned.apk")

# 5) checks
print(run(f"{BT}/apksigner", "verify", "--verbose", OUT).strip().splitlines()[:5])
badge = run(f"{BT}/aapt2", "dump", "badging", OUT)
print("\n".join(l for l in badge.splitlines() if l.startswith(("package:", "sdkVersion", "targetSdkVersion", "application-label:", "launchable-activity"))))
print("APK size:", round(os.path.getsize(OUT) / 1e6, 2), "MB")
