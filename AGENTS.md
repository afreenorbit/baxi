# Continuing Baxi

Read this first, then [docs/STATUS.md](docs/STATUS.md). [README.md](README.md) explains the idea.

## Rules that must not break

1. **Nothing is sent, booked or deleted without a clear yes.** Yes is matched by the fixed word lists in
   `pi/baxi/words.py`, never by the AI. Unclear means no. The whole sentence "add it to my calendar" also answers "Shall I add it?"; "add it" alone doesn't.
2. **That yes counts only while the task's owner is recognised and alone.**
3. **What is sent is exactly the draft and address that were shown.** An address comes only from what
   the person typed on the laptop page, never from speech, photos or the AI.
4. **Never send twice.** `Store.claim_send` lets one attempt through. After a dropped connection, tell
   the person to check their Sent folder. Don't retry.
5. **Tasks are private.** Show and speak them only to their owner, alone. The first sight of another known face hides them.
6. **The laptop only recognises faces, passes sound along and, if the owner starts `activity.py`, says one word about what
   they're doing.** That word comes from the fixed list `KINDS` in `pi/baxi/day.py`, and the Pi refuses anything else. Never send window
   names, page names, keys or pictures of the screen. All other work belongs on the Pi.
7. **Be honest.** Never say something was sent, saved or booked unless it was. A draft must not hold facts the person never said (`brain.invented`). Never show practice
   mode as Sarvam, or report its results as accuracy.

If you change behaviour covered by a rule, add a test for it first.

## Ask the owner before you

- run anything with `BAXI_AI=sarvam`, `run_on_laptop.py --real` or `check_sarvam.py`, because it spends credits (say the likely cost)
- set `BAXI_SEND_EMAIL=on`
- push or publish anything

