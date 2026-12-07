"""Local end-to-end test: wrangler dev (local D1) + a fake Telegram API that records every call."""
import base64, datetime, http.server, json, os, re, signal, subprocess, sys, threading, time, urllib.parse, urllib.request
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

BOT = os.path.dirname(os.path.abspath(__file__))
B32, NEVER = '0123456789ABCDEFGHJKMNPQRSTVWXYZ', 0xFFFF
def day_number(d): return (d - datetime.date(2026, 1, 1)).days
def bytes_to_id(b):
    n = int.from_bytes(b, 'big'); s = ''.join(B32[(n >> (5 * (7 - i))) & 31] for i in range(8))
    return s[:4] + '-' + s[4:]
os.environ['NO_PROXY'] = os.environ['no_proxy'] = '127.0.0.1,localhost'
ENV = {k: v for k, v in os.environ.items() if k.lower() not in ('http_proxy', 'https_proxy', 'all_proxy')}
W = 'http://127.0.0.1:8787'
PORT = [8787]
TODAY = day_number((datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=5)).date())
CALLS = []
FAILS = []


def check(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  [{str(info)[:300]}]'))
    if not cond: FAILS.append(name)


class FakeTelegram(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    mid = 1000
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get('content-length') or 0)
        body = json.loads(self.rfile.read(n) or b'{}')
        m = re.match(r'^/bot([^/]+)/(\w+)$', self.path)
        token, method = m.group(1), m.group(2)
        CALLS.append({'token': token, 'method': method, 'p': body})
        FakeTelegram.mid += 1
        res = {'getMe': {'id': 1, 'is_bot': True, 'username': 'test_obuna_bot'}}.get(method, {'message_id': FakeTelegram.mid} if method.startswith('send') else True)
        ok = token.startswith('123456:')
        if method == 'getChatMember':   # the bot is an admin only in the test channel -1001234567890
            ok = ok and body.get('chat_id') == -1001234567890
            res = {'status': 'administrator', 'can_post_messages': True, 'user': {'id': body.get('user_id'), 'is_bot': True}} if ok else None
        out = json.dumps({'ok': ok, 'result': res} if ok else {'ok': False, 'error_code': 400, 'description': 'Bad Request: member list is inaccessible'}).encode()
        self.send_response(200); self.send_header('content-type', 'application/json'); self.send_header('content-length', str(len(out))); self.end_headers(); self.wfile.write(out)


def req(path, data=None, headers=None, form=False):
    h = dict(headers or {})
    if data is not None and not form: data = json.dumps(data).encode(); h['content-type'] = 'application/json'
    if form: data = urllib.parse.urlencode(data).encode(); h['content-type'] = 'application/x-www-form-urlencoded'
    for attempt in range(4):   # the local dev proxy sometimes answers 503 while it settles; Telegram retries such deliveries too
        r = urllib.request.Request(W + path, data=data, headers=h, method='POST' if data is not None else 'GET')
        try:
            with urllib.request.urlopen(r, timeout=20) as resp: return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            if e.code == 503 and attempt < 3: time.sleep(1); continue
            return e.code, e.read().decode()


def d1(sql):
    out = subprocess.run(['npx', 'wrangler', 'd1', 'execute', 'ingliz-obuna', '--local', '--json', '--command', sql], cwd=BOT, capture_output=True, text=True, env=ENV)
    time.sleep(1.0)  # let the CLI release the local SQLite file before the dev server writes to it
    try: return json.loads(out.stdout[out.stdout.index('['):])[0]['results']
    except Exception: print(out.stdout[-500:], out.stderr[-500:]); raise


def since(i): return CALLS[i:]
def sent_to(calls, uid, method='sendMessage'): return [c['p'] for c in calls if c['method'] == method and c['p'].get('chat_id') == uid]


def decode(code, pub, ctx=b'INGLIZ-OBUNA-1'):
    u = base64.urlsafe_b64decode(code[4:] + '=' * (-len(code[4:]) % 4)); p, sig = u[:9], u[9:]
    Ed25519PublicKey.from_public_bytes(base64.urlsafe_b64decode(pub + '=' * (-len(pub) % 4))).verify(sig, ctx + p)
    return {'exp': p[1] * 256 + p[2], 'plan': p[3], 'did': bytes_to_id(p[4:9])}


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 9999), FakeTelegram)
threading.Thread(target=srv.serve_forever, daemon=True).start()
subprocess.run(['rm', '-rf', f'{BOT}/.wrangler/state'])
subprocess.run(['npx', 'wrangler', 'd1', 'execute', 'ingliz-obuna', '--local', '--file', 'schema.sql'], cwd=BOT, capture_output=True, env=ENV)
d1("INSERT INTO cfg(k, v) VALUES('setup_key', 'TESTKEY123')")
def start_dev(log):
    global W
    port = PORT[0]; PORT[0] += 1; W = f'http://127.0.0.1:{port}'
    p = subprocess.Popen(['npx', 'wrangler', 'dev', '--local', '--port', str(port), '--var', 'TG_API:http://127.0.0.1:9999', '--var', 'TEST_HOOKS:1'], cwd=BOT, stdout=open(log, 'w'), stderr=subprocess.STDOUT, env=ENV, start_new_session=True)
    ok = 0
    for _ in range(90):
        try:
            if req('/')[0] == 200:
                ok += 1
                if ok >= 2: break
        except Exception: pass
        time.sleep(1)
    time.sleep(2)   # let the runtime settle: early requests can hit a restart
    return p
