# Weekly vocabulary pack — instructions for the automated run

Once a week a scheduled run adds **one new 16-word pack** to the course «Rus tili — noldan» (Russian from zero
for Uzbek speakers, levels A0–A2, many of them going to work in Russia) and publishes it in `www/` on the
branch **`rus`**. Installed Android apps check `www/manifest.txt` every 6 hours and download the new content by
themselves. Nothing else in the repository should change.

All Python tools are run with `python3 -I` (they find their own folder themselves).

## Steps

1. `bash tools/setup.sh` — Python packages and the two Piper voices (`$TTS_DIR`, default `~/.cache/rus-tts`).
2. `python3 -I tools/next_topic.py` — prints the next topic: `id`, `t` (Uzbek title), `e` (Russian title),
   `after` (the lesson after which the pack opens) and `idea` (candidate words; some may already be taught —
   `add_pack.py` will tell you). Exit code 3 means `plan/topics.json` is used up: append 10 new everyday topics
   first (practical for an Uzbek adult living or working in Russia, not overlapping existing lessons and packs,
   each with 18+ candidate words).
3. Write the pack to `build/new_pack.txt` (format and rules below).
4. `python3 -I tools/add_pack.py build/new_pack.txt` — checks the pack with the whole course and adds it to
   `content/5_weekly.txt` and `src/course.json`. Fix every reported problem and run it again until it says `added`.
5. `python3 -I tools/stress_check.py` — compares every stress mark with espeak's own guess. Look at each line
   for the new pack's words: espeak is often wrong on verb forms and endings, so decide with your own knowledge
   of Russian; if your mark was wrong, fix it in `content/5_weekly.txt` and run `tools/compile_course.py`.
6. `python3 -I tools/make_audio.py <id>` — audio for the new pack only.
7. `python3 -I tools/build_feed.py --bump` — rebuilds `www/`, checks all audio, raises the content version.
8. `python3 -I tools/smoke_test.py <id>` — must end with `SMOKE TEST PASSED`.
9. Commit everything (`content/5_weekly.txt`, `src/course.json`, `www/`, `plan/` if changed) with the message
   `Yangi to‘plam: <t> (+16 so‘z)` and push to the branch `rus`. Never force-push, never touch `main`.

If a step fails and cannot be fixed, push nothing: a half-finished pack must never reach the apps.
Never edit or delete existing lessons, packs or audio, `src/app.html`, `android/` or `apk/`.

## Pack format (`build/new_pack.txt`)

```
@pack p12 l20 | Oylar va sanalar | Мес+яцы и д+аты
tip: Sana aytish: **Сег+одня пе́рвое ма́я**... — one or two short lines in Uzbek, Russian in **bold**, then ` — ` and the meaning.
w: янв+арь | yanvar | 📅
w: ... 16 lines in total: Russian | Uzbek | emoji
s: Mening tug'ilgan kunim mayda. | Мой день рожд+ения в м+ае. | май апр+еле
s: ... 4 sentences: Uzbek | Russian | two wrong tiles
qa: Когд+а у вас день рожд+ения? | В +августе. | Tug'ilgan kuningiz qachon? | Avgustda. | В п+ятницу.;Мне тр+идцать лет.
qa: ... 2 items: question | answer | Uzbek question | Uzbek answer | wrong reply ; wrong reply
```

- **Stress:** write `+` right before the stressed vowel of every word with two or more vowels (`прив+ет`,
  `молок+о`, `+утро`). One-syllable words and words with `ё` get none (`чай`, `ёлка`, `тёплый`). Always write `ё`,
  never `е` in its place. The app shows the stress mark, the voice reads it, and the reading in Uzbek letters is made
  from it automatically — a wrong stress means a wrong lesson, so check every word.
- `w` — exactly 16 entries:
  - **Russian**: a common, useful word or a very short phrase that the course does not teach yet. Nouns in the
    nominative (`кирп+ич`), verbs as the infinitive (`кр+асить`) unless a fixed form is more useful (`Я опазд+ываю`).
  - **Uzbek**: the meaning in Uzbek Latin; write `o'` `g'` with a plain apostrophe (the tool turns them into `o‘`
    `g‘` and other apostrophes into `’`). If two words would get the same Uzbek, add a short note in brackets to
    both: `qo'l (kaft)` / `qo'l (bilak)`.
  - **emoji**: one fitting emoji (or a short label of up to 8 letters for grammar words).
- `tip` — one to three short lines in Uzbek with the most useful phrases of the topic.
- `s` — exactly 4 sentences: at most 9 words, built mostly from the pack words and words taught up to the `after`
  lesson; the two wrong tiles must not be in the sentence and should be plausible mistakes (wrong ending, wrong
  gender, a near word).
- `qa` — exactly 2 items: a simple everyday question and a natural short answer using pack words; the two wrong
  replies must be clearly wrong answers to that question.

The learner is an adult absolute beginner: prefer concrete everyday words, short sentences and the present tense
unless the topic's `after` lesson is later in the course. Look at `content/4_packs.txt` for complete examples.
