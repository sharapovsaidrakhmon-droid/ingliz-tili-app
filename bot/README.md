# Obuna boti (sales bot)

Ilovaning «Telegram orqali obuna olish» tugmasi shu botni ochadi. Mijoz tarifni tanlaydi, kartaga to‘laydi va chekni
yuboradi; sotuvchi «✅ Tasdiqlash»ni bosadi, bot kodni o‘zi yuboradi. Bot token, karta va imzo kaliti bu yerda
**yo‘q** — ular faqat egasining Cloudflare hisobidagi bazada.

---

Maintainer notes (English).

**Where it runs.** Cloudflare account of the owner (free plan):

| What | Value |
|---|---|
| Worker | `ingliz-obuna-bot` — https://ingliz-obuna-bot.ingliz-noldan.workers.dev |
| Database | D1 `ingliz-obuna` (binding `DB`), id in `wrangler.toml`, tables in `schema.sql` |
| Cron | `7 4 * * *` (09:07 Tashkent): reminds customers 3 days before their code ends |
| Logs | Workers Logs (observability) on |

**Secrets live only in the `cfg` table**: `token` (Telegram bot token), `card` (shown to customers), `sk` (Ed25519
private key, PKCS#8), `setup_key`, `wh_secret`, `admin_code`. Never print, copy or commit them; read only `bot`
and `pk` when checking the bot. The owner enters the token and card himself on `/setup?k=<setup_key>`.

**The app trusts the bot's public key** `H11D4uGe17XLsR7AP3iBlS1ukOJF1TB-hksvMsDCZDc` (second entry of
`LIC_KEYS` in `src/app.html`). If the key in the database were ever replaced, add the new public key to
`LIC_KEYS` (keep the old ones, so codes already sold keep working). The app learns the bot's username from
`/info` (`shop.bot` in `src/course.json`), so the buy button needs no app update when the bot changes.

**Three apps, one bot.** Product `en` = «Ingliz tili — noldan» (codes `IT1.…`, signing context `INGLIZ-OBUNA-1`,
deep link `start=<ID>_<plan>`), product `ru` = «Rus tili — noldan» (codes `RU1.…`, context `RUS-OBUNA-1`, deep link
`start=ru_<ID>_<plan>`, app on the branch `rus`), product `de` = «Nemis tili — noldan» (codes `DE1.…`, context
`NEMIS-OBUNA-1`, deep link `start=de_<ID>_<plan>`, app on the branch `nemis`). `users`, `orders` and `sales` have a
`product` column (NULL = `en`); subscriptions, renewals and reminders are counted per ID and product. A typed ID
offers a button for each of the other apps. Admin gift codes: `/kod ru <ID> 1oy`, `/kod de <ID> 1oy`.

**Endpoints.** `/tg` Telegram webhook (checks the secret header) · `/setup?k=` owner's settings page ·
`/init?k=` makes missing keys · `/info` public: bot username, public key, ready flag.

**Build, test, deploy.**

```
npm install                     # wrangler, for local tests only
python3 build.py                # dist/worker.js = src/bot.js + "export default worker;" (prints its SHA-256)
python3 test_bot.py             # wrangler dev with local D1 + a fake Telegram API: the whole sales flow
python3 test_app_bot.py         # the app's buy button, and a code signed by the bot activating in the app
```

Deploy `dist/worker.js` as an ES module (`main_module: worker.js`, `compatibility_date: 2026-11-01`, D1 binding
`DB`). With the Cloudflare API tool: put `src/bot.js` verbatim between marker comments inside a function, rebuild
the module from `Function.prototype.toString()`, and upload only if its SHA-256 equals the one `build.py` printed.
Do not set `TG_API` or `TEST_HOOKS` in production — they exist for the local tests only.