def stop_dev(p):
    try: os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError: pass
    p.wait(); subprocess.run(['pkill', '-f', 'workerd']); time.sleep(1.5)
dev = start_dev('/tmp/wrangler.log')
try:
    s, b = req('/init?k=TESTKEY123'); pub = json.loads(b)['pub']
    check('init makes the bot key', s == 200 and len(pub) == 43, b)
    check('setup needs the key', req('/setup?k=wrong')[0] == 404 and req('/setup')[0] == 404)
    s, b = req('/setup?k=TESTKEY123'); check('setup form', s == 200 and 'name="token"' in b, s)
    s, b = req('/setup', {'k': 'TESTKEY123', 'token': '999:bad', 'card': 'x'}, form=True)
    check('malformed token refused', 'noto‘g‘ri' in b)
    i = len(CALLS)
    s, b = req('/setup', {'k': 'TESTKEY123', 'token': '123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef123', 'card': '8600 1111 2222 3333 — Said Sh.', 'price_m': '25000', 'price_y': '200000'}, form=True)
    cfgv = {r['k']: r['v'] for r in d1("SELECT k, v FROM cfg WHERE k IN ('wh_secret', 'admin_code', 'bot', 'card')")}
    hook = [c['p'] for c in since(i) if c['method'] == 'setWebhook']
    check('setup connects the bot', 'Bot ishlayapti' in b and cfgv.get('bot') == 'test_obuna_bot' and hook and hook[0]['secret_token'] == cfgv['wh_secret'] and hook[0]['url'].endswith('/tg'), b[:200])
    check('admin link on the success page', f"t.me/test_obuna_bot?start=admin_{cfgv['admin_code']}" in b)
    with urllib.request.urlopen(W + '/info', timeout=20) as r: info, acao = json.loads(r.read()), r.headers.get('access-control-allow-origin')
    check('/info tells the app the bot name (CORS open)', info == {'bot': 'test_obuna_bot', 'pub': pub, 'ready': True} and acao == '*', (info, acao))
    H = {'X-Telegram-Bot-Api-Secret-Token': cfgv['wh_secret']}
    upd = lambda u: req('/tg', u, H)
    msg = lambda uid, text=None, **kw: {'message': dict({'message_id': 1, 'from': {'id': uid, 'first_name': 'U', 'username': f'user{uid}'}, 'chat': {'id': uid, 'type': 'private'}}, **({'text': text} if text else {}), **kw)}
    cb = lambda uid, data, message=None: {'callback_query': {'id': 'q', 'from': {'id': uid}, 'data': data, 'message': message or {'message_id': 5, 'chat': {'id': uid}, 'text': 'x'}}}

    check('webhook without the secret is refused', req('/tg', msg(5, '/start'))[0] == 403)
    i = len(CALLS); upd(msg(100, f"/start admin_{cfgv['admin_code']}"))
    check('seller becomes admin with one tap', any('admini bo‘ldingiz' in p['text'] for p in sent_to(since(i), 100)), [(c['method'], json.dumps(c['p'], ensure_ascii=False)[:160]) for c in since(i)] + [cfgv.get('admin_code')])
    i = len(CALLS); upd(msg(666, '/admin wrongcode'))
    check('wrong admin code refused', any('noto‘g‘ri' in p['text'] for p in sent_to(since(i), 666)))

    i = len(CALLS); upd(msg(200, '/start K7Q2M9XD'))
    p = sent_to(since(i), 200)
    check('app link: bot reads the ID and shows tariffs', p and 'K7Q2-M9XD' in p[0]['text'] and p[0]['reply_markup']['inline_keyboard'][0][0]['callback_data'] == 'plan:m', p)
    i = len(CALLS); upd(cb(200, 'plan:m'))
    p = sent_to(since(i), 200)
    check('tariff → order with card and price', p and 'Buyurtma №1' in p[0]['text'] and '8600 1111 2222 3333' in p[0]['text'] and '25 000 so‘m' in p[0]['text'], p)
    i = len(CALLS); upd(msg(200, photo=[{'file_id': 'small'}, {'file_id': 'big'}], caption='chek'))
    ph = sent_to(since(i), 100, 'sendPhoto')
    check('receipt goes to the seller with ✅/❌', ph and ph[0]['photo'] == 'big' and 'Buyurtma №1' in ph[0]['caption'] and ph[0]['reply_markup']['inline_keyboard'][0][0]['callback_data'] == 'ok:1', ph)
    check('customer told the receipt arrived', any('Chek qabul qilindi' in x['text'] for x in sent_to(since(i), 200)))
    i = len(CALLS); upd(cb(200, 'ok:1'))
    check('customer cannot approve himself', not any('IT1.' in x['text'] for x in sent_to(since(i), 200)))
    adm_msg = {'message_id': 77, 'chat': {'id': 100}, 'photo': [{'file_id': 'big'}], 'caption': ph[0]['caption']}
    i = len(CALLS); upd(cb(100, 'ok:1', adm_msg))
    code_msgs = [x['text'] for x in sent_to(since(i), 200) if 'IT1.' in x['text']]
    code = re.search(r'IT1\.[A-Za-z0-9_-]{98}', code_msgs[0]).group(0) if code_msgs else ''
    d = decode(code, pub) if code else {}
    check('✅ sends a genuine code for 1 month', d == {'exp': TODAY + 30, 'plan': 1, 'did': 'K7Q2-M9XD'}, d)
    check('seller message marked approved', any(c['method'] == 'editMessageCaption' and 'Tasdiqlandi' in c['p']['caption'] for c in since(i)))
    i = len(CALLS); upd(cb(100, 'ok:1', adm_msg))
    check('second tap does not send another code', not any('IT1.' in x['text'] for x in sent_to(since(i), 200)))

    upd(msg(200, 'K7Q2-M9XD')); upd(cb(200, 'plan:y')); upd(msg(200, document={'file_id': 'pdf1', 'mime_type': 'application/pdf'}))
    i = len(CALLS); upd(cb(100, 'ok:2', {'message_id': 78, 'chat': {'id': 100}, 'document': {'file_id': 'pdf1'}, 'caption': 'c'}))
    code2 = re.search(r'IT1\.[A-Za-z0-9_-]{98}', ''.join(x['text'] for x in sent_to(since(i), 200))).group(0)
    check('renewal: 1 year added after the current end', decode(code2, pub)['exp'] == TODAY + 30 + 365)

    upd(msg(300, 'ID: AB12-CD34 iltimos')); upd(cb(300, 'plan:m')); upd(msg(300, photo=[{'file_id': 'p3'}]))
    i = len(CALLS); upd(cb(100, 'no:3', {'message_id': 79, 'chat': {'id': 100}, 'photo': [{'file_id': 'p3'}], 'caption': 'c'}))
    check('❌ tells the customer and sends no code', any('tasdiqlanmadi' in x['text'] for x in sent_to(since(i), 300)) and not any('IT1.' in x['text'] for x in sent_to(since(i), 300)))

    i = len(CALLS); upd(msg(600, '/start AB12CD34_y'))
    p = sent_to(since(i), 600)
    check('tariff chosen in the app: the bot goes straight to the order', len(p) == 1 and 'Buyurtma №' in p[0]['text'] and '1 yil' in p[0]['text'] and '200 000 so‘m' in p[0]['text'] and 'AB12-CD34' in p[0]['text'] and '9860' not in p[0]['text'] and p[0]['reply_markup']['inline_keyboard'][0][0]['callback_data'] == 'plans', p)
    i = len(CALLS); upd(cb(600, 'plans'))
    p = sent_to(since(i), 600)
    check('«Tarifni o‘zgartirish» shows the tariffs again', p and p[0]['reply_markup']['inline_keyboard'][0][0]['callback_data'] == 'plan:m', p)
    i = len(CALLS); upd(cb(600, 'plan:m'))
    p = sent_to(since(i), 600)
    check('switching tariff replaces the unpaid order', p and '1 oy' in p[0]['text'] and '25 000 so‘m' in p[0]['text'] and len(d1("SELECT id FROM orders WHERE uid = 600 AND status = 'new'")) == 1, p)
    i = len(CALLS); upd(msg(700, '/start ZZZZZZZZ_q'))
    check('an unknown tariff in the link falls back to the tariff buttons', any('Tarifni tanlang' in x['text'] for x in sent_to(since(i), 700)), [c['p'] for c in since(i)])

    i = len(CALLS); upd(msg(100, '/stat'))
    t = sent_to(since(i), 100)[0]['text']
    check('/stat shows this month', '225 000 so‘m' in t and '(2 ta)' in t and 'Faol obunalar: 1' in t, t)
    i = len(CALLS); upd(msg(100, '/kod ZZZZ-1234 7kun'))
    k = re.search(r'IT1\.[A-Za-z0-9_-]{98}', ''.join(x['text'] for x in sent_to(since(i), 100))).group(0)
    check('/kod makes a 7-day gift code', decode(k, pub) == {'exp': TODAY + 7, 'plan': 100, 'did': 'ZZZZ-1234'})
    i = len(CALLS); upd(msg(200, '/stat'))
    check('customers cannot use admin commands', not any('Shu oy' in x['text'] for x in sent_to(since(i), 200)))
    upd(msg(100, '/karta 9860 4444 5555 6666 — Said Sh.'))
    i = len(CALLS); upd(msg(400, 'S8K8-1CGY')); upd(cb(400, 'plan:m'))
    check('/karta changes the card customers see', any('9860 4444 5555 6666' in x['text'] for x in sent_to(since(i), 400)))
    oid = d1("SELECT id FROM orders WHERE uid = 400 AND status = 'new'")[0]['id']; i = len(CALLS); upd(cb(400, f'cancel:{oid}'))
    check('customer can cancel an order', any('bekor qilindi' in x['text'] for x in sent_to(since(i), 400)), [(c['method'], json.dumps(c['p'], ensure_ascii=False)[:200]) for c in since(i)])

    # ---- the Russian app: its own deep link, product name, signing context and subscription end ----
    RU = b'RUS-OBUNA-1'
    i = len(CALLS); upd(msg(800, '/start ru_RQ12AB34_m'))
    p = sent_to(since(i), 800)
    check('ru link: order for «Rus tili — noldan»', len(p) == 1 and 'Rus tili — noldan' in p[0]['text'] and '25 000 so‘m' in p[0]['text'] and 'RQ12-AB34' in p[0]['text'], p)
    oid = d1("SELECT id, product FROM orders WHERE uid = 800 AND status = 'new'")
    check('ru order stored with product ru', oid and oid[0]['product'] == 'ru', oid)
    i = len(CALLS); upd(msg(800, photo=[{'file_id': 'ru1'}]))
    ph = sent_to(since(i), 100, 'sendPhoto')
    check('seller sees which app the receipt is for', ph and 'Rus tili — noldan' in ph[0]['caption'], ph)
    i = len(CALLS); upd(cb(100, f"ok:{oid[0]['id']}", {'message_id': 90, 'chat': {'id': 100}, 'photo': [{'file_id': 'ru1'}], 'caption': ph[0]['caption']}))
    t = ''.join(x['text'] for x in sent_to(since(i), 800))
    m = re.search(r'RU1\.[A-Za-z0-9_-]{98}', t)
    code_ru = m.group(0) if m else ''
    check('✅ sends an RU1 code signed for the Russian app', m and 'IT1.' not in t and decode(m.group(0), pub, RU) == {'exp': TODAY + 30, 'plan': 1, 'did': 'RQ12-AB34'} and 'Rus tili — noldan' in t, t[:300])
    try: decode(m.group(0), pub); cross = True
    except Exception: cross = False
    check('an RU1 code does not open the English app', m and not cross)
    upd(msg(810, '/start ru_K7Q2M9XD_m')); upd(msg(810, photo=[{'file_id': 'ru2'}]))
    oid = d1("SELECT id FROM orders WHERE uid = 810 AND status = 'check'")[0]['id']
    i = len(CALLS); upd(cb(100, f'ok:{oid}', {'message_id': 91, 'chat': {'id': 100}, 'photo': [{'file_id': 'ru2'}], 'caption': 'c'}))
    m = re.search(r'RU1\.[A-Za-z0-9_-]{98}', ''.join(x['text'] for x in sent_to(since(i), 810)))
    check('the Russian subscription does not stack on the English one of the same ID', m and decode(m.group(0), pub, RU)['exp'] == TODAY + 30)
    i = len(CALLS); upd(msg(820, 'AB12-CD99'))
    p = sent_to(since(i), 820)
    kb = p[0]['reply_markup']['inline_keyboard'] if p else []
    check('a typed ID offers to switch to each other app', p and 'Ingliz tili — noldan' in p[0]['text'] and [r[0]['callback_data'] for r in kb[-2:]] == ['prod:ru', 'prod:de'], p)
    i = len(CALLS); upd(cb(820, 'prod:ru'))
    p = sent_to(since(i), 820)
    check('switched to the Russian app', p and 'Rus tili — noldan' in p[0]['text'] and all(b['callback_data'].startswith('plan:') for r in p[0]['reply_markup']['inline_keyboard'] for b in r), p)
    i = len(CALLS); upd(cb(820, 'plan:y'))
    check('and the order is for the Russian app', any('Rus tili — noldan' in x['text'] and '200 000 so‘m' in x['text'] for x in sent_to(since(i), 820)))
    i = len(CALLS); upd(msg(100, '/kod ru ZZZZ-9999 7kun'))
    m = re.search(r'RU1\.[A-Za-z0-9_-]{98}', ''.join(x['text'] for x in sent_to(since(i), 100)))
    check('/kod ru makes a Russian gift code', m and decode(m.group(0), pub, RU) == {'exp': TODAY + 7, 'plan': 100, 'did': 'ZZZZ-9999'})

    # ---- the German app: its own deep link, product name and signing context ----
    DE = b'NEMIS-OBUNA-1'
    i = len(CALLS); upd(msg(830, '/start de_DE12AB34_m'))
    p = sent_to(since(i), 830)
    check('de link: order for «Nemis tili — noldan»', len(p) == 1 and 'Nemis tili — noldan' in p[0]['text'] and '25 000 so‘m' in p[0]['text'] and 'DE12-AB34' in p[0]['text'], p)
    oid = d1("SELECT id, product FROM orders WHERE uid = 830 AND status = 'new'")
    check('de order stored with product de', oid and oid[0]['product'] == 'de', oid)
    i = len(CALLS); upd(msg(830, photo=[{'file_id': 'de1'}]))
    ph = sent_to(since(i), 100, 'sendPhoto')
    check('seller sees the receipt is for the German app', ph and 'Nemis tili — noldan' in ph[0]['caption'], ph)
    i = len(CALLS); upd(cb(100, f"ok:{oid[0]['id']}", {'message_id': 92, 'chat': {'id': 100}, 'photo': [{'file_id': 'de1'}], 'caption': ph[0]['caption']}))
    t = ''.join(x['text'] for x in sent_to(since(i), 830))
    m = re.search(r'DE1\.[A-Za-z0-9_-]{98}', t)
    code_de = m.group(0) if m else ''
    check('✅ sends a DE1 code signed for the German app', m and 'IT1.' not in t and 'RU1.' not in t and decode(m.group(0), pub, DE) == {'exp': TODAY + 30, 'plan': 1, 'did': 'DE12-AB34'} and 'Nemis tili — noldan' in t, t[:300])
    cross = []
    for ctx in (b'INGLIZ-OBUNA-1', RU):
        try: decode(m.group(0), pub, ctx); cross.append(ctx)
        except Exception: pass
    check('a DE1 code opens neither the English nor the Russian app', m and not cross, cross)
    i = len(CALLS); upd(msg(840, 'DE77-QQ11'))
    i = len(CALLS); upd(cb(840, 'prod:de'))
    p = sent_to(since(i), 840)
    check('a typed ID can be switched to the German app', p and 'Nemis tili — noldan' in p[0]['text'] and all(b['callback_data'].startswith('plan:') for r in p[0]['reply_markup']['inline_keyboard'] for b in r), p)
    i = len(CALLS); upd(cb(840, 'plan:y'))
    check('and the order is for the German app', any('Nemis tili — noldan' in x['text'] and '200 000 so‘m' in x['text'] for x in sent_to(since(i), 840)))
    i = len(CALLS); upd(msg(100, '/kod de ZZZZ-8888 7kun'))
    m = re.search(r'DE1\.[A-Za-z0-9_-]{98}', ''.join(x['text'] for x in sent_to(since(i), 100)))
    check('/kod de makes a German gift code', m and decode(m.group(0), pub, DE) == {'exp': TODAY + 7, 'plan': 100, 'did': 'ZZZZ-8888'})
    i = len(CALLS); upd(msg(100, '/stat'))
    t = ''.join(x['text'] for x in sent_to(since(i), 100))
    check('/stat shows the German sales on their own line (the gift code counts, at 0 so‘m)', '«Nemis tili»: 25 000 so‘m (2 ta)' in t, t)

    fwd = lambda uid, ch_id, title: msg(uid, 'Kanal posti', forward_origin={'type': 'channel', 'chat': {'id': ch_id, 'title': title, 'type': 'channel'}, 'message_id': 5, 'date': 1})
    chan = lambda: {r['k']: r['v'] for r in d1("SELECT k, v FROM cfg WHERE k IN ('channel_id', 'channel_title', 'channel_ok')")}
    i = len(CALLS); upd(fwd(100, -1001234567890, 'AI_ÕQUVCHI'))
    p, saved = sent_to(since(i), 100), chan()
    check('seller forwards a channel post: the bot remembers the channel', p and '-1001234567890' in p[0]['text'] and '✅' in p[0]['text'] and saved == {'channel_id': '-1001234567890', 'channel_title': 'AI_ÕQUVCHI', 'channel_ok': '1'}, (p, saved))
    gcm = [c['p'] for c in since(i) if c['method'] == 'getChatMember']
    check('the bot checks its own rights in that channel', gcm and gcm[0] == {'chat_id': -1001234567890, 'user_id': 123456}, gcm)
    i = len(CALLS); upd(fwd(100, -1009999999999, 'Boshqa'))
    check('a channel where the bot is not admin gets a warning', any('admin emas' in x['text'] for x in sent_to(since(i), 100)) and chan().get('channel_ok') == '0')
    i = len(CALLS); upd(fwd(200, -1005555555555, 'Begona'))
    check('customers forwarding channel posts change nothing', chan().get('channel_id') == '-1009999999999' and not any('Kanal:' in x['text'] for x in sent_to(since(i), 200)) and sent_to(since(i), 200))
    i = len(CALLS); upd({'message': {'message_id': 9, 'from': {'id': 100, 'first_name': 'S'}, 'chat': {'id': 100, 'type': 'private'}, 'text': 'eski', 'forward_from_chat': {'id': -1001234567890, 'title': 'AI_ÕQUVCHI', 'type': 'channel'}}})
    check('older forward format also works', any('✅' in x['text'] for x in sent_to(since(i), 100)) and chan().get('channel_id') == '-1001234567890')

    # reminders: stop the dev server while the test row is written, so two processes never share the local database
    stop_dev(dev)
    now_ms = int(time.time() * 1000)
    d1(f"INSERT INTO sales(at, uid, did, plan, amount, exp, code, src) VALUES({now_ms}, 500, 'QQQQ-2222', 'm', 25000, {TODAY + 3}, 'x', 'bot'), ({now_ms}, 100, 'WWWW-3333', 'admin', 0, {TODAY + 3}, 'x', 'admin')")
    d1(f"INSERT INTO sales(at, uid, did, plan, amount, exp, code, src, product) VALUES({now_ms}, 501, 'QQQQ-2222', 'm', 25000, {TODAY + 3}, 'x', 'bot', 'ru'), ({now_ms}, 502, 'QQQQ-2222', 'm', 25000, {TODAY + 3}, 'x', 'bot', 'de')")
    dev = start_dev('/tmp/wrangler2.log')
    i = len(CALLS); print('scheduled:', req('/__scheduled')); time.sleep(2)
    print('calls after cron:', [(c['method'], json.dumps(c['p'], ensure_ascii=False)[:160]) for c in since(i)])
    print('db sales:', d1('SELECT did, uid, src, exp FROM sales'))
    r1 = [x for x in sent_to(since(i), 500) if '3 kun qoldi' in x['text']]
    gift = [x for x in sent_to(since(i), 100) if '3 kun qoldi' in x['text']]
    i = len(CALLS); req('/__scheduled'); time.sleep(2)
    check('reminder 3 days before the end, only once', len(r1) == 1 and r1[0]['reply_markup']['inline_keyboard'] and not sent_to(since(i), 500), r1)
    check('no reminder for gift codes', not gift)
    r2 = [x for x in sent_to(CALLS, 501) if '3 kun qoldi' in x['text']]
    check('the Russian subscription gets its own reminder', len(r2) == 1 and 'Rus tili — noldan' in r2[0]['text'] and len(r1) == 1 and 'Ingliz tili — noldan' in r1[0]['text'], (r1, r2))
    r3 = [x for x in sent_to(CALLS, 502) if '3 kun qoldi' in x['text']]
    check('the German subscription gets its own reminder', len(r3) == 1 and 'Nemis tili — noldan' in r3[0]['text'], r3)
    check('the bot never echoes the token in messages', not any('123456:ABC' in json.dumps(c['p']) for c in CALLS))
    json.dump({'pub': pub, 'code': code, 'code_ru': code_ru, 'did_ru': 'RQ12-AB34', 'code_de': code_de, 'did_de': 'DE12-AB34'}, open('/tmp/bot_test_out.json', 'w'))
finally:
    stop_dev(dev); srv.shutdown()
print('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}')
sys.exit(1 if FAILS else 0)
