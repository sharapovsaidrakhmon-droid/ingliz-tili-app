"""The German app with the sales bot: the buy button opens the bot with start=de_<ID>_<plan>, a code the bot signed for
the German app (DE1., context NEMIS-OBUNA-1) activates, an English (IT1.) or Russian (RU1.) code does not, and the paid
lessons open.
Run the bot's own test first (bot/test_bot.py on the main branch): it writes /tmp/bot_test_out.json with the local
test bot's public key and the codes it signed.

  python3 -I tools/test_subscription.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import WWW
from playwright.sync_api import sync_playwright

BOT_URL = 'https://ingliz-obuna-bot.ingliz-noldan.workers.dev/info'
PROD_BOT_KEY = 'H11D4uGe17XLsR7AP3iBlS1ukOJF1TB-hksvMsDCZDc'
FAILS = []


def check(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  [{str(info)[:300]}]'))
    if not cond: FAILS.append(name)


out = json.load(open('/tmp/bot_test_out.json'))
DID = out['did_de']
BRIDGE = """
window.AndroidApp = {
  info: () => JSON.stringify({content: 1, code: 1}), checkUpdate: () => {}, reload: () => {},
  copy: t => { window.__copied = t; }, paste: () => window.__clip || '',
  deviceId: () => '%s',
  load: () => localStorage.getItem('__native') || '', store: s => localStorage.setItem('__native', s)
};""" % DID
html = open(os.path.join(WWW, 'index.html'), encoding='utf-8').read()
assert html.count(PROD_BOT_KEY) == 1
tmp = os.path.join(WWW, '__test_sub.html')
open(tmp, 'w', encoding='utf-8').write(html.replace(PROD_BOT_KEY, out['pub']))   # trust the local test bot's key instead
PAGE = 'file://' + tmp
went, errors = [], []
try:
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        ctx.add_init_script(BRIDGE)
        ctx.route(BOT_URL, lambda r: r.fulfill(status=200, headers={'access-control-allow-origin': '*', 'content-type': 'application/json'},
                                               body=json.dumps({'bot': 'test_obuna_bot', 'pub': out['pub'], 'ready': True})))
        ctx.route('https://t.me/**', lambda r: (went.append(r.request.url), r.fulfill(status=200, body='telegram')))
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(PAGE); page.wait_for_timeout(700)
        check('lesson 11 is locked behind the subscription', page.locator('.row[data-v=l11]').get_attribute('data-act') == 'sub')
        page.click('.tab[data-v=sub]'); page.wait_for_timeout(800)
        t = page.locator('#view').inner_text()
        check('subscription page: free part and prices', 'alifbo va 10 ta dars' in t and '25' in t and '200' in t, t[:300])
        went.clear(); page.click('#view [data-act=tgsub]'); page.wait_for_timeout(900)
        check('buy button opens the bot with de_<ID>_m', went == [f"https://t.me/test_obuna_bot?start=de_{DID.replace('-', '')}_m"], went)
        page.goto(PAGE); page.wait_for_timeout(600); page.click('.tab[data-v=sub]'); page.wait_for_timeout(600)
        page.fill('#view #licin', out['code']); page.click('#view [data-act=activate]'); page.wait_for_timeout(300)
        toast = page.locator('#toast').inner_text()
        check('an English-app code (IT1.) is refused', 'Obuna faollashtirildi' not in toast, toast)
        page.fill('#view #licin', out['code_ru']); page.click('#view [data-act=activate]'); page.wait_for_timeout(300)
        toast = page.locator('#toast').inner_text()
        check('a Russian-app code (RU1.) is refused', 'Obuna faollashtirildi' not in toast, toast)
        page.fill('#view #licin', out['code_de']); page.click('#view [data-act=activate]'); page.wait_for_timeout(400)
        toast = page.locator('#toast').inner_text()
        check('a German code signed by the bot activates', 'Obuna faollashtirildi' in toast, toast)
        page.click('.tab[data-v=home]'); page.wait_for_timeout(400)
        check('paid lessons and packs open after activation', page.locator('.row[data-v=l11]').get_attribute('data-act') in ('locked', 'lesson') and page.locator('.row[data-v=p1]').get_attribute('data-act') != 'sub')
        br.close()
finally:
    os.remove(tmp)
check('no page errors', not errors, errors)
print('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}')
sys.exit(1 if FAILS else 0)
