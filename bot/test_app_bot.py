"""The app's buy button with the sales bot: falls back to the channel until the bot is ready, then opens the bot with
this phone's ID; and a code signed by the bot (WebCrypto Ed25519, from test_bot.py) activates in the app."""
import json, os, sys
from playwright.sync_api import sync_playwright

WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'www')
BOT_URL = 'https://ingliz-obuna-bot.ingliz-noldan.workers.dev/info'
PROD_BOT_KEY = 'H11D4uGe17XLsR7AP3iBlS1ukOJF1TB-hksvMsDCZDc'
DID = 'K7Q2-M9XD'
FAILS = []


def check(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  [{str(info)[:300]}]'))
    if not cond: FAILS.append(name)


BRIDGE = """
window.AndroidApp = {
  info: () => JSON.stringify({content: 6, code: 3}), checkUpdate: () => {}, reload: () => {},
  copy: t => { window.__copied = t; }, paste: () => window.__clip || '',
  deviceId: () => '%s',
  load: () => localStorage.getItem('__native') || '', store: s => localStorage.setItem('__native', s)
};""" % DID

out = json.load(open('/tmp/bot_test_out.json'))   # written by test_bot.py: the local bot's public key and a code it signed
html = open(f'{WWW}/index.html').read()
assert html.count(PROD_BOT_KEY) == 1
tmp = f'{WWW}/__test_bot.html'
open(tmp, 'w').write(html.replace(PROD_BOT_KEY, out['pub']))   # same app, trusting the local test bot's key instead
PAGE = 'file://' + tmp

info = {'body': {'bot': None, 'pub': out['pub'], 'ready': False}}
went = []
errors = []
try:
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(BRIDGE)
        ctx.route(BOT_URL, lambda r: r.fulfill(status=200, headers={'access-control-allow-origin': '*', 'content-type': 'application/json'}, body=json.dumps(info['body'])))
        ctx.route('https://t.me/**', lambda r: (went.append(r.request.url), r.fulfill(status=200, body='telegram')))
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(PAGE); page.wait_for_timeout(600)

        def tab_sub():
            page.click('.tab[data-v=sub]'); page.wait_for_timeout(600)
            return page.locator('#view').inner_text()

        def sheet_sub():   # the same page as a sheet, from Settings
            page.click('[data-act=settings]'); page.wait_for_timeout(200)
            page.click('#sheet [data-act=sub]'); page.wait_for_timeout(600)
            return page.locator('#sheet').inner_text()

        t = tab_sub()
        check('bot not ready: channel steps, link and button shown', all(x in t for x in ['Obuna olish tartibi', '«AI_ÕQUVCHI» kanali', '💬', 'Click yoki Payme', 't.me/+14xYpjFw0Hs3NDUy']) and page.locator('#view [data-act=tgsub]').inner_text() == 'Telegram kanaliga o‘tish', t[:600])
        check('the link itself opens the channel', page.locator('#view .tgbox a').get_attribute('href') == 'https://t.me/+14xYpjFw0Hs3NDUy')
        page.click('#view [data-act=copytg]'); page.wait_for_timeout(200)
        prices = lambda where: [(x.get_attribute('data-v'), x.get_attribute('aria-checked'), x.inner_text()) for x in page.locator(where + ' [data-act=plan]').all()]
        pr = prices('#view')
        check('1 oy is selected by default', [(a, b) for a, b, _ in pr] == [('m', 'true'), ('y', 'false')] and pr[0][2].replace('\u00a0', ' ').startswith('25 000') and '✓ 1 oy' in pr[0][2], pr)
        page.click('#view [data-act=plan][data-v=y]'); page.wait_for_timeout(150)
        pr = prices('#view')
        check('tapping 1 yil selects it (and only it)', [(a, b) for a, b, _ in pr] == [('m', 'false'), ('y', 'true')] and '✓' in pr[1][2] and '✓' not in pr[0][2], pr)
        page.click('#view [data-act=plan][data-v=m]'); page.wait_for_timeout(150)
        pr = prices('#view')
        check('tapping 1 oy selects it again', [(a, b) for a, b, _ in pr] == [('m', 'true'), ('y', 'false')], pr)
        check('the link can be copied', page.evaluate('window.__copied') == 'https://t.me/+14xYpjFw0Hs3NDUy' and 'nusxalandi' in page.locator('#toast').inner_text())
        page.click('#view [data-act=tgsub]'); page.wait_for_timeout(500)
        copied = page.evaluate('window.__copied') or ''
        page.wait_for_timeout(2200)
        check('bot not ready: button goes to the channel with the ID copied', went and went[-1].startswith('https://t.me/+14xYpjFw0Hs3NDUy') and DID in copied, (went, copied))
        check('the copied message names the tariff (1 oy)', '1 oylik' in copied and '25' in copied, copied)
        page.goto(PAGE); page.wait_for_timeout(600); tab_sub()
        page.click('#view [data-act=plan][data-v=y]'); page.wait_for_timeout(150)
        page.click('#view [data-act=tgsub]'); page.wait_for_timeout(500)
        copied = page.evaluate('window.__copied') or ''
        page.wait_for_timeout(2200)
        check('…and 1 yil when that is picked', '1 yillik' in copied and '200' in copied, copied)

        page.goto(PAGE); page.wait_for_timeout(600)
        info['body'] = {'bot': 'test_obuna_bot', 'pub': out['pub'], 'ready': True}
        t = sheet_sub()
        check('bot ready: the sheet redraws with the bot steps', 'bot ochiladi' in t and '💬' not in t and 'Savollar uchun kanalimiz' in t, t[:600])
        went.clear(); page.click('#sheet [data-act=tgsub]'); page.wait_for_timeout(800)
        check('button opens the bot with this phone’s ID and the tariff (1 oy)', went == ['https://t.me/test_obuna_bot?start=K7Q2M9XD_m'], went)
        page.goto(PAGE); page.wait_for_timeout(600); t = sheet_sub()
        page.click('#sheet [data-act=plan][data-v=y]'); page.wait_for_timeout(150)
        went.clear(); page.click('#sheet [data-act=tgsub]'); page.wait_for_timeout(800)
        check('…and with 1 yil when that is picked', went == ['https://t.me/test_obuna_bot?start=K7Q2M9XD_y'], went)

        page.goto(PAGE); page.wait_for_timeout(600)
        ctx.unroute(BOT_URL)
        ctx.route(BOT_URL, lambda r: r.abort())   # offline: the remembered bot name is used
        t = tab_sub()
        check('offline: the remembered bot is used straight away', 'bot ochiladi' in t, t[:200])
        went.clear(); page.click('#view [data-act=tgsub]'); page.wait_for_timeout(800)
        check('offline: button still opens the bot', went == ['https://t.me/test_obuna_bot?start=K7Q2M9XD_m'], went)

        page.goto(PAGE); page.wait_for_timeout(600)
        tab_sub()
        page.fill('#view #licin', out['code']); page.click('#view [data-act=activate]'); page.wait_for_timeout(300)
        toast = page.locator('#toast').inner_text()
        check('a code signed by the bot activates in the app', 'Obuna faollashtirildi' in toast, toast)
        t = sheet_sub()
        check('subscription shown as active', 'Obunangiz faol' in t, t[:200])
        page.goto(PAGE); page.wait_for_timeout(400); page.evaluate("localStorage.removeItem('ingliz-noldan-1:bot')")
        check('no page errors', not errors, errors)
        br.close()
finally:
    os.remove(tmp)
print('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}')
sys.exit(1 if FAILS else 0)
