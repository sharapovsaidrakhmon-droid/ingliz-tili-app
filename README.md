# Nemis tili — noldan

«Nemis tili — noldan» Android ilovasi uchun darslar va yangilanishlar (bu — `nemis` tarmog‘i; ingliz tili ilovasi
`main`, rus tili ilovasi `rus` tarmog‘ida).

- **Ilovani yuklab olish:** [Nemis-tili-noldan.apk](https://github.com/sharapovsaidrakhmon-droid/ingliz-tili-app/raw/nemis/apk/Nemis-tili-noldan.apk) (Android, 1.0).
- Alifbo va dastlabki 10 dars bepul. Qolgan darslar, so‘z to‘plamlari va har haftalik yangi so‘zlar — obuna bilan
  (ilovadagi «Obuna» bo‘limi). Obunani ingliz tili ilovasining Telegram boti sotadi.
- Ilova **`www/`** papkasidan o‘zi yangilanadi: internet bo‘lsa har 6 soatda tekshiradi, faqat o‘zgargan
  fayllarni yuklab oladi va har birini tekshiradi.
- Har hafta yangi **16 so‘zlik to‘plam** qo‘shilishi mumkin (qanday qilinishi — [WEEKLY.md](WEEKLY.md)).
- `content/` — darslarning asl matni, `src/` — undan yig‘ilgan `course.json` va ilova sahifasi, `tools/` — darslarni
  yig‘ish dasturlari, `plan/` — keyingi mavzular, `android/` — ilova kodi (imzo kaliti bu yerda yo‘q).

Iltimos, fayllarni qo‘lda o‘zgartirmang va repozitoriyni yopiq (private) qilmang — ilova yangilanishni shu
yerdan oladi.

---

Lessons and updates for the "Nemis tili — noldan" Android app (German from zero for Uzbek speakers), branch `nemis`.
Lesson sources live in `content/*.txt` and are compiled by `tools/compile_course.py` into `src/course.json`;
`tools/build_feed.py` builds `www/`, which installed apps download. Voices: Piper (ONNX) `de_DE-thorsten-medium`
(words, sentences, questions, dialog A lines) and `de_DE-kerstin-low` (answers, dialog B lines). The reading in
Uzbek letters is made from espeak-ng's pronunciation (`tools/common.py`), with fixes in `PHON` and `EXCEPT`.
