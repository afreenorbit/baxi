![Baxi, the robot on your desk. "Later" is crossed out](docs/pictures/baxi.jpg)

# Baxi: every app reminds you, Baxi has already started

Baxi is a small desk robot for people who keep putting things off. You tell it a task once, in
English or any of 10 Indian languages. It does the first bit by itself, waits until you sit down, and finishes
it with you.

**[Watch the touchscreen video](https://x.com/afreenorbit/status/2136842137887220081)** ·
[Try it on your laptop](#try-it-now-without-the-robot) · [How it works](#how-it-works) · [Sarvam in Baxi](#made-with-sarvam-ai) · [Set up the robot](#set-up-the-real-thing)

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

## What it does

1. **You dump a task on it.** "I have to email my professor about the internship, I keep avoiding it."
2. **It starts without you.** A Sarvam agent checks when you're free, looks up sources, writes the first page, splits the rest into
   small steps and picks times. Baxi asks, you say yes, and it's in your calendar.
3. **It catches you at the right moment.** You sit down, it recognises you and asks how you are. Only once you have settled in does it gently bring up one task.
4. **You finish it together.** Change an email by talking. It is sent only after a clear yes.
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
| **Saaras v4** | Hears you in English, Hindi and Kannada |
| **Sarvam 105B** | Understands what you mean, and plans |
| **Managed Agents** | Starts the work by itself: searches, writes, splits it into steps, picks free times |
| **Document AI** | Reads assignments, notices and forms |
| **Bulbul v4** | Speaks, and always asks before anything is booked or sent |
| **Voice Agents** | Calls you about a task you avoid, on the page or on your own phone |
| **Dictate** | "Take a note": talk freely, and it keeps the tidy version, without the "um"s |
| **Sarvam Prism** | Checks each sentence of an email against what you really said, before you hear it |
| **Token Factory** (EmbeddingGemma 2) | Finds the right part of a long PDF when you ask about it |
| **105B Conversations** | Friendly talk |
| **Translate** | Carries eight more languages both ways between you and Baxi |

The page shows each of them working, live. More in [docs/SARVAM.md](docs/SARVAM.md).

## Languages

Choose one at the top of the page, then talk or type.

| How | Languages |
| --- | --- |
| Baxi's own sentences and rules | English, हिंदी, ಕನ್ನಡ |
| Through Sarvam Translate, with a Bulbul voice for each | বাংলা, ગુજરાતી, മലയാളം, मराठी, ଓଡ଼ିଆ, ਪੰਜਾਬੀ, தமிழ், తెలుగు |

A yes is matched with fixed words in the language you really spoke. A translation never counts as a yes. In the eight translated
languages, the robot's small screen, task names and first pages stay in English.

## The phone app

Sign in and see every talk you've had with Baxi, and tell it about yourself. Each person sees only their own.

![Sign in, chats, one chat and the profile, with made-up chats](phone_app/screens.png)

## The body

The screen and the Raspberry Pi work today. The 3D-printed body is still printing: [body/PRINT_GUIDE.md](body/PRINT_GUIDE.md).

![Baxi's body as a 3D model, with the LCD screen and Raspberry Pi inside](docs/pictures/body.jpg)

## Try it now, without the robot

In PowerShell, inside this folder:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\pip install -r pi\requirements.txt -r laptop\requirements.txt
```

```powershell
.\.venv\Scripts\python run_on_laptop.py
```

That is free practice mode, with simple English rules and basic drafts. For the real thing, copy `.env.example` to `.env`
in this folder, put your Sarvam key in it, then:

```powershell
.\.venv\Scripts\python run_on_laptop.py --real
```

It spends Sarvam credits, up to about ₹5 (`--rupees` changes that). Emails are never really sent from here.
To see the screens change, type one of these in the same window and press Enter: a name such as `Akshay`, `nobody`, `doing fun 60`,
or `day 2030-01-07 09:00` to jump ahead.

To check every Sarvam product and language (about ₹5): `.\.venv\Scripts\python check_sarvam.py`

## Put it online for anyone to try

`public_demo.py` gives every visitor a Baxi of their own, with a pretend calendar, no real emails, no calls and a spending limit:
[docs/PUBLIC_DEMO.md](docs/PUBLIC_DEMO.md)

## Set up the real thing

1. [docs/SETUP_PI.md](docs/SETUP_PI.md)
2. [docs/SETUP_LAPTOP.md](docs/SETUP_LAPTOP.md)

## Folders

| Folder | What's in it |
| --- | --- |
| `pi/` | Everything that runs on the robot. Copy this folder to the Pi |
| `laptop/` | Face recognition, and the page with the microphone and speaker |
| `phone_app/` | The Android app: your own chats with Baxi and your profile, behind your own login. [How to set it up](phone_app/README.md) |
| `face_training/` | Photos, the training notebook and a program to test recognition |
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
| [docs/PUBLIC_DEMO.md](docs/PUBLIC_DEMO.md) | The web page anyone can open |
| [docs/GOOGLE_CALENDAR.md](docs/GOOGLE_CALENDAR.md) | Connecting a calendar |
| [docs/SAFETY.md](docs/SAFETY.md) | Rules about sending, privacy and secrets |