Never open, print or commit `.env`, `*.env`, `key.txt`, Google token or client files, `people.json`, or
`laptop/face_models/baxi_face_model.npz` and `face_training/` photos (real people's faces).

## Sarvam

Before changing a Sarvam call, read https://docs.sarvam.ai/api/developer-tools/build-with-ai.md and
follow its "Instructions for AI agents". Look up models and parameters there, not from memory.

Learned from real calls: Sarvam 105B is fast and steady with **plain lines and `reasoning_effort="none"`**, but often breaks or
stops early on long JSON answers. So plans use `write` (plain text), and only short decisions use `ask` (JSON). Tool calling (`choose`)
is quick and reliable for splitting one sentence into several requests, but its "copied words" may be the whole sentence, so times are checked. Practice mode can't
show such problems, so after changing a prompt, run a few real sentences in all three languages.

**The Sarvam agent may only read, search and suggest.** Never give it a function that books, sends or deletes. `agent.Job` checks each answer, and the yes
stays in `Assistant`. Learned from real runs: ask for lists with one short item each; separators such as `|` inside text break in Hindi and Kannada.
It can repeat a refused answer for ever, so it is told to move on after three. Events repeat after each function result, so they are counted
once. After changing `INSTRUCTIONS` or `FUNCTIONS`, run a few real tasks in all three languages.

## Where things are

| File | Job |
| --- | --- |
| `pi/baxi_server.py` | Starts everything on the Pi; web routes; calendar reminders |
| `pi/baxi/assistant.py` | **The behaviour**: who's here, offers, approvals, timers. Start here |
| `pi/baxi/words.py` | Everything Baxi says in three languages; understands yes, no, reasons, water and mood |
| `pi/baxi/interpreter.py` | Twenty more languages through Sarvam Translate: their fixed words for yes and no, the greetings and spellings of "Baxi" that wake it, "speak in Tamil", and the LCD, history and calls in them |
| `pi/baxi/letters.py` | The twelve languages Bulbul has no voice for: whose voice each one borrows, and how to spell for it |
| `translate_screens.py` | Makes the four words files (LCD, laptop page, phone app, website). Run it after adding words to a screen. It spends credits |
| `website/server.py`, `one_baxi.py` | The website: pages, Google sign-in, and a Baxi for each person that sleeps when nobody looks. See website/README.md |
| `website/cloud.py`, `setup.sql` | What the website keeps in Supabase, encrypted. A change to a `web_` function has to be run in the SQL Editor too |
| `website/ui/` | The website's own pages. Baxi's page is `laptop/ui/index.html`, with `window.BAXI_SITE` set |
| `website/ui/home.js`, `home.css`, `gsap/` | The first page's show: Baxi takes a task out of "Later", starts it and asks. Its YES and NO are only a show, and no answer adds nothing. GSAP is our own copy; without it, or with less motion, the page stays still and readable |
| `public_demo.py` | A smaller demo without accounts, for one always-on server. See docs/PUBLIC_DEMO.md |
| `pi/baxi/dates.py` | Days and times in three languages, by fixed rules. They win over the AI |
| `pi/baxi/brain.py` | AI prompts, and checks on what comes back |
| `pi/baxi/phone_app.py` | Sends each person's chats to their phone app through Supabase, and reads their profile. Off until its settings are filled in |
| `pi/baxi/timer.py` | "Start a timer for 2 minutes", by fixed rules in three languages. Never the AI, which took "start" to mean work |
| `pi/baxi/voice_agent.py` | Baxi's calls, with a Sarvam Voice Agent. See docs/VOICE_AGENT.md |
| `pi/baxi/sarvam_ai.py` | Sarvam calls, cost records, daily limit |
| `tests/test_old_year.py` | The "Don't carry it into 2027" list: `Brain.put_off` sorts it, `Assistant._year_next` goes through it |
| `pi/baxi/mail_agent.py` | The second Sarvam agent, which writes emails, and how many a day each person gets. It can't send |
| `pi/baxi/agent.py` | The Sarvam Managed Agent: its instructions, its five functions, and the checks on every answer |
| `pi/baxi/practice_ai.py` | Free stand-in for Sarvam |
| `pi/baxi/day.py` | Today's list, what kind of day it is, and noticing work, drifting and stillness. Rules only, no AI |
| `pi/baxi/calendar_voice.py`, `gcal.py` | One checked calendar request; Google Calendar itself |
| `pi/baxi/wellness.py` | Water, mood, notes, sitting time, gentle reminders, weekly page |
| `pi/baxi/sound.py` | Makes quiet recordings louder, cuts long ones |
| `pi/baxi/screens.py`, `display.py`, `face.py`, `lcd.py` | Draw the LCD screens; keep them moving |
| `pi/baxi/store.py` | SQLite: tasks, steps, contacts, history, diary, spending |
| `pi/baxi/mailer.py`, `config.py`, `presence.py` | Email; settings, people and colours; movement sensor |
| `pi/hardware/` | Lights, head, button, robot speaker, clock. All off until `hardware_settings.json` turns them on |
| `pi/pi_audio.py`, `pi/baxi/mic.py` | Microphone on the Pi, with the voice on the laptop (`--laptop`) or on the Pi; when the mic is open |
| `pi/baxi/touch.py`, `pi/touch_setup.py` | The LCD's touch layer. Off until its pins are set up |
| `laptop/face_to_pi.py`, `face_id.py`, `face_models/` | Webcam to names; `n` photographs a notice |
| `laptop/activity.py` | Optional: turns the window in front into one word, such as `code` or `fun` |
| `laptop/talk_app.py`, `ui/index.html` | Microphone, speaker, documents and live screen in the browser |
| `phone_app/` | The Android app (Expo and Supabase). `supabase/setup.sql` holds the privacy rules; `npm test` there checks them |
| `run_on_laptop.py` | The whole thing on one computer: practice, or `--real` |
| `check_sarvam.py` | One small real request to every Sarvam product |

## Commands (from this folder)

```powershell
.\.venv\Scripts\pip install pytest
.\.venv\Scripts\python -m pytest -q tests
node tests\test_silence.js
.\.venv\Scripts\python run_on_laptop.py
```

Tests need no key, robot or internet. To redraw the preview pictures, run this from `pi`:
`python -m baxi.screens ../docs/screens`.

## Common changes

- **New sentence:** add all three languages to `PHRASES` in `words.py`. A test checks that none is missing.
- **New translated language:** add it to `EXTRA`, `_GREETINGS` and `_NAMED` in `interpreter.py`, `TRANSLATED` in `config.py`, `VOICES` and `NAME_ALOUD` in `sarvam_ai.py`, `LANGUAGES` in
  `laptop/ui/index.html` and `phone_app/src/words.ts`, `setup.sql` and the words in `tests/test_languages.py`, then run `translate_screens.py`. A translated yes must never count (`Assistant._checked`).
- **New screen:** add a `kind` to `render()`, using `mine` for the person's colour, and to `samples()` in `screens.py`, then to `docs/SCREENS.md`.
- **New Sarvam call:** add it to `sarvam_ai.py` with its price, to `practice_ai.py`, and to `check_sarvam.py`.
- **New thing Baxi can do from one sentence:** add it to `TOOLS` in `brain.py` and handle it in `Assistant._several`. Anything that sends, books or
  deletes must still ask for a clear yes.
- **New kind of task:** add it in `brain.understand`, `Assistant.prepare` and `Assistant._offer_line`.
- **The look:** one style everywhere, from the poster: orange desk, ink outlines, cream paper, Shantell Sans. The laptop page's colours are at the top of
  `laptop/ui/index.html`, the app's in `phone_app/src/ui.tsx`, and the weekly page's in `wellness.report`. Words on a person's colour are always ink.
  Look at the page in practice mode afterwards, with Hindi and Kannada too.
- **Phone app:** run `npm test` and `npm run check` in `phone_app`. Phones change only after a new build ("Making a new version" in its README). Ask the owner first.
- **New person:** add a photo folder in `face_training/Dataset/`, run the notebook there (it saves the model
  into `laptop/face_models/`), and add the same name to `people.json` on the Pi.

## Style

Plain words, short functions, few packages. Comments explain why. Don't write work dates in code or
docs. Update `docs/STATUS.md` when something is really tested on the robot. Don't add AI credit
lines to commits.
