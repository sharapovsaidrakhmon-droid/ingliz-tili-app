/* Obuna boti for the seller's apps «Ingliz tili — noldan», «Rus tili — noldan» and «Nemis tili — noldan» — Cloudflare Worker.
   The customer opens the bot from the app (t.me/<bot>?start=<ID>_<plan>, the Russian app: ?start=ru_<ID>_<plan>, the German app: ?start=de_<ID>_<plan>),
   picks a tariff, pays to the seller's card and sends the
   receipt photo. The seller gets the receipt with ✅/❌ buttons; ✅ signs a subscription code with the bot's own Ed25519 key
   and sends it to the customer. A daily cron reminds customers 3 days before their subscription ends.
   Storage: D1 (binding DB). The bot token and card are entered by the seller on /setup?k=<setup key>; nobody else sees them.
   Signing uses the runtime's own WebCrypto Ed25519 (fast enough for the free plan's 10 ms CPU limit). */
const ED = {name: 'Ed25519'};
/* each app checks codes signed for its own context, so a code bought for one app never opens the other */
const PRODUCTS = {en: {ctx: 'INGLIZ-OBUNA-1', pre: 'IT1.', name: 'Ingliz tili — noldan'}, ru: {ctx: 'RUS-OBUNA-1', pre: 'RU1.', name: 'Rus tili — noldan'},
  de: {ctx: 'NEMIS-OBUNA-1', pre: 'DE1.', name: 'Nemis tili — noldan'}};
const prod = k => PRODUCTS[k] || PRODUCTS.en, pkey = k => PRODUCTS[k] ? k : 'en';
const NEVER = 0xFFFF, B32 = '0123456789ABCDEFGHJKMNPQRSTVWXYZ', DAY = 864e5, EPOCH = Date.UTC(2026, 0, 1);
const CHANNEL = 'https://t.me/+14xYpjFw0Hs3NDUy';

const worker = {
  async fetch(req, env) {
    const url = new URL(req.url);
    try {
      if (url.pathname === '/tg' && req.method === 'POST') return await webhook(req, env);
      /* local tests only: wrangler's --test-scheduled needs bundling, so the test config sets TEST_HOOKS (never set in production) */
      if (url.pathname === '/__scheduled' && env.TEST_HOOKS === '1') { await remind(env); return new Response('ran'); }
      if (url.pathname === '/setup') return await setup(req, env, url);
      if (url.pathname === '/init') return await init(env, url);
      /* the app asks this for the bot's username, so its buy button can open the bot directly */
      if (url.pathname === '/info') { const c = await cfg(env); return new Response(JSON.stringify({bot: c.bot || null, pub: c.pk || null, ready: !!(c.token && c.bot)}), {headers: {'content-type': 'application/json', 'access-control-allow-origin': '*', 'cache-control': 'max-age=300'}}); }
      return new Response('Ingliz, rus va nemis tili — obuna boti', {headers: {'content-type': 'text/plain; charset=utf-8'}});
    } catch (e) {
      console.log('error', e && e.stack || e);
      return new Response('error', {status: 500});
    }
  },
  async scheduled(ev, env, ctx) { ctx.waitUntil(remind(env)); }
};

