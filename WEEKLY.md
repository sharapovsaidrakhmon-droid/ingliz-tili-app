# Weekly vocabulary pack — instructions for the automated run

Once a week a scheduled run adds **one new 16-word pack** to the course «Nemis tili — noldan» (German from zero
for Uzbek speakers, levels A0–A2, many of them going to work or live in Germany) and publishes it in `www/` on the
branch **`nemis`**. Installed Android apps check `www/manifest.txt` every 6 hours and download the new content by
themselves. Nothing else in the repository should change.

All Python tools are run with `python3 -I` (they find their own folder themselves).

## Steps

1. `bash tools/setup.sh` — Python packages and the two Piper voices (`$TTS_DIR`, default `~/.cache/de-tts`).
2. `python3 -I tools/next_topic.py` — prints the next topic: `id`, `t` (Uzbek title), `e` (German title),
   `after` (the lesson after which the pack opens) and `idea` (candidate words; some may already be taught —
   `add_pack.py` will tell you). Exit code 3 means `plan/topics.json` is used up: append 10 new everyday topics
   first (practical for an Uzbek adult living or working in Germany, not overlapping existing lessons and packs,
   each with 18+ candidate words).
3. Write the pack to `build/new_pack.txt` (format and rules below).
4. `python3 -I tools/add_pack.py build/new_pack.txt` — checks the pack with the whole course and adds it to
   `content/5_weekly.txt` and `src/course.json`. Fix every reported problem and run it again until it says `added`.
5. Check the readings: print the new pack from `src/course.json` (each `w` line is `German|reading|Uzbek|emoji`;
   sentences and replies carry their reading at the end) and read every reading against your own knowledge of
   German. The reading comes from espeak-ng, which is often wrong on compounds: the stress must be on the first
   part (`kOntoshtant`, `vEkselkurs`), `st`/`sp` inside a compound is `sht`/`shp`, an `h` after `t` is spoken
   (`rAthaus`). Fix a wrong one in `tools/common.py`: `PHON` (lower-case word → IPA, used for the reading AND the
   voice) or `EXCEPT` (lower-case word → ready reading, the voice stays as it is). Then run
   `tools/compile_course.py` again.
6. `python3 -I tools/make_audio.py <id>` — audio for the new pack only.
7. `python3 -I tools/build_feed.py --bump` — rebuilds `www/`, checks all audio, raises the content version.
8. `python3 -I tools/smoke_test.py <id>` — must end with `SMOKE TEST PASSED`.
9. Commit everything (`content/5_weekly.txt`, `src/course.json`, `tools/common.py` if changed, `www/`, `plan/` if
   changed) with the message `Yangi to‘plam: <t> (+16 so‘z)` and push to the branch `nemis`. Never force-push,
   never touch `main` or `rus`.

If a step fails and cannot be fixed, push nothing: a half-finished pack must never reach the apps.
Never edit or delete existing lessons, packs or audio, `src/app.html`, `android/` or `apk/`.

## Pack format (`build/new_pack.txt`)

```
@pack p12 l20 | Oylar va sanalar | Monate und Daten
tip: Sana aytish: **Heute ist der erste Mai** — Bugun birinchi may. One to three short lines in Uzbek, German in **bold**.
w: der Januar | yanvar | 📅
w: ... 16 lines in total: German | Uzbek | emoji
s: Mening tug'ilgan kunim mayda. | Mein Geburtstag ist im Mai. | am Juni
s: ... 4 sentences: Uzbek | German | two wrong tiles
qa: Wann haben Sie Geburtstag? | Im August. | Tug'ilgan kuningiz qachon? | Avgustda. | Am Freitag.;Ich bin dreißig.
qa: ... 2 items: question | answer | Uzbek question | Uzbek answer | wrong reply ; wrong reply
```

- **German spelling:** normal German with `ä ö ü ß` (never `ae`, `oe`, `ue`, `ss` in their place). Every noun starts
  with a capital letter and is written with its article: `der Tisch`, `die Lampe`, `das Auto` (plural-only nouns
  with `die`: `die Eltern`). Use `’` or `'` for an apostrophe (`Wie geht’s?`).
- `w` — exactly 16 entries:
  - **German**: a common, useful word or a very short phrase that the course does not teach yet. Nouns with
    their article, verbs as the infinitive (`streichen`) unless a fixed form is more useful (`Ich komme zu spät`).
  - **Uzbek**: the meaning in Uzbek Latin; write `o'` `g'` with a plain apostrophe (the tool turns them into `o‘`
    `g‘` and other apostrophes into `’`). If two words would get the same Uzbek, add a short note in brackets to
    both: `qo'l (kaft)` / `qo'l (bilak)`.
  - **emoji**: one fitting emoji (or a short label of up to 8 letters for grammar words).
- `tip` — one to three short lines in Uzbek with the most useful phrases of the topic.
- `s` — exactly 4 sentences: at most 9 words, built mostly from the pack words and words taught up to the `after`
  lesson; the two wrong tiles must not be in the sentence and should be plausible mistakes (wrong article, wrong
  ending, a near word).
- `qa` — exactly 2 items: a simple everyday question and a natural short answer using pack words; the two wrong
  replies must be clearly wrong answers to that question.

The learner is an adult absolute beginner: prefer concrete everyday words, short sentences, the polite `Sie` and the
present tense unless the topic's `after` lesson is later in the course. Look at `content/4_packs.txt` for complete
examples.
