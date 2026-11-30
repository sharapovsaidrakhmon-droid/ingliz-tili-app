# Weekly vocabulary pack — instructions for the automated run

Once a week a scheduled run adds **one new 16-word pack** to the course "Ingliz tili — noldan" (English from zero
for Uzbek speakers, levels A0–A2) and publishes it in `www/`. Installed Android apps check `www/manifest.txt`
every 6 hours and download the new content by themselves. Nothing else in the repository should change.

## Steps

1. `bash tools/setup.sh` — Python packages and the Kokoro voice model (`$TTS_DIR`, default `~/.cache/ingliz-tts`).
2. `python3 tools/next_topic.py` — prints the next topic: `id`, `t` (Uzbek title), `e` (English title), `after`
   (the lesson after which the pack opens) and `idea` (candidate words, none of them taught yet).
   Exit code 3 means `plan/topics.json` is used up: append 10 new everyday topics first (practical for an adult
   in Uzbekistan, not overlapping existing lessons and packs, each with 18+ candidate words not yet in the course).
3. Write the pack to `build/new_pack.json` (format and rules below).
4. `python3 tools/add_pack.py build/new_pack.json` — it checks the pack and adds it to `src/course.json`.
   Fix every reported problem and run it again until it says `added`.
5. `python3 tools/make_audio.py <id>` — audio for the new pack only.
6. `python3 tools/build_feed.py --bump` — rebuilds `www/`, checks all audio, raises the content version.
7. `python3 tools/smoke_test.py <id>` — must end with `SMOKE TEST PASSED`.
8. Commit everything (`src/course.json`, `www/`, `plan/` if changed) with the message
   `Yangi to‘plam: <t> (+16 so‘z)` and push to `main`. Never force-push.

If a step fails and cannot be fixed, push nothing: a half-finished pack must never reach the apps.
Never edit or delete existing lessons, packs or audio, `src/app.html`, `android/` or `apk/`.

## Pack format

```json
{
 "id": "p11",
 "after": "l16",
 "t": "Meva va sabzavotlar",
 "e": "Fruit and vegetables",
 "tip": "Bozorda: **How much are the grapes?** — Uzum qancha turadi? ...\nSifatlar: **sweet** — shirin, ...",
 "w": ["grapes|greyps|uzum|🍇", "... 16 words in total"],
 "s": ["Bir kilo uzum bering, iltimos.|A kilo of grapes, please.|two melon", "... 4 sentences"],
 "qa": ["How much are the peaches?|Ten thousand sum a kilo.|Shaftoli qancha turadi?|Kilosi o‘n ming so‘m.|I like peaches.;Yes, they are.", "... 2 items"]
}
```

- `w` — exactly 16 entries `english|reading|uzbek|emoji`:
  - **english**: a common, useful word (or a very short phrase) that the course does not teach yet.
  - **reading**: how to say it, written with Uzbek Latin letters exactly like the rest of the course (American
    pronunciation, lowercase): `:` after a long vowel (`tu:lz`, `si:`, `kyu:kamber`); `e` for the vowels in
    *cat* and *about* (`hemer`, `leder`, `benene`); `ey`, `ay`, `ou`, `au` for diphthongs (`neyl`, `tray`,
    `peteytou`, `kau`); `j` for the sounds in *job* and *measure* (`mejer`, `kebij`); `ch`, `sh`, `ng`; keep
    `th` and `w` as they are — never write `v` for `w`. Look at `src/course.json` for many more examples.
  - **uzbek**: the meaning in Uzbek Latin (use `‘` in o‘ and g‘, `’` for the tutuq belgisi, as the course does).
    If two words of the pack would get the same Uzbek, add a short note in brackets to both: `qo‘l (kaft)` / `qo‘l (bilak)`.
  - **emoji**: one fitting emoji.
- `tip` — two short lines in Uzbek with the most useful phrases of the topic; English in `**bold**`, then ` — `
  and the Uzbek meaning; lines separated by `\n`.
- `s` — exactly 4 sentences `uzbek|english|tile tile`: at most 9 words, built mostly from the pack words and words
  taught up to the `after` lesson; the last part is two plausible wrong word tiles that are not in the sentence.
- `qa` — exactly 2 items `question|answer|uzbek question|uzbek answer|wrong reply;wrong reply`: a simple everyday
  question and a natural short answer using pack words; the two wrong replies must be clearly wrong.

The learner is an adult absolute beginner: prefer concrete everyday words, short sentences and present tense
unless the topic's `after` lesson is later in the course.
