# Rus tili — noldan

«Rus tili — noldan» Android ilovasi uchun darslar va yangilanishlar (bu — `rus` tarmog‘i; ingliz tili ilovasi
`main` tarmog‘ida).

- **Ilovani yuklab olish:** [Rus-tili-noldan.apk](https://github.com/sharapovsaidrakhmon-droid/ingliz-tili-app/raw/rus/apk/Rus-tili-noldan.apk) (Android, 1.0).
- Alifbo va dastlabki 10 dars bepul. Qolgan darslar, so‘z to‘plamlari va har haftalik yangi so‘zlar — obuna bilan
  (ilovadagi «Obuna» bo‘limi). Obunani ingliz tili ilovasining Telegram boti sotadi.
- Ilova **`www/`** papkasidan o‘zi yangilanadi: internet bo‘lsa har 6 soatda tekshiradi, faqat o‘zgargan
  fayllarni yuklab oladi va har birini tekshiradi.
- Har hafta yangi **16 so‘zlik to‘plam** qo‘shiladi (qanday qilinishi — [WEEKLY.md](WEEKLY.md)).
- `content/` — darslarning asl matni (ruscha urg‘u bilan), `src/` — undan yig‘ilgan `course.json` va ilova sahifasi,
  `tools/` — darslarni yig‘ish dasturlari, `plan/` — keyingi mavzular, `android/` — ilova kodi (imzo kaliti bu yerda yo‘q).

Iltimos, fayllarni qo‘lda o‘zgartirmang va repozitoriyni yopiq (private) qilmang — ilova yangilanishni shu
yerdan oladi.

---

Lessons and updates for the "Rus tili — noldan" Android app (Russian from zero for Uzbek speakers), branch `rus`.
Lesson sources live in `content/*.txt` and are compiled by `tools/compile_course.py` into `src/course.json`;
`tools/build_feed.py` builds `www/`, which installed apps download. Voices: Piper (ONNX) `ru_RU-irina-medium` and
`ru_RU-dmitri-medium`; stress marks (U+0301) are kept in the text and followed by the voice.
