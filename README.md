<div align="center">

# Baxi

### Every app reminds you. Baxi has already started.

A little robot for people who keep putting things off.<br>
Tell it once. It does the first bit, asks before anything goes in your calendar, and stays with you until it's done.

**[▶ Try it live](https://heybaxi.vercel.app/)** &nbsp;·&nbsp; **[Watch the film](docs/videos/baxi_90s.mp4)** &nbsp;·&nbsp; **[Run it yourself](#run-it-yourself)** &nbsp;·&nbsp; **[Sarvam products we used](#built-with-sarvam)**

![Baxi, a small white robot with a screen for a face, next to the word Later crossed out](docs/pictures/baxi.jpg)

</div>

| | |
| --- | --- |
| **Live link** | [heybaxi.vercel.app](https://heybaxi.vercel.app/). No login needed: press **Look around first** |
| **Code** | [github.com/afreenorbit/baxi](https://github.com/afreenorbit/baxi) |
| **Film** | [90 seconds](docs/videos/baxi_90s.mp4), or [15 seconds in 12 languages](docs/VIDEOS.md#one-film-twelve-languages) |
| **Hackathon** | [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon), **Stop Procrastinating** track |
| **Languages** | English and 22 Indian languages |

**On this page:** [The problem](#the-problem) · [What Baxi does](#what-baxi-does) · [Try it in two minutes](#try-it-in-two-minutes) · [Built with Sarvam](#built-with-sarvam) · [How it works](#how-it-works) · [Run it yourself](#run-it-yourself) · [Robot and phone app](#the-robot-and-the-phone-app) · [What people told us](#what-people-told-us) · [Privacy](#privacy-and-safety) · [What isn't ready](#what-isnt-ready-yet) · [Guides](#folders-and-guides)

## The problem

A reminder that says *study DSA* still leaves you staring at a blank page. Where do you begin? How much can you do before class? What if you're already tired?

Starting is the hard part, so Baxi does that part for you. Our resolution is simple: **don't carry it into 2027.**

## What Baxi does

1. **You tell it what you're avoiding.** *"My DBMS assignment is due Friday and I keep avoiding it."*
2. **It makes a start.** A Sarvam agent looks things up, writes a first page, splits the rest into small steps and finds a free time.
3. **It asks first.** Nothing goes in your calendar until you say yes.
4. **It stays with you.** Baxi runs a timer, quizzes you on your own notes and moves you to the next step.
5. **If you put it off twice, it asks why.** Say *"I'm tired"* and it offers something you can do in three minutes.

![Baxi celebrates a yes, files the page under Started, then takes the next task out of Later](docs/pictures/web/baxi_show.gif)

It also:

- **drafts the email you're avoiding.** You check it and send it yourself.
- **clears your 2026 list.** Say everything you put off this year, and it sorts the list with the quickest wins first.
- **takes your viva.** Show it a PDF, a Word file or a photo, and it asks you questions about it.
- **questions unsafe goals.** Ask for 10 litres of water a day and it suggests 2 to 3 litres before planning anything.
- **calls your phone** about a task, if you sign in and add your number.

| It checks that a goal makes sense | It plans the better one after a yes |
| --- | --- |
| ![In Hindi, Baxi says 10 litres of water a day is too much and suggests 2 to 3 litres](docs/pictures/web/goal_asks.jpg) | ![After a yes, Baxi says it is starting on 2 to 3 litres of water](docs/pictures/web/goal_yes.jpg) |

[Every feature](docs/FEATURES.md) · [More pictures](docs/GALLERY.md)

## Try it in two minutes

You need only a browser, on a laptop or a phone.

1. Open **[heybaxi.vercel.app](https://heybaxi.vercel.app/)** and press **Look around first**. There's no login and no form.
2. Press **Talk** and allow the microphone, or type instead.
3. Try one of these:

| Say or type | What happens |
| --- | --- |
| *My DBMS assignment is due Friday and I keep avoiding it* | Baxi writes a first page and small steps, then offers times |
| Press **Clear my 2026 list**, then *I kept skipping DSA and not learning chess* | One sentence becomes two tasks, **Practice DSA** and **Learn chess** |
| *I keep avoiding that email to the passport office* | It finds the right office and drafts the email |
| *I want to drink 10 litres of water every day* | It suggests a safer goal first |
| Press **Show Baxi a page**, add a PDF, then *Take my viva* | It asks you questions from your own notes |
| *Start a timer for two minutes* | A countdown appears on Baxi's face |
| *Speak in Tamil* | Its voice and the whole page change language |

After you press **Talk**, Baxi listens again each time it has answered. Press **Talk** while it's speaking to interrupt.

| Home | Baxi's desk |
| --- | --- |
| ![The homepage with Google sign-in and Look around first](docs/pictures/web/home.png) | ![Baxi's desk with example sentences, Talk, typing and document upload](docs/pictures/web/desk.png) |

**Guest or Google sign-in?** Guests get a practice calendar and no phone calls. Signing in with Google gives you your own Baxi on any device, with your name, voice, language and chats. [More things to say](docs/FEATURES.md#what-to-say) · [Guide on the website](https://heybaxi.vercel.app/guide)

## Built with Sarvam

Baxi hears, understands, reads, speaks and calls with Sarvam AI.

| Sarvam product | What it does in Baxi | Code |
| --- | --- | --- |
| **Saaras v4** (speech to text) | Hears you, in any of the 23 languages | [`transcribe`](pi/baxi/sarvam_ai.py) |
| **Sarvam 105B** | Understands what you mean, checks that a goal makes sense, plans, and answers questions about your pages | [`choose`, `ask`, `write`](pi/baxi/sarvam_ai.py) · [brain](pi/baxi/brain.py) |
| **Sarvam 105B Conversations** | Handles friendly talk | [`chat`](pi/baxi/sarvam_ai.py) |
| **Managed Agents** | Two agents. One starts your work, the other researches and writes the email you're avoiding | [Task agent](pi/baxi/agent.py) · [email agent](pi/baxi/mail_agent.py) |
| **Sarvam Prism** (Decisions API) | Checks every sentence of an email draft against what you really said | [`decide`](pi/baxi/sarvam_ai.py) |
| **Bulbul v4** (text to speech) | Speaks every reply, in a Soft or Deep voice | [`speak`](pi/baxi/sarvam_ai.py) |
| **Document AI** | Reads assignments, notices and photos | [`read_document`](pi/baxi/sarvam_ai.py) |
| **Token Factory** (embeddings) | Finds the right part of a long PDF | [`vectors`](pi/baxi/sarvam_ai.py) |
| **Dictate** | Tidies your spoken notes and removes the "um"s | [`dictate`](pi/baxi/sarvam_ai.py) |
| **Voice Agents** | Calls you about a task you're avoiding | [Voice agent](pi/baxi/voice_agent.py) · [how to turn it on](docs/VOICE_AGENT.md) |
| **Translate** | Carries 20 more languages both ways, and translated the words on every screen | [Interpreter](pi/baxi/interpreter.py) |

We also used **Sarvam Cowork** for research and to build the email agent, and **Content Studio** to dub our film into 11 Indian languages. Baxi's code doesn't call these two.

[Models, prices and spending limits](docs/SARVAM.md) · [All 23 languages, and how well each one works](docs/LANGUAGES.md)

## How it works

```mermaid
flowchart LR
  you(["<b>You</b><br/>talk, type or show a page"]) --> hear["<b>Hear and read</b><br/>Saaras v4, Dictate,<br/>Document AI"]
  hear --> think["<b>Understand</b><br/>Sarvam 105B"]
  think --> start["<b>Make a start</b><br/>Managed Agents"]
  start --> check["<b>Check it</b><br/>Baxi's own rules,<br/>Sarvam Prism"]
  check --> ask{"<b>Ask you</b><br/>Bulbul v4"}
  ask -- "yes" --> done["<b>Calendar</b><br/>and timer"]
  ask -- "later" --> small["<b>Smaller step</b>"]
  small --> ask
  style ask fill:#FFA63D,stroke:#111,color:#111
  style done fill:#2FA84F,stroke:#111,color:#fff
```

- **The agents can only suggest.** They have no function to book, send or delete anything.
- **A yes has to be yours.** It's matched with fixed words in the language you spoke. An AI's guess or a translation never counts as a yes.
- **One brain, two bodies.** The website and the desk robot run the same [assistant](pi/baxi/assistant.py).

| Part | Made with |
| --- | --- |
| Website | Python and Flask, plain HTML, CSS and JavaScript, on Vercel |
| Saved work | Supabase. Profiles, tasks and chats from the website are encrypted before they are stored |
| Desk robot | Raspberry Pi 5, 2.8 inch touchscreen, presence sensor, SQLite |
| Phone app | Expo and React Native, for Android |

[Architecture in detail](docs/ARCHITECTURE.md)

## Run it yourself

You need [Git](https://git-scm.com/downloads) and [Python 3.11 or newer](https://www.python.org/downloads/). Practice mode is free and needs no key or account.

### 1. Get the code

**Windows (PowerShell)**

```powershell
git clone https://github.com/afreenorbit/baxi
cd baxi
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-demo.txt
```

**Mac or Linux**

```bash
git clone https://github.com/afreenorbit/baxi
cd baxi
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-demo.txt
```

### 2. Start it in practice mode

**Windows (PowerShell)**

```powershell
.\.venv\Scripts\python website\server.py
```

**Mac or Linux**

```bash
.venv/bin/python website/server.py
```

Open **[localhost:7870](http://localhost:7870)** and press **Look around first**. Then type *Start a timer for two minutes*.

Practice mode uses simple English rules instead of AI, so its answers are basic. Press **Ctrl+C** in the terminal to stop. Everything is forgotten when it stops.

### 3. Use real Sarvam AI

1. Copy the settings file. Git ignores the copy, so your key stays on your computer.

   Windows: `Copy-Item .env.example .env` &nbsp; Mac or Linux: `cp .env.example .env`
2. Get a key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai) and paste it after `SARVAM_API_KEY=` in `.env`.
3. Start the server with real AI. This spends your Sarvam credits, up to ₹8 for each guest by default.

**Windows (PowerShell)**

```powershell
$env:BAXI_AI = "sarvam"
.\.venv\Scripts\python website\server.py
```

**Mac or Linux**

```bash
BAXI_AI=sarvam .venv/bin/python website/server.py
```

### 4. Go further

| I want to | Follow this |
| --- | --- |
| Put my own copy online, with Google sign-in and saved chats | [Website guide](website/README.md#put-your-own-online) |
| Try the desk robot's page and screen on a laptop, without a robot | [Simulate the robot](docs/SETUP_LAPTOP.md#try-it-without-a-robot) |
| Build the real robot | [Wire the screen](docs/WIRING_LCD.md), then [set up the Raspberry Pi](docs/SETUP_PI.md), then [connect the laptop](docs/SETUP_LAPTOP.md) |
| Try the Android app with sample chats | [App preview](phone_app/README.md#local-preview) |
| Turn on phone calls | [Voice agent guide](docs/VOICE_AGENT.md) |

### 5. Run the tests

They use stand-ins, so they need no key and spend nothing.

```powershell
.\.venv\Scripts\python -m pip install pytest -r pi\requirements.txt -r laptop\requirements.txt
.\.venv\Scripts\python -m pytest -q tests
node tests\test_silence.js
```

On Mac or Linux, use `.venv/bin/python` and `/` instead of `\`. The last line needs [Node.js](https://nodejs.org/).

### If something goes wrong

| You see | Try |
| --- | --- |
| `python` isn't found | Install Python 3.11 or newer. On Windows, tick **Add python.exe to PATH** |
| The install stops with "no matching distribution" | Check your Python version and your internet connection, then run the same line again |
| The page doesn't open | Keep the terminal open, and use `http://localhost:7870`, not `https` |
| Baxi can't hear you | Allow the microphone for the page, or type instead |
| "SARVAM_API_KEY is missing" | Save your key in `.env` in the main folder, then start the server again |

## The robot and the phone app

Baxi also lives on a desk. The robot sees when you sit down, brings up one task at a time and keeps private tasks for you alone.

| Tap YES, or say it | The working parts |
| --- | --- |
| ![A finger taps YES, then tired, and Baxi offers three easy minutes](docs/pictures/touchscreen.gif) | ![Presence sensor, touchscreen and Raspberry Pi 5 on a desk](docs/pictures/on_the_desk.jpg) |

The screen, touch, presence sensor and Raspberry Pi work today. The 3D-printed body is still being printed.

The **Android app** shows your conversations with the desk robot. Our testers have it now, and a public release is planned.

| Latest chat | All chats | Email draft | Profile |
| --- | --- | --- | --- |
| ![Latest robot conversation](docs/pictures/app/home.png) | ![Chats by day](docs/pictures/app/chats.png) | ![Review a draft before opening the email app](docs/pictures/app/draft.png) | ![Language and personal settings](docs/pictures/app/profile.png) |

These four screens show made-up chats. [Robot screens](docs/SCREENS.md) · [App guide](phone_app/README.md)

## What people told us

We shared the link and watched people use it. At our last count the website had **8 sign-ups, 93 guest sessions and 137 messages**, including some of our own tests. We also swapped projects with eight other builders.

| What we heard | What we changed |
| --- | --- |
| Baxi agreed to 10 litres of water a day | It now checks that a goal makes sense, and suggests a better one |
| A student couldn't find the start button on a phone | The start buttons are at the top, and **Talk**, **YES** and **NO** stay in sight |
| A setup link replaced Baxi in the same tab | Links to other websites open in a new tab |
| There was too much to fill in before starting | Signing in opens Baxi at once. The form waits in Profile |
| Pressing **Talk** every time was tiring | Baxi listens again after each answer, and you can interrupt it |
| It read "18:24" out as two numbers | It says "6:24 PM" |
| Someone wanted another voice | Profile has a **Soft** and a **Deep** voice. Malayalam, Odia and Punjabi have one voice |

In one live run, a single sentence became two tasks, and Baxi prepared a first page and six steps for the first. We haven't yet measured how often people finish what they start with Baxi. [What we tested, and how](docs/STATUS.md)

## Privacy and safety

- **Nothing is booked or sent without your yes.** On the website, you send every email yourself.
- **The website encrypts** your profile, tasks and chats before storing them. You can delete your account and everything in it from **Profile**.
- **The robot's face recognition** runs on the laptop, which sends the Raspberry Pi a name and never a picture. The website uses no face recognition.
- **No keys are in this repository.** They stay in `.env`, which Git ignores.

[Safety rules](docs/SAFETY.md) · [Privacy page](https://heybaxi.vercel.app/privacy)

## What isn't ready yet

- **Google Calendar:** new connections are paused until Google verifies the app. New accounts use a practice calendar.
- **Gmail:** Baxi can't send from your Gmail. It prepares the draft, and you copy it or open it in your email app.
- **Voices:** 12 of the languages borrow the nearest Bulbul voice, and Bodo, Manipuri and Santali work better typed than spoken.
- **The robot's body** is still printing, and the **Android app** isn't public.

## Folders and guides

| Folder | What's in it |
| --- | --- |
| [`website/`](website/) | The live website: sign-in, chats, profile, and one Baxi for each person |
| [`pi/`](pi/) | Baxi's brain, its Sarvam code and everything that runs on the robot |
| [`laptop/`](laptop/) | The talking page, and face recognition for the robot |
| [`phone_app/`](phone_app/) | The Android app |
| [`body/`](body/), [`face_training/`](face_training/) | The 3D-printed body, and the face recognition notes |
| [`docs/`](docs/), [`tests/`](tests/) | Guides, pictures and automatic tests |

| Guide | What it answers |
| --- | --- |
| [FEATURES](docs/FEATURES.md) | How does each feature behave, and where is its code? |
| [GALLERY](docs/GALLERY.md) · [VIDEOS](docs/VIDEOS.md) | What does it look like? What is real in the films? |
| [SARVAM](docs/SARVAM.md) · [LANGUAGES](docs/LANGUAGES.md) | Which models, at what price, in which languages? |
| [ARCHITECTURE](docs/ARCHITECTURE.md) · [API](docs/API.md) | How do the parts fit together? |
| [STATUS](docs/STATUS.md) | What is tested, and what isn't? |
| [AGENTS](AGENTS.md) | How do I continue the work? |

## Team

Made by [Afreen Hossain](https://github.com/afreenorbit), [Akshay](https://github.com/Im-Akii) and [Abhishek](https://github.com/abhishiv17).

<div align="center">

**What have you been putting off? [Tell Baxi](https://heybaxi.vercel.app/)**

</div>
