![Baxi, the robot on your desk. "Later" is crossed out](docs/pictures/baxi.jpg)

# Baxi: every app reminds you, Baxi has already started

Baxi is a small desk robot for people who keep putting things off. You tell it a task once, in
English or any of 22 Indian languages. It does the first bit by itself, waits until you sit down, and finishes
it with you.

### [Talk to Baxi in your browser: heybaxi.vercel.app](https://heybaxi.vercel.app)

[Watch the touchscreen video](https://x.com/afreenorbit/status/2136842137887220081) ·
[Use the website](#use-it-now-on-the-website) · [Run it on your computer](#run-it-on-your-own-computer) · [Build the robot](#build-the-robot) ·
[Phone app](#the-phone-app) · [How it works](#how-it-works) · [Sarvam in Baxi](#made-with-sarvam-ai) · [Languages](#languages)

| Baxi comes as | You need | What's special |
| --- | --- | --- |
| **The website** | A browser | Works for anyone, in a minute. Same program, drawn on the page |
| **The robot** | Raspberry Pi 5, LCD touchscreen, presence sensor, a laptop | Knows your face, notices when you sit down, and you can tap it |
| **The phone app** | An Android phone, and the robot | Your talks at the desk, wherever you are |

## Tap it, or just say it

This is the real screen, filmed on a desk. A tap says yes. A tap on "tired" turns "later" into three easy minutes.

![A finger taps YES, then "tired", and Baxi offers three easy minutes](docs/pictures/touchscreen.gif)

| | |
| --- | --- |
| ![Presence sensor, LCD touchscreen and Raspberry Pi 5 on a desk](docs/pictures/on_the_desk.jpg) | ![Baxi corrects a wrong number to six](docs/pictures/viva.jpg) |
| **Real parts on a desk.** A Raspberry Pi 5, an LCD touchscreen and a presence sensor. | **It takes your viva.** Three questions from your own PDF. It catches a wrong answer and tells you the right one. |
| ![The LCD asks: Add Robotics meeting, today at 1 PM? YES or NO](docs/pictures/asks_first.jpg) | ![Baxi is calling you, on a phone](docs/pictures/call.jpg) |
| **It asks first.** Nothing goes into your Google Calendar without your yes. | **It calls your real phone.** It tells you your day and sends you back to work. |

The pictures come from our videos, which are cut shorter. The phone with Baxi's eyes is drawn; the call was real.

## Use it now, on the website

[Open the website](https://heybaxi.vercel.app/) · [Read the guide](https://heybaxi.vercel.app/guide) · [View every screen in the walkthrough](docs/GALLERY.md)

| Home | Baxi's desk |
| --- | --- |
| ![The website offers Google sign-in and guest access](docs/pictures/web/home.png) | ![Guest view with Talk, typing, the year-end list and document upload](docs/pictures/web/desk.png) |

1. Choose **Look around first** for a one-day guest session. Returning guests can choose **Continue as guest** or **Sign in with Google**. Guest work stays separate from your Google account.
2. For a personal workspace, sign in with Google. Set your name, language, colour, reminders and session length. Choose **Start with Baxi**.
3. Press **Talk** or type. Try *Start a timer for two minutes*. Use **Show Baxi a page** for a PDF, Word file or photo up to 4 MB. Ask *Take my viva* for an oral quiz.
4. Open **Chats** to revisit a conversation, **Profile** to change settings, or **Home** to return to the landing page. Keep the Baxi page open during timers and scheduled calls.

**Calendar access.** New Google Calendar connections are paused pending Google verification. New users get a demo calendar. Existing connections can still be disconnected in Profile. Google sign-in is separate.

**Email and calls.** The website prepares a draft. You choose **Copy** or **Open in my email app** and send it yourself. Phone calls require a signed-in account and a confirmed Indian mobile number. Guests cannot place calls. [Service limits](website/README.md#limits) · [Privacy](https://heybaxi.vercel.app/privacy)

## The phone app

The Android companion brings conversations from the **desk robot** to your phone. Open **Baxi** for the latest exchange, **Chats** for earlier conversations and **Profile** to change language or chat saving.

![Sign-in, latest conversation, Chats and Profile with sample data](phone_app/screens.png)

The app is available to our testers. A public release is planned. Website accounts and Android logins are separate. [Try sample conversations locally](phone_app/README.md#local-preview) or [set up an installed build](phone_app/README.md#using-an-installed-build).

## Don't carry it into 2027

<img src="website/ui/pictures/16_year.png" width="320" alt="Baxi's screen: Not into 2027, with one of three things ticked off">

Press **Clear my 2026 list**. Baxi asks, *"What did you keep putting off in 2026?"* Say it all at once:

> "Email my professor, renew my passport and book the dentist"

It picks the easiest one and starts it straight away: here, it writes the email. When that's done, it goes on with the next, until nothing on your list is left for 2027.

## What it does

1. **You dump a task on it.** "I have to email my professor about the internship, I keep avoiding it."
2. **It starts without you.** A Sarvam agent checks when you're free, looks up sources, writes the first page, splits the rest into
   small steps and picks times. Baxi asks, you say yes, and it's in your calendar.
3. **It catches you at the right moment.** You sit down, it recognises you and asks how you are. Only once you have settled in does it gently bring up one task.
4. **You finish it together.** For an email, a second Sarvam agent finds the right office on the web and writes a draft. Change it by talking.
   It is sent only after a clear yes, and on the website you send it yourself.
   For bigger tasks it sits with you for 10 minutes.
5. **If you put it off twice, it asks why** (too big, confusing, tired or forgot) and offers a smaller step.

![The Sarvam agent checks when you're free, searches the web, writes a first page, cuts the task into steps and picks times. Then Baxi asks](docs/pictures/agent.jpg)

It also:

- **reads** PDFs, Word files and photos of notices, answers questions about them, and puts their deadlines on your calendar after a yes
- **calls you** about a task you keep avoiding ([turn it on](docs/VOICE_AGENT.md)), or rings your own phone when you press **Call my cell phone** ([get a number](docs/VOICE_AGENT.md#your-own-phone))
- **keeps your day**: today's list, events added and deleted by voice, and a reminder before each one
- **notices** when you drift or leave, and pauses
- **chats**, takes notes, and keeps a small private diary of water, mood and breaks

## The screens

One thing at a time, in big text, on a 320 x 240 LCD. On the touchscreen, YES, NO and the four reasons are buttons.

![Fifteen LCD screens: hello, timer, what's stopping you, confirm, done, working, clock, reminder, today, doing, paused, drifting, booking, calling and viva](docs/pictures/lcd_screens.png)

Every screen changes to match the person Baxi recognises: their name, tasks, language and colour.

![Baxi's screens for three people](docs/screens/each_person.png)

## How it works

![You talk, Saaras hears, Sarvam 105B understands, the Sarvam agent decides, Bulbul asks, you say yes, and it goes to Google Calendar](docs/pictures/sarvam_flow.jpg)

### The parts

```mermaid
flowchart LR
  cam["<b>Laptop webcam</b><br/>who is sitting here"] -- "a name,<br/>never a picture" --> baxi
  page["<b>Laptop page</b><br/>microphone, speaker"] <-- "voice, and pages<br/>you show it" --> baxi
  desk["<b>On the robot</b><br/>LCD touchscreen,<br/>presence sensor"] <--> baxi
  baxi["<b>Baxi, on a Raspberry Pi 5</b><br/>tasks, timers, reminders,<br/>rules, SQLite"]
  baxi <--> sarvam["<b>Sarvam AI</b><br/>Hears and speaks: Saaras v4, Dictate, Bulbul v4, Translate<br/>Understands and checks: 105B, Prism<br/>Starts the work: Managed Agents<br/>Reads and finds: Document AI, Token Factory<br/>Calls you: Voice Agents"]
  baxi -- "only after<br/>your yes" --> out["<b>Google Calendar, email</b>"]
  baxi -- "your chats" --> app["<b>Phone app</b><br/>through Supabase"]
  style sarvam fill:#FFA63D,stroke:#111,color:#111
  style baxi fill:#111,stroke:#FFA63D,color:#fff
```

### One task, from "later" to done

```mermaid
sequenceDiagram
  actor You
  participant Baxi
  participant Sarvam
  You->>Baxi: "My DBMS assignment is due Friday"
  Baxi->>Sarvam: What did they say, and what do they mean?
  Baxi->>Sarvam: Agent, make a start
  Sarvam-->>Baxi: Sources, a first page, small steps, free times
  Baxi->>You: "Add 2 events?"
  You->>Baxi: "Yes", or a tap
  Baxi->>Baxi: Puts them in Google Calendar
  Note over You,Baxi: You say "later" twice
  Baxi->>You: "What's stopping you?"
  You->>Baxi: "Tired"
  Baxi->>You: "Just 3 easy minutes"
```

### What runs where

| Raspberry Pi: everything else | Laptop: only what the Pi can't do yet |
| --- | --- |
| Tasks, reminders, timers, screens, Sarvam AI, email, calendar | **Face recognition** with the laptop webcam, because the Pi camera isn't working |
| LCD, touch and presence sensor | Microphone and speaker, passed straight to and from the Pi. The Pi can also use [its own microphone](docs/PI_MICROPHONE.md) |
| Your day, sessions, noticing when you drift | Optional: one word about what you're doing, such as "code" or "fun" |

The laptop sends the Pi names, not pictures. The only files sent are pages you choose to show Baxi.
More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Made with Sarvam AI

| Sarvam product | What it does in Baxi |
| --- | --- |
| **Saaras v4** | Hears you, in all 23 languages |
| **Sarvam 105B** | Understands what you mean, and plans |
| **Managed Agents** | Two agents. One starts the work: searches, writes, splits it into steps, picks free times. One writes the emails you avoid |
| **Document AI** | Reads assignments, notices and forms |
| **Bulbul v4** | Speaks, and always asks before anything is booked or sent |
| **Voice Agents** | Calls you about a task you avoid, on the page or on your own phone |
| **Dictate** | "Take a note": talk freely, and it keeps the tidy version, without the "um"s |
| **Sarvam Prism** | Checks each sentence of an email against what you really said, before you hear it |
| **Token Factory** (EmbeddingGemma 2) | Finds the right part of a long PDF when you ask about it |
| **105B Conversations** | Friendly talk |
| **Translate** | Carries twenty more languages both ways between you and Baxi, and put the words on every screen into them |

The page shows each of them working, live. More in [docs/SARVAM.md](docs/SARVAM.md).

### What to say

| To | Say, in your own language |
| --- | --- |
| Hand over a task | "My DBMS assignment is due Friday, I keep avoiding it" |
| Hear your day | "What's on my calendar today?" |
| Add an event | "Add project review tomorrow at 5 pm", then "yes" |
| Start | "Let's start", or "start a timer for 10 minutes" |
| Don't carry it into 2027 | "Clear my 2026 list", then "email my professor, renew my passport and book the dentist" |
| Write an email | "I keep avoiding that email to the passport office", then "make it shorter" |
| Put it off | "Later", "I'm tired", "it's too big" |
| Get a call | "Call my phone in 5 minutes" |
| Study | Show it a PDF, then "take my viva" |
| Keep notes | "Take a note", then talk freely |
| Change language | "Speak in Tamil" |

## Languages

Baxi speaks **all 23 languages Sarvam lists**: English and 22 Indian ones. Say "speak in Tamil", start talking in another language, or pick one on
the website, the laptop page or in the phone app. Its voice, the robot's screen, the pages and the app all change.

![The same screens in every language](docs/screens/every_language.png)

| Language | Code | Hears you | Speaks | Calls you | Screen, pages and app |
| --- | --- | --- | --- | --- | --- |
| English | `en-IN` | yes | own voice | yes | yes |
| हिंदी Hindi | `hi-IN` | yes | own voice | yes | yes |
| ಕನ್ನಡ Kannada | `kn-IN` | yes | own voice | yes | yes |
| বাংলা Bengali | `bn-IN` | yes | own voice | yes | yes |
| ગુજરાતી Gujarati | `gu-IN` | yes | own voice | yes | yes |
| മലയാളം Malayalam | `ml-IN` | yes | own voice | yes | yes |
| मराठी Marathi | `mr-IN` | yes | own voice | yes | yes |
| ଓଡ଼ିଆ Odia | `od-IN` | yes | own voice | yes | yes |
| ਪੰਜਾਬੀ Punjabi | `pa-IN` | yes | own voice | yes | yes |
| தமிழ் Tamil | `ta-IN` | yes | own voice | yes | yes |
| తెలుగు Telugu | `te-IN` | yes | own voice | yes | yes |
| অসমীয়া Assamese | `as-IN` | yes | nearest voice | yes | yes |
| डोगरी Dogri | `doi-IN` | yes | nearest voice | in English | yes |
| मैथिली Maithili | `mai-IN` | yes | nearest voice | in English | yes |
| नेपाली Nepali | `ne-IN` | yes | nearest voice | in English | yes |
| संस्कृतम् Sanskrit | `sa-IN` | yes | nearest voice | in English | yes |
| सिन्धी Sindhi | `sd-IN` | yes | nearest voice | in English | yes |
| اردو Urdu | `ur-IN` | yes | nearest voice | in English | yes |
| कोंकणी Konkani | `kok-IN` | mixed | nearest voice | in English | yes |
| کٲشُر Kashmiri | `ks-IN` | mixed | nearest voice | in English | yes |
| बड़ो Bodo | `brx-IN` | weak, better to type | nearest voice | in English | yes |
| ꯃꯤꯇꯩꯂꯣꯟ Manipuri | `mni-IN` | weak, better to type | nearest voice | in English | yes |
| ᱥᱟᱱᱛᱟᱲᱤ Santali | `sat-IN` | weak, better to type | nearest voice | in English | yes |

"Nearest voice" means Bulbul has no voice for that language yet, so Baxi uses the closest one. "In English" means Voice Agents don't speak it yet.
English, Hindi and Kannada are Baxi's own sentences and rules; the other twenty go through Sarvam Translate.

A yes is matched with fixed words in the language you really spoke. A translation never counts as a yes. In the twenty translated
languages, your own task names and the first pages Baxi writes stay in English. How each one did: [docs/STATUS.md](docs/STATUS.md).

## Setup

Choose the part you want to run. The public website needs no installation. The commands below use PowerShell and Git. For the website or laptop you need Python 3.11 or newer. For the Android preview you need Node.js and npm. Skip the virtual environment if you only want the app.

```powershell
git clone https://github.com/afreenorbit/baxi
cd baxi
python -m venv .venv
```

### Website and server

From the repository root in a fresh checkout, start the free practice server.

```powershell
.\.venv\Scripts\python -m pip install -r requirements-demo.txt
$env:BAXI_AI = "practice"
.\.venv\Scripts\python website\server.py
```

Open [localhost:7870](http://localhost:7870) and press **Look around first**. With no cloud settings, stopping the process clears the data. For an existing configured checkout, use the [isolated local command](website/README.md#try-it-on-your-computer).

For your own hosted server, follow the [deployment guide](website/README.md#put-your-own-online).

1. Create a Supabase project, run [website/setup.sql](website/setup.sql) and configure the web key and encryption secret. Keep the encryption secret safe across deployments.
2. Configure a Google web client for sign-in. Register the exact callback `https://YOUR-NAME.vercel.app/google/back`.
3. Configure Sarvam and the daily budgets. Voice calls require separate settings. Deploy the container to your Vercel project and [check the guest and account flows](website/README.md#check-the-deployment).

### Android preview and installation

- **Preview without a robot.** Run [the two local processes](phone_app/README.md#local-preview) for sample Supabase data and Expo. Sign in with the fixture account and open **Cricket viva**.
- **Build for a robot.** Follow the [Android setup guide](phone_app/README.md#setting-it-up). Apply the app SQL, create separate user and robot logins, map each person, configure the publishable key and connect the Pi.
- **Install or update.** The current Expo `phone` profile builds an internal APK. Open the build link on Android, install it and use your provisioned account. [Distribution and updates](phone_app/README.md#making-a-new-version)

## Run it on your own computer

To simulate the robot and laptop together, use the same checkout and virtual environment. This opens [localhost:8765](http://localhost:8765).

```powershell
.\.venv\Scripts\python -m pip install -r pi\requirements.txt -r laptop\requirements.txt
```

**Free, without any key** (simple English rules, basic drafts):

```powershell
.\.venv\Scripts\python run_on_laptop.py
```

**With real Sarvam**, copy the settings file if needed, and put your key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai) after `SARVAM_API_KEY=`.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
.\.venv\Scripts\python run_on_laptop.py --real
```

It spends up to about ₹5 of Sarvam credits. Emails are never really sent from here. Add any of these at the end:

| Add | What it does |
| --- | --- |
| `--language ta-IN` | Starts in Tamil. [All the codes](#languages) |
| `--rupees 20` | Lets it spend more |
| `--face` | Your webcam decides who is there. Needs [your own face model](face_training/) |
| `--calendar` | Your real Google Calendar, after [connecting it](docs/GOOGLE_CALENDAR.md) |

### All the settings

They go in `.env`, which is never pushed. Practice mode needs no key. Real Sarvam inference needs the first setting.

| Setting | What it turns on | How to get it |
| --- | --- | --- |
| `SARVAM_API_KEY` | Everything Sarvam does, except calls | [dashboard.sarvam.ai](https://dashboard.sarvam.ai) |
| `SARVAM_VOICE_KEY`, `_ORG`, `_WORKSPACE`, `_AGENT`, `_VERSION` | Calls on the page | [docs/VOICE_AGENT.md](docs/VOICE_AGENT.md) |
| `SARVAM_PHONE_CONNECTION`, `SARVAM_PHONE_NUMBER` | Calls to your real phone | [Rent a number](docs/VOICE_AGENT.md#your-own-phone) |
| `BAXI_PHONE_YOURNAME` | Whose phone rings | Your own number, like +919876543210 |
| `BAXI_WEB_…`, `GOOGLE_CLIENT_…` | Your own copy of the website | [website/README.md](website/README.md) |

To see the screens change, type one of these in the same window and press Enter: a name such as `Akshay`, `nobody`, `doing fun 60`,
or `day 2030-01-07 09:00` to jump ahead. To check every Sarvam product and language (about ₹5): `.\.venv\Scripts\python check_sarvam.py`

## Build the robot

1. Wire the LCD touchscreen: [docs/WIRING_LCD.md](docs/WIRING_LCD.md)
2. Set up the Raspberry Pi, with two commands: [docs/SETUP_PI.md](docs/SETUP_PI.md)
3. Connect the laptop, which sees faces and lends its microphone: [docs/SETUP_LAPTOP.md](docs/SETUP_LAPTOP.md)
4. Teach it your face: [face_training/](face_training/)

The 3D-printed body is optional: [body/PRINT_GUIDE.md](body/PRINT_GUIDE.md)

## Tests

Run the Python tests and microphone silence checks from the repository root after installing the laptop and website dependencies. These tests use stand-ins and spend no Sarvam credits.

```powershell
.\.venv\Scripts\python -m pip install pytest
.\.venv\Scripts\python -m pytest -q tests
node tests\test_silence.js
```

For the Android app, run these from the repository root in a separate terminal.

```powershell
cd phone_app
npm ci
npm test
npm run check
```

[Year-end examples](tests/test_old_year.py) · [Website tests](tests/test_website.py) · [Language checks](tests/test_languages.py) · [Real device tests](docs/STATUS.md)

## The body

The screen and the Raspberry Pi work today. The 3D-printed body is still printing: [body/PRINT_GUIDE.md](body/PRINT_GUIDE.md).

![Baxi's body as a 3D model, with the LCD screen and Raspberry Pi inside](docs/pictures/body.jpg)

## Folders

| Folder | What's in it |
| --- | --- |
| `pi/` | Everything that runs on the robot. Copy this folder to the Pi |
| `laptop/` | Face recognition, and the page with the microphone and speaker |
| `website/` | The website: sign-in, setup, chats, and a Baxi for each person. [How to put up your own](website/README.md) |
| `phone_app/` | The Android app: your own chats with Baxi and your profile, behind your own login. [How to set it up](phone_app/README.md) |
| `face_training/` | Training notebook. Supply your own photos locally. |
| `body/` | The robot's 3D-printed shell |
| `docs/`, `tests/` | Guides and automatic tests |

## Read more

| File | What's in it |
| --- | --- |
| [AGENTS.md](AGENTS.md) | **Start here to continue the work**, whether you're a person or an AI agent |
| [docs/STATUS.md](docs/STATUS.md) | What is tested, what isn't, and what to do next |
| [docs/FEATURES.md](docs/FEATURES.md) | Every feature: how it behaves, where its code is, how to try it |
| [docs/SCREENS.md](docs/SCREENS.md) | The LCD screens |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How the parts fit together |
| [docs/API.md](docs/API.md) | The messages between the laptop and the Pi |
| [docs/SARVAM.md](docs/SARVAM.md) | Sarvam models, prices and the spending limit |
| [docs/VOICE_AGENT.md](docs/VOICE_AGENT.md) | Baxi's calls, and how to turn them on |
| [docs/HARDWARE.md](docs/HARDWARE.md), [WIRING_LCD.md](docs/WIRING_LCD.md), [PI_MICROPHONE.md](docs/PI_MICROPHONE.md) | The robot's parts |
| [website/README.md](website/README.md) | The website, its limits, and putting it online |
| [docs/PUBLIC_DEMO.md](docs/PUBLIC_DEMO.md) | A smaller demo without accounts, for one always-on server |
| [docs/GOOGLE_CALENDAR.md](docs/GOOGLE_CALENDAR.md) | Connecting a calendar |
| [docs/SAFETY.md](docs/SAFETY.md) | Rules about sending, privacy and secrets |
