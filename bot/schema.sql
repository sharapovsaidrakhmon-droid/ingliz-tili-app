CREATE TABLE IF NOT EXISTS cfg (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS users (uid INTEGER PRIMARY KEY, did TEXT, uname TEXT, updated INTEGER, product TEXT);
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, uname TEXT, did TEXT, plan TEXT, amount INTEGER, status TEXT, created INTEGER, updated INTEGER, product TEXT);
CREATE TABLE IF NOT EXISTS sales (id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER, uid INTEGER, did TEXT, plan TEXT, amount INTEGER, exp INTEGER, code TEXT, src TEXT, product TEXT);
CREATE TABLE IF NOT EXISTS reminders (k TEXT PRIMARY KEY);
CREATE INDEX IF NOT EXISTS sales_did ON sales(did);
CREATE INDEX IF NOT EXISTS orders_uid ON orders(uid, status);
-- product: 'en' = «Ingliz tili — noldan», 'ru' = «Rus tili — noldan» (NULL in rows older than the Russian app = 'en').
-- A database made before that gets the column with (once):
--   ALTER TABLE users ADD COLUMN product TEXT; ALTER TABLE orders ADD COLUMN product TEXT; ALTER TABLE sales ADD COLUMN product TEXT;