/* ---------- helpers ---------- */
const json = o => new Response(JSON.stringify(o), {headers: {'content-type': 'application/json'}});
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const b64u = u => { let s = ''; for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]); return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };
const unb64u = s => { s = s.replace(/-/g, '+').replace(/_/g, '/'); while (s.length % 4) s += '='; const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; };
const rand = n => b64u(crypto.getRandomValues(new Uint8Array(n))).replace(/[-_]/g, 'x');
const today = () => Math.floor((Date.now() + 5 * 36e5 - EPOCH) / DAY);
const fmtDay = d => { if (d === NEVER) return 'muddatsiz'; const t = new Date(EPOCH + d * DAY); return String(t.getUTCDate()).padStart(2, '0') + '.' + String(t.getUTCMonth() + 1).padStart(2, '0') + '.' + t.getUTCFullYear(); };
const som = n => String(Math.round(n || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + ' so‘m';
const plans = c => ({
  m: {code: 1, days: 30, amt: +(c.price_m || 25000), name: '1 oy'},
  y: {code: 12, days: 365, amt: +(c.price_y || 200000), name: '1 yil'}
});
const planKb = c => { const P = plans(c); return {inline_keyboard: [[{text: `1 oy — ${som(P.m.amt)}`, callback_data: 'plan:m'}], [{text: `1 yil — ${som(P.y.amt)} (8 oy narxida)`, callback_data: 'plan:y'}]]}; };

async function cfg(env) {
  const r = await env.DB.prepare('SELECT k, v FROM cfg').all();
  const c = {};
  for (const x of r.results) c[x.k] = x.v;
  return c;
}
const setCfg = (env, k, v) => env.DB.prepare('INSERT INTO cfg(k, v) VALUES(?1, ?2) ON CONFLICT(k) DO UPDATE SET v = excluded.v').bind(k, String(v)).run();
const admins = c => { try { return JSON.parse(c.admins || '[]'); } catch (e) { return []; } };

async function tg(env, c, method, params) {
  for (let attempt = 0; attempt < 2; attempt++) {   /* one retry when the request itself fails (no answer at all) */
    try {
      const r = await fetch(`${env.TG_API || 'https://api.telegram.org'}/bot${c.token}/${method}`, {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(params)});
      const j = await r.json().catch(() => ({ok: false}));
      if (!j.ok) console.log('telegram', method, JSON.stringify(j).slice(0, 300));
      return j;
    } catch (e) {
      console.log('telegram fetch failed', method, String(e));
      if (attempt) return {ok: false};
      await new Promise(res => setTimeout(res, 400));
    }
  }
}
const send = (env, c, chat_id, text, reply_markup) => tg(env, c, 'sendMessage', Object.assign({chat_id, text, parse_mode: 'HTML', link_preview_options: {is_disabled: true}}, reply_markup ? {reply_markup} : {}));

function findId(text) {
  const t = String(text || '');
  const fix = s => s.toUpperCase().replace(/O/g, '0').replace(/[IL]/g, '1').replace(/-/g, '');
  const ok = s => s.length === 8 && [...s].every(ch => B32.includes(ch));
  const cands = [];
  const st = t.match(/^\/start\s+([0-9A-Za-z-]{8,9})\s*$/);
  if (st) cands.push(st[1]);
  (t.match(/(?:^|[^0-9A-Za-z])([0-9A-Za-z]{4}-[0-9A-Za-z]{4})(?![0-9A-Za-z])/g) || []).forEach(x => cands.push(x.replace(/^[^0-9A-Za-z]/, '')));
  if (/^[0-9A-Za-z]{8}$/.test(t.trim())) cands.push(t.trim());
  for (const x of cands) { const f = fix(x); if (ok(f)) return f.slice(0, 4) + '-' + f.slice(4); }
  return null;
}
function idBytes(id) { let n = 0; for (const ch of id.replace('-', '')) n = n * 32 + B32.indexOf(ch); const b = new Uint8Array(5); for (let i = 4; i >= 0; i--) { b[i] = n % 256; n = Math.floor(n / 256); } return b; }
async function sign(c, did, exp, plan, product) {
  const CTX = prod(product).ctx;
  const p = new Uint8Array(9); p[0] = 1; p[1] = exp >> 8; p[2] = exp & 255; p[3] = plan; p.set(idBytes(did), 4);
  const msg = new Uint8Array(CTX.length + 9); for (let i = 0; i < CTX.length; i++) msg[i] = CTX.charCodeAt(i); msg.set(p, CTX.length);
  const sk = await crypto.subtle.importKey('pkcs8', unb64u(c.sk), ED, false, ['sign']);
  const sig = new Uint8Array(await crypto.subtle.sign(ED, sk, msg));
  const pk = await crypto.subtle.importKey('raw', unb64u(c.pk), ED, false, ['verify']);
  if (!(await crypto.subtle.verify(ED, pk, sig, msg))) throw new Error('sign');
  const all = new Uint8Array(73); all.set(p); all.set(sig, 9);
  return prod(product).pre + b64u(all);
}
/* the signing key is made once, inside the bot; both halves are written together and never replaced */
async function ensureKeys(env, c) {
  if (c.sk && c.pk) return;
  const kp = await crypto.subtle.generateKey(ED, true, ['sign', 'verify']);
  const sk = b64u(new Uint8Array(await crypto.subtle.exportKey('pkcs8', kp.privateKey)));
  const pk = b64u(new Uint8Array(await crypto.subtle.exportKey('raw', kp.publicKey)));
  const put = env.DB.prepare('INSERT OR IGNORE INTO cfg(k, v) VALUES(?1, ?2)');
  await env.DB.batch([put.bind('sk', sk), put.bind('pk', pk)]);
}
async function lastExp(env, did, product) {
  const r = await env.DB.prepare("SELECT MAX(exp) AS e FROM sales WHERE did = ?1 AND COALESCE(product, 'en') = ?2").bind(did, pkey(product)).first();
  return r && r.e != null ? r.e : null;
}
const codeMsg = (code, exp, name, product) => `✅ To‘lov tasdiqlandi!\n«${prod(product).name}» obunasi: ${esc(name)}, <b>${fmtDay(exp)}${exp === NEVER ? '' : ' gacha'}</b>.\n\nKodingiz (bosing — nusxalanadi):\n<code>${code}</code>\n\nIlovada «Obuna» bo‘limini oching, kodni joylab «Faollashtirish»ni bosing.`;
const HELP = 'Buyruqlar:\n/stat — sotuvlar\n/kod ID muddat — qo‘lda kod (masalan: /kod K7Q2-M9XD 7kun, 1oy, 1yil yoki cheksiz; Rus tili ilovasi uchun: /kod ru K7Q2-M9XD 1oy, Nemis tili ilovasi uchun: /kod de K7Q2-M9XD 1oy)\n/karta matn — to‘lov kartasini o‘zgartirish\n/yordam — shu ro‘yxat\n📢 Kanalingizdan istalgan postni shu yerga uzating (forward) — bot kanalni eslab qoladi.';

/* ---------- Telegram updates ---------- */
async function webhook(req, env) {
  const c = await cfg(env);
  if (!c.token || !c.wh_secret || req.headers.get('X-Telegram-Bot-Api-Secret-Token') !== c.wh_secret) return new Response('forbidden', {status: 403});
  const u = await req.json().catch(() => null);
  if (u) { try { await handle(env, c, u); } catch (e) { console.log('handle', e && e.stack || e); } }
  return new Response('ok');
}

async function handle(env, c, u) {
  if (u.callback_query) return onCallback(env, c, u.callback_query);
  const m = u.message;
  if (!m || !m.from || !m.chat || m.chat.type !== 'private') return;
  const uid = m.from.id, uname = m.from.username || [m.from.first_name, m.from.last_name].filter(Boolean).join(' ');
  const text = (m.text || m.caption || '').trim(), admin = admins(c).includes(uid);
  /* the seller forwards any post from his channel: the bot learns the channel (its ID is not in the invite link) */
  const ch = m.forward_origin && m.forward_origin.type === 'channel' ? m.forward_origin.chat : m.forward_from_chat && m.forward_from_chat.type === 'channel' ? m.forward_from_chat : null;
  if (admin && ch && ch.id) return onChannel(env, c, uid, ch);
  const am = text.match(/^\/(?:start\s+admin_|admin\s+)([A-Za-z0-9]+)\s*$/);
  if (am) return makeAdmin(env, c, uid, am[1]);
  if (admin && /^\/(stat|kod|karta|yordam|help)(\s|$)/.test(text)) return adminCmd(env, c, uid, text);
  if (m.photo || (m.document && /^(image\/|application\/pdf)/.test(m.document.mime_type || ''))) return onReceipt(env, c, m, uid);
  /* from the app: /start <ID>_<plan> (English app), /start ru_<ID>_<plan> (Russian app) or /start de_<ID>_<plan> (German app); the plan may be missing */
  const sp = text.match(/^\/start\s+(?:(ru|en|de)_)?([0-9A-Za-z]{8})(?:_([0-9A-Za-z]{1,8}))?\s*$/), spId = sp && findId(sp[2]);
  if (spId) {
    const product = pkey(sp[1]);
    if (!sp[3] || !plans(c)[sp[3]]) return askPlan(env, c, uid, uname, spId, product);   /* no tariff or one this bot does not know: let the customer pick */
    await saveUser(env, uid, spId, uname, product);
    return newOrder(env, c, uid, sp[3]);
  }
  const user = await env.DB.prepare('SELECT * FROM users WHERE uid = ?1').bind(uid).first();
  const id = findId(text);
  if (id) return askPlan(env, c, uid, uname, id, user && user.did === id ? user.product : null);   /* a typed ID: the app is not known for sure */
  if (user && user.did) return send(env, c, uid, `«${prod(user.product).name}»\nID: <code>${esc(user.did)}</code>\nObuna uchun tarifni tanlang. Savolingiz bo‘lsa, kanalimizga yozing: ${CHANNEL}`, planKb(c));
  return send(env, c, uid, 'Assalomu alaykum! Bu — «Ingliz tili — noldan», «Rus tili — noldan» va «Nemis tili — noldan» ilovalarining obuna boti.\n\nIlovadagi «Obuna» bo‘limidan <b>ID raqamingizni</b> nusxalab, shu yerga yuboring (masalan: <code>K7Q2-M9XD</code>).' + (admin ? '\n\n' + HELP : ''));
}

const saveUser = (env, uid, did, uname, product) => env.DB.prepare('INSERT INTO users(uid, did, uname, updated, product) VALUES(?1, ?2, ?3, ?4, ?5) ON CONFLICT(uid) DO UPDATE SET did = excluded.did, uname = excluded.uname, updated = excluded.updated, product = excluded.product').bind(uid, did, uname || '', Date.now(), pkey(product)).run();
async function renewNote(env, did, product) {
  const last = await lastExp(env, did, product);
  return last === NEVER ? '\nBu ID’da muddatsiz obuna bor.' : last !== null && last >= today() ? `\nHozirgi obunangiz ${fmtDay(last)} gacha — yangi muddat shundan keyin qo‘shiladi.` : '';
}

/* product null = the customer typed the ID, so the app is a guess: show a button for each of the other apps */
async function askPlan(env, c, uid, uname, did, product) {
  const known = !!PRODUCTS[product], k = pkey(product);
  await saveUser(env, uid, did, uname, k);
  const note = await renewNote(env, did, k), kb = planKb(c);
  if (!known) Object.keys(PRODUCTS).filter(o => o !== k).forEach(o => kb.inline_keyboard.push([{text: `🔄 Bu ID «${prod(o).name}» ilovasidan`, callback_data: 'prod:' + o}]));
  return send(env, c, uid, `«${prod(k).name}» obunasi\nID: <code>${esc(did)}</code>${note}\n\nObuna bilan 38 ta dars, barcha so‘z to‘plamlari va har hafta yangi so‘zlar ochiladi.\nTarifni tanlang:`, kb);
}

/* one open order per customer: a new one replaces the unpaid one */
async function newOrder(env, c, uid, key) {
  const P = plans(c)[key];
  const user = await env.DB.prepare('SELECT * FROM users WHERE uid = ?1').bind(uid).first();
  if (!P || !user || !user.did) return send(env, c, uid, 'Avval ilovadagi ID raqamingizni yuboring.');
  if (!c.card) return send(env, c, uid, `To‘lov hali sozlanmagan. Iltimos, kanalimizga yozing: ${CHANNEL}`);
  const now = Date.now();
  await env.DB.prepare("UPDATE orders SET status = 'cancelled', updated = ?2 WHERE uid = ?1 AND status = 'new'").bind(uid, now).run();
  const k = pkey(user.product);
  const r = await env.DB.prepare("INSERT INTO orders(uid, uname, did, plan, amount, status, created, updated, product) VALUES(?1, ?2, ?3, ?4, ?5, 'new', ?6, ?6, ?7) RETURNING id").bind(uid, user.uname || '', user.did, key, P.amt, now, k).first();
  const note = await renewNote(env, user.did, k);
  return send(env, c, uid, `Buyurtma №${r.id}: «${prod(k).name}», ${P.name} — <b>${som(P.amt)}</b>\nID: <code>${esc(user.did)}</code>${note}\n\nTo‘lov uchun karta:\n<code>${esc(c.card)}</code>\n\nClick yoki Payme orqali o‘tkazing, keyin <b>chek rasmini (skrinshot)</b> shu yerga yuboring.`, {inline_keyboard: [[{text: 'Tarifni o‘zgartirish', callback_data: 'plans'}, {text: 'Bekor qilish', callback_data: 'cancel:' + r.id}]]});
}

async function onReceipt(env, c, m, uid) {
  const o = await env.DB.prepare("SELECT * FROM orders WHERE uid = ?1 AND status IN ('new', 'check') ORDER BY id DESC LIMIT 1").bind(uid).first();
  if (!o) return send(env, c, uid, 'Avval ID raqamingizni yuboring va tarifni tanlang, keyin chek rasmini yuboring.');
  await env.DB.prepare("UPDATE orders SET status = 'check', updated = ?2 WHERE id = ?1").bind(o.id, Date.now()).run();
  const P = plans(c)[o.plan] || {name: o.plan};
  const who = o.uname ? (/^[A-Za-z0-9_]{5,}$/.test(o.uname) ? '@' + o.uname : o.uname) : String(uid);
  const cap = `🧾 Buyurtma №${o.id}\n«${prod(o.product).name}»\n${P.name} — ${som(o.amount)}\nID: ${o.did}\nMijoz: ${who}\n\nKartangizga pul tushganini tekshirib, tasdiqlang.`;
  const kb = {inline_keyboard: [[{text: '✅ Tasdiqlash', callback_data: 'ok:' + o.id}, {text: '❌ Rad etish', callback_data: 'no:' + o.id}]]};
  for (const a of admins(c)) {
    if (m.photo) await tg(env, c, 'sendPhoto', {chat_id: a, photo: m.photo[m.photo.length - 1].file_id, caption: cap, reply_markup: kb});
    else await tg(env, c, 'sendDocument', {chat_id: a, document: m.document.file_id, caption: cap, reply_markup: kb});
  }
  return send(env, c, uid, `Rahmat! Chek qabul qilindi (buyurtma №${o.id}). Tekshirilgach, kod shu yerga keladi.`);
}

async function onCallback(env, c, q) {
  const uid = q.from.id, data = q.data || '';
  const ans = text => tg(env, c, 'answerCallbackQuery', {callback_query_id: q.id, text: text || ''});
  if (data.startsWith('plan:')) { await ans(); return newOrder(env, c, uid, data.slice(5)); }
  if (data.startsWith('prod:')) {   /* «this ID is from the other app» */
    await ans();
    const user = await env.DB.prepare('SELECT * FROM users WHERE uid = ?1').bind(uid).first();
    if (!user || !user.did) return send(env, c, uid, 'Avval ilovadagi ID raqamingizni yuboring.');
    return askPlan(env, c, uid, user.uname, user.did, pkey(data.slice(5)));
  }
  if (data === 'plans') {
    await ans();
    const user = await env.DB.prepare('SELECT * FROM users WHERE uid = ?1').bind(uid).first();
    if (!user || !user.did) return send(env, c, uid, 'Avval ilovadagi ID raqamingizni yuboring.');
    return send(env, c, uid, `«${prod(user.product).name}»\nID: <code>${esc(user.did)}</code>\nTarifni tanlang:`, planKb(c));
  }
  if (data.startsWith('cancel:')) {
    await env.DB.prepare("UPDATE orders SET status = 'cancelled', updated = ?3 WHERE id = ?1 AND uid = ?2 AND status IN ('new', 'check')").bind(+data.slice(7) || 0, uid, Date.now()).run();
    await ans('Bekor qilindi');
    return send(env, c, uid, 'Buyurtma bekor qilindi. Qayta boshlash uchun ID raqamingizni yuboring.');
  }
  if (data.startsWith('ok:') || data.startsWith('no:')) {
    if (!admins(c).includes(uid)) return ans('Faqat admin uchun');
    const id = +data.slice(3) || 0, o = await env.DB.prepare('SELECT * FROM orders WHERE id = ?1').bind(id).first();
    if (!o) return ans('Buyurtma topilmadi');
    if (data.startsWith('no:')) {
      const r = await env.DB.prepare("UPDATE orders SET status = 'rejected', updated = ?2 WHERE id = ?1 AND status IN ('new', 'check')").bind(id, Date.now()).run();
      if (!r.meta.changes) return ans('Bu buyurtma allaqachon ko‘rib chiqilgan');
      await send(env, c, o.uid, `Buyurtma №${id}: to‘lov tasdiqlanmadi. Agar to‘lagan bo‘lsangiz, chekni qayta yuboring yoki kanalimizga yozing: ${CHANNEL}`);
      await markAdmin(env, c, q, '❌ Rad etildi');
      return ans('Rad etildi');
    }
    const claim = await env.DB.prepare("UPDATE orders SET status = 'done', updated = ?2 WHERE id = ?1 AND status IN ('new', 'check')").bind(id, Date.now()).run();
    if (!claim.meta.changes) return ans('Bu buyurtma allaqachon ko‘rib chiqilgan');
    const k = pkey(o.product), P = plans(c)[o.plan], last = await lastExp(env, o.did, k);
    const exp = last === NEVER ? NEVER : Math.min(Math.max(today(), last === null ? -1 : last) + P.days, NEVER - 1);
    const code = await sign(c, o.did, exp, P.code, k);
    await env.DB.prepare("INSERT INTO sales(at, uid, did, plan, amount, exp, code, src, product) VALUES(?1, ?2, ?3, ?4, ?5, ?6, ?7, 'bot', ?8)").bind(Date.now(), o.uid, o.did, o.plan, o.amount, exp, code, k).run();
    const sent = await send(env, c, o.uid, codeMsg(code, exp, P.name, k));
    if (sent && sent.ok) { await markAdmin(env, c, q, `✅ Tasdiqlandi — kod yuborildi (${fmtDay(exp)}${exp === NEVER ? '' : ' gacha'})`); return ans('Kod yuborildi'); }
    await markAdmin(env, c, q, `⚠ Tasdiqlandi, lekin kod mijozga yetib bormadi. Kod: ${code}`);
    return ans('Kod yuborilmadi — xabarda kod bor, mijozga o‘zingiz yuboring');
  }
  return ans();
}

async function markAdmin(env, c, q, line) {
  const msg = q.message;
  if (!msg) return;
  const media = !!(msg.photo || msg.document), base = (media ? msg.caption : msg.text) || '';
  const p = {chat_id: msg.chat.id, message_id: msg.message_id, reply_markup: {inline_keyboard: []}};
  if (media) p.caption = (base + '\n\n' + line).slice(0, 1024); else p.text = base + '\n\n' + line;
  await tg(env, c, media ? 'editMessageCaption' : 'editMessageText', p);
}

async function makeAdmin(env, c, uid, code) {
  if (!c.admin_code || code !== c.admin_code) return send(env, c, uid, 'Kod noto‘g‘ri.');
  const list = admins(c);
  if (!list.includes(uid)) { list.push(uid); await setCfg(env, 'admins', JSON.stringify(list)); }
  return send(env, c, uid, `Siz bot admini bo‘ldingiz ✅\nMijozlarning to‘lov cheklari shu yerga keladi — pul tushganini ko‘rib, «✅ Tasdiqlash»ni bossangiz bas, kodni bot o‘zi yuboradi.\n\n${HELP}`);
}

/* remembers the channel and checks that the bot itself may post there (an automation posts new videos through this bot) */
async function onChannel(env, c, uid, ch) {
  const r = await tg(env, c, 'getChatMember', {chat_id: ch.id, user_id: +String(c.token).split(':')[0]});
  const st = r && r.ok && r.result ? r.result : {};
  const can = st.status === 'creator' || (st.status === 'administrator' && st.can_post_messages !== false);
  await setCfg(env, 'channel_id', ch.id); await setCfg(env, 'channel_title', String(ch.title || '').slice(0, 100)); await setCfg(env, 'channel_ok', can ? 1 : 0);
  return send(env, c, uid, `📢 Kanal: <b>${esc(ch.title || '')}</b>\nID: <code>${esc(ch.id)}</code>\n\n` + (can ? '✅ Bot bu kanalda admin — post joylay oladi.' : '⚠ Bot bu kanalda admin emas. Kanal sozlamalarida botni admin qiling va «Xabar joylash» huquqini yoqing, keyin postni qayta uzating.'));
}

async function adminCmd(env, c, uid, text) {
  const [cmd, ...rest] = text.split(/\s+/), arg = text.slice(cmd.length).trim();
  if (cmd === '/stat') {
    const now = new Date(Date.now() + 5 * 36e5), monthStart = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1) - 5 * 36e5;
    const q = (where, ...b) => env.DB.prepare(`SELECT COUNT(*) AS n, COALESCE(SUM(amount), 0) AS s FROM sales ${where}`).bind(...b).first();
    const mon = await q('WHERE at >= ?1', monthStart), all = await q('WHERE 1 = 1');
    const wait = await env.DB.prepare("SELECT COUNT(*) AS n FROM orders WHERE status = 'check'").first();
    const active = await env.DB.prepare("SELECT COUNT(*) AS n FROM (SELECT did, MAX(exp) AS e FROM sales GROUP BY did, COALESCE(product, 'en')) WHERE e >= ?1").bind(today()).first();
    const ru = await q("WHERE at >= ?1 AND product = 'ru'", monthStart), de = await q("WHERE at >= ?1 AND product = 'de'", monthStart);
    return send(env, c, uid, `📊 Shu oy: <b>${som(mon.s)}</b> (${mon.n} ta)\n  shundan «Rus tili»: ${som(ru.s)} (${ru.n} ta)\n  shundan «Nemis tili»: ${som(de.s)} (${de.n} ta)\nJami: <b>${som(all.s)}</b> (${all.n} ta)\nFaol obunalar: ${active.n}\nTekshiruv kutayotgan cheklar: ${wait.n}`);
  }
  if (cmd === '/karta') {
    if (!arg) return send(env, c, uid, `Hozirgi karta matni:\n<code>${esc(c.card || '—')}</code>\nO‘zgartirish: /karta 8600 0000 0000 0000 — Ism F.`);
    await setCfg(env, 'card', arg.slice(0, 200));
    return send(env, c, uid, `Karta yangilandi:\n<code>${esc(arg.slice(0, 200))}</code>`);
  }
  if (cmd === '/kod') {
    const k = PRODUCTS[(rest[0] || '').toLowerCase()] ? rest.shift().toLowerCase() : 'en';
    const did = findId(rest[0] || ''), w = (rest[1] || '').toLowerCase();
    if (!did || !w) return send(env, c, uid, 'Namuna: /kod K7Q2-M9XD 7kun (yoki 1oy, 1yil, cheksiz). Rus tili ilovasi uchun: /kod ru K7Q2-M9XD 1oy, Nemis tili uchun: /kod de K7Q2-M9XD 1oy');
    let days = 0, plan = 100, name = '';
    if (w === 'cheksiz') { name = 'muddatsiz'; }
    else if (/^\d+kun$/.test(w)) { days = Math.min(3650, +w.replace('kun', '')); name = days + ' kun'; }
    else if (/^\d*oy$/.test(w)) { days = 30 * (+w.replace('oy', '') || 1); plan = 1; name = w.replace('oy', '') + ' oy'; }
    else if (/^\d*yil$/.test(w)) { days = 365 * (+w.replace('yil', '') || 1); plan = 12; name = w.replace('yil', '') + ' yil'; }
    else return send(env, c, uid, 'Muddat: 7kun, 1oy, 1yil yoki cheksiz');
    const last = await lastExp(env, did, k);
    const exp = w === 'cheksiz' ? NEVER : Math.min(Math.max(today(), last === null || last === NEVER ? -1 : last) + days, NEVER - 1);
    const code = await sign(c, did, exp, plan, k);
    await env.DB.prepare("INSERT INTO sales(at, uid, did, plan, amount, exp, code, src, product) VALUES(?1, ?2, ?3, 'admin', 0, ?4, ?5, 'admin', ?6)").bind(Date.now(), uid, did, exp, code, k).run();
    await send(env, c, uid, `Kod tayyor («${prod(k).name}», ${esc(did)}). Quyidagi xabarni mijozga yuboring:`);
    return send(env, c, uid, codeMsg(code, exp, name, k));
  }
  return send(env, c, uid, HELP);
}

/* ---------- reminders (daily cron) ---------- */
async function remind(env) {
  const c = await cfg(env);
  if (!c.token) return;
  const t = today() + 3;
  /* only codes the customer bought through the bot: gifts made with /kod are recorded under the seller's own account */
  const r = await env.DB.prepare("SELECT did, uid, src, COALESCE(product, 'en') AS p, MAX(exp) AS e FROM sales GROUP BY did, COALESCE(product, 'en') HAVING e = ?1").bind(t).all();
  for (const x of r.results) {
    if (x.src !== 'bot') continue;
    const k = x.did + ':' + x.e + (x.p === 'en' ? '' : ':' + x.p);   /* English keys keep their old form */
    if (await env.DB.prepare('SELECT 1 AS y FROM reminders WHERE k = ?1').bind(k).first()) continue;
    await env.DB.prepare('INSERT INTO users(uid, did, updated, product) VALUES(?1, ?2, ?3, ?4) ON CONFLICT(uid) DO UPDATE SET did = excluded.did, updated = excluded.updated, product = excluded.product').bind(x.uid, x.did, Date.now(), x.p).run();
    const sent = await send(env, c, x.uid, `⏰ «${prod(x.p).name}» obunangiz <b>${fmtDay(x.e)}</b> da tugaydi — 3 kun qoldi.\nID: <code>${esc(x.did)}</code>\nUzaytirish uchun tarifni tanlang:`, planKb(c));
    if (sent && sent.ok) await env.DB.prepare('INSERT OR IGNORE INTO reminders(k) VALUES(?1)').bind(k).run();
  }
}

/* ---------- one-time setup (the seller enters the bot token and card himself) ---------- */
async function init(env, url) {
  const c = await cfg(env);
  if (!c.setup_key || url.searchParams.get('k') !== c.setup_key) return new Response('not found', {status: 404});
  await ensureKeys(env, c);
  if (!c.wh_secret) await setCfg(env, 'wh_secret', rand(24));
  if (!c.admin_code) await setCfg(env, 'admin_code', rand(9));
  const n = await cfg(env);
  return json({pub: n.pk});
}

async function setup(req, env, url) {
  const c = await cfg(env);
  const key = req.method === 'POST' ? (await req.clone().formData()).get('k') : url.searchParams.get('k');
  if (!c.setup_key || key !== c.setup_key) return new Response('not found', {status: 404});
  let msg = '', ok = false;
  if (req.method === 'POST') {
    const f = await req.formData();
    const token = String(f.get('token') || '').trim(), card = String(f.get('card') || '').trim().slice(0, 200);
    const pm = Math.round(+f.get('price_m') || 0), py = Math.round(+f.get('price_y') || 0);
    const useToken = token || c.token;
    if (!useToken || !/^\d+:[A-Za-z0-9_-]{30,}$/.test(useToken)) msg = 'Token noto‘g‘ri ko‘rinishda. BotFather yuborgan tokenni to‘liq joylang.';
    else if (!card && !c.card) msg = 'Karta raqami va egasining ismini yozing.';
    else {
      const me = await tg(env, {token: useToken}, 'getMe', {});
      if (!me.ok) msg = 'Telegram bu tokenni qabul qilmadi. BotFather’dagi tokenni qayta nusxalang.';
      else {
        await ensureKeys(env, c);
        const wh = c.wh_secret || rand(24); if (!c.wh_secret) await setCfg(env, 'wh_secret', wh);
        if (!c.admin_code) await setCfg(env, 'admin_code', rand(9));
        const hook = await tg(env, {token: useToken}, 'setWebhook', {url: url.origin + '/tg', secret_token: wh, allowed_updates: ['message', 'callback_query'], drop_pending_updates: true});
        if (!hook.ok) msg = 'Telegram bilan ulanib bo‘lmadi. Birozdan keyin qayta urinib ko‘ring.';
        else {
          await setCfg(env, 'token', useToken); await setCfg(env, 'bot', me.result.username);
          if (card) await setCfg(env, 'card', card);
          if (pm > 0) await setCfg(env, 'price_m', pm);
          if (py > 0) await setCfg(env, 'price_y', py);
          ok = true;
        }
      }
    }
  }
  const n = await cfg(env), link = n.bot ? `https://t.me/${n.bot}?start=admin_${n.admin_code}` : '';
  const body = ok || (req.method === 'GET' && n.token && n.bot)
    ? `<h1>Bot ishlayapti ✅</h1><p>Bot: <b>@${esc(n.bot)}</b></p><p>Oxirgi qadam — o‘zingizni admin qiling. Pastdagi tugmani bosing, Telegram ochiladi, so‘ng <b>«Start»</b>ni bosing:</p><p><a class="btn" href="${esc(link)}">Botni ochib, admin bo‘lish</a></p><p class="mute">Cheklar shu bot orqali sizga keladi. Karta yoki narxni o‘zgartirish uchun shu sahifani qayta ochishingiz mumkin.</p><details><summary>Sozlamalarni o‘zgartirish</summary>${form(n, '')}</details>`
    : `<h1>Sotuv botini ulash</h1><p>BotFather bergan tokenni va to‘lov kartangizni kiriting. Bu ma’lumotlar faqat sizning Cloudflare hisobingizda saqlanadi.</p>${form(n, msg)}`;
  return new Response(page(body), {headers: {'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'referrer-policy': 'no-referrer'}});
}
const form = (c, msg) => `<form method="post"><input type="hidden" name="k" value="${esc(c.setup_key)}">
<label>Bot tokeni${c.token ? ' (o‘zgartirmasangiz, bo‘sh qoldiring)' : ''}</label><input name="token" type="password" autocomplete="off" placeholder="1234567890:AAH…" ${c.token ? '' : 'required'}>
<label>To‘lov kartasi (mijozga shunday ko‘rinadi)</label><input name="card" type="text" value="${esc(c.card || '')}" placeholder="8600 1234 5678 9012 — Said Sh." ${c.card ? '' : 'required'}>
<div class="two"><div><label>1 oy narxi, so‘m</label><input name="price_m" type="number" inputmode="numeric" value="${esc(c.price_m || 25000)}"></div><div><label>1 yil narxi, so‘m</label><input name="price_y" type="number" inputmode="numeric" value="${esc(c.price_y || 200000)}"></div></div>
${msg ? `<p class="err">${esc(msg)}</p>` : ''}<button class="btn" type="submit">Saqlash va ishga tushirish</button></form>`;
const page = body => `<!DOCTYPE html><html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>Obuna boti</title>
<style>:root{color-scheme:light dark}body{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#2643d6;color:#16203f}main{max-width:520px;margin:0 auto;min-height:100vh;background:#fff;padding:24px 18px 40px}h1{font-size:28px;line-height:1.15;margin:0 0 10px}label{display:block;font-weight:600;margin:16px 0 6px}input{width:100%;box-sizing:border-box;min-height:48px;border:2px solid #dfe5f3;border-radius:12px;padding:10px 12px;font:inherit;background:#f2f5fe;color:inherit}.two{display:grid;grid-template-columns:1fr 1fr;gap:10px}.btn{display:block;width:100%;box-sizing:border-box;margin-top:18px;min-height:52px;border:0;border-radius:14px;background:#2643d6;color:#fff;font:700 17px/52px system-ui,sans-serif;text-align:center;text-decoration:none;cursor:pointer}.err{color:#c63430;font-weight:600}.mute{color:#5b6482;font-size:14px}details{margin-top:24px}summary{cursor:pointer;font-weight:600}
@media (prefers-color-scheme:dark){body{background:#0b0d13;color:#e8ebf5}main{background:#191c25}input{background:#1d2232;border-color:#2a3149}.mute{color:#9ba3bc}}</style></head><body><main>${body}</main></body></html>`;
