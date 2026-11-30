"""Builds dist/worker.js from src/bot.js: the file's exact text, then the module export.
Keeping the export outside src/bot.js lets the same text be sent through tools that wrap it in a function."""
import hashlib, os, subprocess, sys

BOT = os.path.dirname(os.path.abspath(__file__))
body = open(f'{BOT}/src/bot.js').read()
assert body.endswith('\n') and '//>>END' not in body and 'export ' not in body
src = body + 'export default worker;\n'
os.makedirs(f'{BOT}/dist', exist_ok=True)
out = f'{BOT}/dist/worker.js'
tmp = out + '.tmp.mjs'
open(tmp, 'w').write(src)
r = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
os.remove(tmp)
if r.returncode:
    sys.exit(r.stderr)
if not os.path.exists(out) or open(out).read() != src:   # only touch the file when it changed (wrangler dev watches it)
    open(out, 'w').write(src)
print(out, len(src.encode()), 'bytes, sha256', hashlib.sha256(src.encode()).hexdigest())
