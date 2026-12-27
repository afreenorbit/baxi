# Status

"Tested" means it was actually run. Update this page whenever that changes.

## Tested with real Sarvam

`check_sarvam.py` passed for every product, in English, Hindi and Kannada where it matters, and for the translated languages as below:

| Product | What was checked |
| --- | --- |
| Bulbul v4 Flash, Saaras v4 | Bulbul spoke a sentence, and Saaras heard the same words in the right language. About 1 second for both |
| Sarvam 105B | Tasks, dates, plans, emails, notices, questions about a document. About 0.4 seconds for a decision |
| Sarvam 105B Conversations | Friendly replies |
| Document AI | Read a made-up notice from a picture, about 3 seconds. The date and time were right |
| Translate | A calendar message into Hindi |
| Eight more languages (Bengali, Gujarati, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu) | One calendar question each, translated, spoken by Bulbul, heard by Saaras and translated back: the event, day and time survived in all eight. Their words for yes and no were heard as yes and no. Bengali first lost the event's name and Odia gained a stray word, so those two use `sarvam-translate:v1` |
| Twelve more (Assamese, Bodo, Dogri, Kashmiri, Konkani, Maithili, Manipuri, Nepali, Sanskrit, Santali, Sindhi, Urdu) | The same question and yes/no, in the nearest Bulbul voice. **Good:** Assamese, Dogri, Maithili, Nepali, Sanskrit, Sindhi, Urdu. **Mixed:** Konkani and Kashmiri, right in some runs only. **Weak:** Bodo, Manipuri and Santali: yes or no may be heard, but whole sentences come back wrong or in part. Typing works better in these. Nothing was ever taken for a yes by mistake |
| The words on the screens | Sarvam 105B and Translate put the LCD, laptop page and phone app into 22 languages. The letters were looked at on every kind of screen, and shifted lines in Kashmiri, Tamil and Marathi were found and fixed. The website's menu fits on one line in all 22, at laptop and phone width. One Sanskrit sentence stays in English. No fluent speaker has read them yet |
| Dictate | "Tuesday, no, Wednesday" became Wednesday in English, Hindi and Kannada, spoken by Bulbul |
| Sarvam Prism | Four made-up email drafts, from requests in all three languages: it was at least 95% sure about each of the 3 sentences nobody said in the last three, and at most 48% about the 8 honest ones. It found the one in the first too |
| Token Factory | Found one fact near the end of a made-up document of about 90,000 letters |
| The live website | [heybaxi.vercel.app](https://heybaxi.vercel.app): looking around, the 2026 list in English, Hindi and Tamil, emails, chats and spoken replies work, at laptop and phone width. The sign-in button opens Google's page with the right return address. As a new guest: an email stayed as it was when a calendar question came in between, an event went on the demo calendar after a yes, and a made-up notice (one JPG) was read with the right date, time and room. Hindi and Tamil answers came, but "what's on my calendar tomorrow?" was misread in both: once as a due date, once as "later". That is fixed and tested in code, not yet tried again there. A whole sign-in, a connected calendar, the microphone and phone calls haven't been tried there yet |
| Don't carry it into 2027 | On the website, with real Sarvam: a list told in English, Hindi, Kannada and Tamil was sorted easiest first, its email was ready in 3 to 6 seconds, and "I sent it" ticked it off. "Read it" and "what is the email about?" work too. In five more lists, in Tamil, Telugu, Bengali, Marathi and Malayalam, every task was found; one clipped Tamil list became a single task. Not tested with a microphone or on the real LCD |
| The email agent | On the website: emails to the passport office (English), a professor (Hindi), an internet company (Kannada) and a landlord (Tamil), each ready in 3 to 5 seconds. A change, filling in a missing name and "yes" worked, and nothing was sent. A whole conversation with spoken replies cost ₹1.30 to ₹2.30 by Baxi's estimate. Asked six times for the account owner's details, it had none. **Changes to a draft:** "make it shorter", "more polite", "add that I was ill" and "write it in Hindi" work on made-up emails with real Sarvam 105B. "Shorter" was asked in English, Hindi and Kannada. On the live website "make it shorter", filling in a name and "more polite" worked in English. Asking something else no longer changes the open email: with real Prism, 71 of 72 made-up sentences in three languages were sorted right, after tuning on the same sentences. Before, the same email came back. An 8-word email stays as it is, and Baxi says so |
| Managed Agents | Eight tasks (4 English, 2 Hindi, 2 Kannada): each got a first page, small steps and free times, in 4 to 8 seconds |

- **A Baxi draft, sent for real:** a draft made on the website was put into Gmail, sent once, and arrived in a second account. Opening Gmail with **Open in my email app** was not part of that test.
- **Content Studio:** the 15-second film was dubbed into 11 Indian languages. The first dubs turned "I ask before I book" into an order to the viewer; after a clearer line and a note,
  Saaras heard Baxi say it will ask in all 11. No fluent speaker has reviewed them yet.
- **Several requests in one sentence:** 12 sentences (7 English, 3 Hindi, 2 Kannada) were split correctly, each in under a second. The rules were
  adjusted on these same sentences.
- **A whole pretend week:** a PDF with three dates, a plan for the day, ticking things off, then waking up on two later days. The calendar was a stand-in.

- **Talking back and forth:** 12 typed conversations (8 English, 3 Hindi, 1 Kannada) with a pretend calendar: answering "What time?", "I told you the 26th, not
  the 29th", "make it 7 pm", two days at once, "never mind". Every event ended on the right day. The rules were adjusted on these same conversations.
- **The whole path with the agent:** a face from a saved photo, a spoken task, the agent, Baxi's question, a spoken yes, and both events in a real
  Google Calendar (removed afterwards). In Hindi, with a PDF read by Document AI, a "no, tomorrow at 6" and a pretend calendar.

Also with real Sarvam: three spoken conversations from start to finish (an email in English, an assignment in Hindi,
a report in Kannada), and the laptop page with typed Hindi and a photographed notice.

**The laptop page in all 23 languages:** picked one after another; every word changed and every button still fitted. Tamil and Urdu were also typed to, and
"speak in Malayalam" changed the voice, the replies and the page.

**Call my cell phone, on a real phone:** Sarvam rang a real phone in English. Baxi read out the day, answered, hung up by itself after 31 seconds and
spoke again at the screen about 13 seconds later. A call that was cut was noticed after 2 minutes and cost nothing.

**Not an accuracy score:** the voices were Bulbul's, not people's, and the 30 sentences used to improve understanding were
also the ones it was checked on (30 of 30 at the end). Real voices, accents and noisy rooms are untested.

## Tested on the robot

With a Raspberry Pi 5 (2 GB), a USB microphone, real Sarvam, and the laptop as camera, page and speaker:

- **Timers:** Akshay asked for 2 minutes in ordinary words and Baxi started them, instead of offering revision as it had the evening before.
- **A phone call asked for in advance:** Akshay said to call in about a minute. Baxi waited, then rang a real phone. "Call my cell phone" from the page works too.
- **Saving chats for the phone app:** real Supabase, the Android app on a real phone, and chats from the robot showing up in it, for one person.
- **A spoken viva in English:** Baxi recognised Akshay, asked three questions from a PDF about cricket, and heard every answer through the Pi's microphone,
  hands-free.
- **Touch** was set up with the four crosses, and **the presence sensor** answered on GPIO 24. Wiring: [WIRING_LCD.md](WIRING_LCD.md).

Typed on a laptop with real Sarvam and a page of cricket notes: Baxi answered questions that joined two facts, said when something wasn't in the notes, ran vivas in
English and Hindi, and caught a wrong number. It bent a fact once and called one question a viva request; both were changed afterwards.

Not a measure of accuracy: one person, one quiet session.

## Tested on the website

Run on a laptop, with real Sarvam and the real Supabase project:

- **A guest in English:** typed a task; the Sarvam agent wrote a first page, steps and free times in about 10 seconds, for ₹0.21. Its server was then stopped the
  hard way, and Baxi woke up with the task still there.
- **Tamil and Hindi:** in Tamil, "add project review tomorrow at 5" and a yes went into the pretend calendar. In Hindi the pages were looked at.
- **Speech and a photo:** a spoken sentence (Bulbul's voice) was understood, and the date on a made-up notice was read right.
- **The database:** `setup.sql` ran on a separate Postgres and then on Supabase. A wrong key, or no key, gets nothing.
- **Automatic tests** (`tests/test_website.py`, with stand-ins for Google, Sarvam and Supabase): signing in, two people kept apart, one copy at a time,
  two calls a day for a person and for a number, "stop calling me", limits, deleting an account.

Not tested yet: signing in with a real Google account, a real phone call from the website, many people at once, and a fluent reader for the new words.

## Tested on a laptop, free

- **Automatic tests:** behaviour, screens, routes, email results, calendar, documents, diary, dates and hardware logic. They
  use a fake clock, mail server and calendar.
- **Your day, drifting, leaving and coming back:** in the browser with `run_on_laptop.py`, using pretend activity.
- **Face recognition:** the real model, on the project's saved test photos.
- **The face chooses the calendar:** `run_on_laptop.py --face` with saved photos of two people and pretend calendars. Each event went only to the
  recognised person's calendar.
- **The page, in a browser:** desktop and phone width.
- **The poster look:** the laptop page in practice mode, and its timer, viva, call, email and webcam views with made-up data. The phone app's four screens in a
  browser, with a stand-in for Supabase and made-up chats. The app's Android code also bundles without errors.

- **The public demo page:** in practice mode, in a browser: opening it, adding an event and the YES button. Automatic tests check that visitors can't see each other.
- **Calls:** ringing, answering, talking, hanging up and booking after a yes, in the browser, with a stand-in for Sarvam's Voice Agents service.
  Sarvam 105B, the real one, read 34 typed calls (16 English, 9 Hindi, 9 Kannada) and 32 ended as they should. The rules were adjusted on 24 of
  them. Of the 10 fresh ones, 9 were right, and the other was only put off.

## Not tested yet

| What | Why it matters |
| --- | --- |
| The public page with real Sarvam and many visitors | Only tried in practice mode. 40 pretend visitors needed under 100 MB |
| Calls in the nine newer call languages (Assamese, Bengali, Gujarati, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu) | The hello and the after-call rules are tested with stand-ins. The agent must also allow them ([VOICE_AGENT.md](VOICE_AGENT.md)) |
| The language picked in the phone app, with the real Supabase | Tested with a stand-in. `setup.sql` has to be run once more |
| The new languages on the real LCD | Drawn with the Pi's own fonts on a computer, not yet on the robot |
| The twenty translated languages in a whole conversation, with a person's own voice, and their words for yes and no checked by a fluent speaker | A missing word only makes Baxi ask again |
| "Take a note" with a person's own voice | Dictate only heard Bulbul's voice |
| A whole call with a real Sarvam Voice Agent | Sarvam accepts the key and gives a call address. Nobody has talked through it yet ([VOICE_AGENT.md](VOICE_AGENT.md)) |
| `face_to_pi.py` with a live webcam | `run_on_laptop.py --face` recognised Afreen live (the score sat close to the pass mark, so the name is kept once found), but sending names to the Pi was only tried with saved photos |
| The phone app's poster look on a real phone | Only seen in a browser. The phones keep the old look until a new version is built and installed |
| The laptop page's sound wave with a real microphone | Only seen with a made-up loudness |
| The phone app for two people at once | The privacy rules are tested with a stand-in for Supabase. Nobody has yet signed in as a second person and looked |
| Timers and phone calls in Hindi and Kannada | Automatic tests only |
| Talking through the page with a real microphone | Sarvam heard recorded voices, and the silence detector passed its tests, but not together with a person |
| Viva in Hindi and Kannada, and how fair the marks are | Only one English viva so far |
| The YES, NO and reason buttons on the LCD during real use | The crosses worked; the buttons have automatic tests only |
| Waking up on "hello" or "Baxi", in all 23 languages | Automatic tests only, with typed words. How Saaras really writes "Baxi" in the twenty translated languages, how often it misses its name, or wakes by mistake, is unknown |
| `activity.py` during a real working day | Its word lists were only checked on sample window names |
| Sending a real email | Only a fake mail server was used |
| Reading more than the main calendar, with a real account | It needs a new sign-in. Only tested with a stand-in for Google |
| Hindi and Kannada on the LCD | The test computer lacked the library that joins letters. Without it, Baxi uses English |
| Hindi and Kannada sentences | They need a check by a fluent speaker |
| Lights, head, button, robot speaker | Only simulated |

Face recognition scored 98.8%, but on only 83 photos of three people. One test photo of Afreen only just
passed (0.55, with 0.525 needed), so add more photos.
In `test_3.jpeg` no face is found at all, because it fills the whole picture: sit at a normal desk distance.

## Known limits

- **A photo of your face might fool the camera.** That's why sending also needs a spoken or pressed yes.
- **Baxi can't tell voices apart.** It assumes the person in front of the camera is the one talking.
- **Laptop webcams are weak at small print.** For a full page, upload a phone photo on the laptop page.
- **A booked time isn't checked again** for clashes added after Baxi found it.
- **What the agent writes is a starting point.** Baxi checks its form, times and links, not whether every sentence is right.
- **The check for made-up details in emails** catches numbers, days and "I have finished / attached / it ready" claims, mostly in English.
  Always listen to the draft.

## Next steps, in order

1. **Build the phone app again and install it on everyone's phone.** The version on the phones shows email drafts as plain text; the new one adds Copy and Open in my email app. This needs the Expo account that owns the project and the real Supabase address and key, so do it
   on a laptop that has both. Steps: [Making a new version](../phone_app/README.md#making-a-new-version).
2. On a real phone, check the lettering, the icon, Hindi and Kannada chats, and the back button. Then have a second person sign in and check they see only their own chats.
3. Copy the new `pi` folder to the Pi ([SETUP_PI.md](SETUP_PI.md)), so the "This week" page gets the new look too.
4. Talk to `run_on_laptop.py --real` with a real microphone, in all three languages. This spends Sarvam credits.
5. Run practice mode on the Pi with the LCD and sensor, then the laptop programs with a live webcam.
6. Have fluent speakers check the Hindi and Kannada.
7. Test one real email, sent to yourself.
8. Compare avoided tasks started with and without Baxi, with a few friends.

## Ideas for later

Nothing here is started or promised.

- **Hand lettering for Hindi and Kannada.** Shantell Sans has neither script, so they use the computer's or phone's own font.
- **More in the phone app:** see "Not in version 1" in [its plan](../phone_app/buildup.md).
