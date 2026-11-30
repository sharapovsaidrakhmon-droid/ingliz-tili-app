# Ingliz tili — noldan

«Ingliz tili — noldan» Android ilovasi uchun darslar va yangilanishlar.

- **Ilovani yuklab olish:** [Ingliz-tili-noldan.apk](https://github.com/sharapovsaidrakhmon-droid/ingliz-tili-app/raw/main/apk/Ingliz-tili-noldan.apk) (Android, 1.2).
- Alifbo va dastlabki 10 dars bepul. Qolgan darslar, so‘z to‘plamlari va har haftalik yangi so‘zlar — obuna bilan (ilovadagi «Obuna» bo‘limi).
  Obunani Telegram boti sotadi: to‘lov chekini qabul qiladi va tasdiqlangach kodni o‘zi yuboradi ([bot/](bot/README.md)).
- Ilova **`www/`** papkasidan o‘zi yangilanadi: internet bo‘lsa har 6 soatda tekshiradi, faqat o‘zgargan
  fayllarni yuklab oladi va har birini tekshiradi.
- Har hafta yangi **16 so‘zlik to‘plam** avtomatik qo‘shiladi (qanday qilinishi — [WEEKLY.md](WEEKLY.md)).
- `src/` — darslar (`course.json`) va ilova sahifasi, `tools/` — darslarni yig‘ish dasturlari,
  `plan/` — keyingi mavzular, `android/` — ilova kodi (imzo kaliti bu yerda yo‘q), `bot/` — obuna boti
  (token, karta va kalitlar bu yerda yo‘q).

Iltimos, fayllarni qo‘lda o‘zgartirmang va repozitoriyni yopiq (private) qilmang — ilova yangilanishni shu
yerdan oladi.

---

Lessons and updates for the "Ingliz tili — noldan" Android app (English from zero for Uzbek speakers).
The app downloads new content from `www/` (see `tools/build_feed.py`); a weekly run adds one vocabulary pack
following `WEEKLY.md`.
