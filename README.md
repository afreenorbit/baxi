<div align="center">

# Baxi

### Every app reminds you. Baxi has already started.

A little robot for people who keep putting things off.<br>
Tell it once. It does the first bit, asks before anything goes in your calendar, and stays with you until it's done.

**[▶ Try it live](https://heybaxi.vercel.app/)** &nbsp;·&nbsp; **[Watch the demo](https://cdn.jsdelivr.net/gh/afreenorbit/baxi@d1b090d/docs/videos/baxi_demo.mp4)** &nbsp;·&nbsp; **[Run it yourself](#run-it-yourself)** &nbsp;·&nbsp; **[Sarvam products we used](#built-with-sarvam)**

![Baxi, a small white robot with a screen for a face, next to the word Later crossed out](docs/pictures/baxi.jpg)

</div>

| | |
| --- | --- |
| **Track** | **Stop Procrastinating**, [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon) |
| **Live link** | [heybaxi.vercel.app](https://heybaxi.vercel.app/). No login needed: press **Look around first** |
| **Demo video** | [2 minutes 12 seconds](https://cdn.jsdelivr.net/gh/afreenorbit/baxi@d1b090d/docs/videos/baxi_demo.mp4) |
| **Works on** | A website, a desk robot and an Android app |
| **Languages** | English and 22 Indian languages |

**On this page:** [Problem](#the-problem) · [Solution](#our-solution) · [Impact](#the-impact) · [Track](#our-track-stop-procrastinating) · [Try it](#try-it-in-two-minutes) · [Sarvam](#built-with-sarvam) · [How it works](#how-it-works) · [Set up the website, app or robot](#run-it-yourself) · [Privacy](#privacy-and-safety) · [What isn't ready](#what-isnt-ready-yet) · [Guides](#folders-and-guides)

## The problem

A reminder that says *study DSA* still leaves you staring at a blank page. Where do you begin? How much can you do before class? What if you're already tired?

Reminder apps tell you **when**. They don't help you **start**, and starting is the hard part. So you press "later", and later becomes next week.

## Our solution

Baxi does the first bit for you.

1. **You tell it what you're avoiding.** *"My DBMS assignment is due Friday and I keep avoiding it."*
2. **It makes a start.** A Sarvam agent looks things up, writes a first page, splits the rest into small steps and finds a free time.
3. **It asks first.** Nothing goes in your calendar until you say yes.
4. **It stays with you.** Baxi runs a timer, quizzes you on your own notes and moves you to the next step.
5. **If you put it off twice, it asks why.** Say *"I'm tired"* and it offers something you can do in three minutes.

![Baxi celebrates a yes, files the page under Started, then takes the next task out of Later](docs/pictures/web/baxi_show.gif)

It also:

- **drafts the email you're avoiding.** You check it and send it yourself.
- **clears your list for the year.** Say everything you put off, and it sorts the list with the quickest wins first.
- **takes your viva.** Show it a PDF, a Word file or a photo, and it asks you questions about it.
- **questions unsafe goals.** Ask for 10 litres of water a day and it suggests 2 to 3 litres before planning anything.
- **calls your phone** about a task, if you sign in and add your number.

[Every feature](docs/FEATURES.md) · [More pictures](docs/GALLERY.md)

### Baxi's body: designed, then 3D printed

| 1. The 3D model | 2. Printed | 3. With Baxi's screen |
| --- | --- | --- |
| ![The 3D model of Baxi, with a see-through head that shows the screen inside](docs/pictures/body_design.jpg) | ![Baxi's grey 3D-printed head and body on a desk](docs/pictures/body_front.jpg) | ![Baxi's Today list on the screen of the printed head](docs/pictures/body_printed.jpg) |

The body is printed, and the electronics go inside it next. The first two pictures are our 3D model and a photo of the print. In the third, a real Baxi screen was placed on the photo in editing.

## The impact

**Who it helps:** students with assignments and vivas, anyone avoiding an email or a form, and people who would rather talk in their own language than type in English.

| So far | |
| --- | --- |
| **8** | people signed up |
| **103** | guest sessions |
| **153** | messages sent to Baxi |
| **8** | other builders swapped projects with us and gave feedback |

These counts are from the live website and include some of our own tests. We haven't yet measured how often people finish what they start with Baxi.

**What people told us, and what we changed:**

| What we heard | What we changed |
| --- | --- |
| Baxi agreed to 10 litres of water a day | It now checks that a goal makes sense, and suggests a better one |
| A student couldn't find the start button on a phone | The start buttons are at the top, and **Talk**, **YES** and **NO** stay in sight |
| There was too much to fill in before starting | Signing in opens Baxi at once. The form waits in Profile |
| Pressing **Talk** every time was tiring | Baxi listens again after each answer, and you can interrupt it |
| It read "18:24" out as two numbers | It says "6:24 PM" |
| Someone wanted another voice | Profile has a **Soft** and a **Deep** voice. Malayalam, Odia and Punjabi have one voice |

## Our track: Stop Procrastinating

The track asks for an agent that gets everyday tasks done for you. This is how Baxi answers it:

| The track needs | What Baxi does |
| --- | --- |
| An agent that acts | It writes the first page or the email for you |
| Everyday tasks | Assignments, emails, forms, calls, studying and errands |
| Real help with putting things off | It notices the second "later", asks why, and makes the next step smaller |
| You stay in control | Agents can only suggest. Only your own yes books anything |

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

**Guest or Google sign-in?** Guests get a practice calendar and no phone calls, and their work stays saved in that browser until they delete it in Profile. Signing in with Google gives you your own Baxi on any device, with your name, voice, language and chats. [More things to say](docs/FEATURES.md#what-to-say) · [Guide on the website](https://heybaxi.vercel.app/guide)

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

![You talk, Saaras hears, Sarvam 105B understands, the Sarvam agent decides the next step, Bulbul asks, you say yes, and it goes to Google Calendar](docs/pictures/sarvam_flow.jpg)

The webcam is only for the desk robot. Between hearing you and asking you, the Sarvam agent does this:

![The Sarvam agent checks when you're free, searches the web, writes a first page, cuts the task into steps and picks times. Then Baxi asks](docs/pictures/agent.jpg)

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

Choose what you want to set up. You don't need all of it.

| I want | You need | Cost |
| --- | --- | --- |
| [The website](#2-the-website) | A computer | Free, no key |
| [The Android app](#3-the-android-app) | A computer with Node.js | Free, with sample chats |
| [The robot, without buying parts](#4-the-robot) | A computer | Free, no key |
| [The real robot](#build-the-real-robot) | The parts listed there | The price of the parts |

### 1. Get the code

You need [Git](https://git-scm.com/downloads) and [Python 3.11 or newer](https://www.python.org/downloads/). Do this once. Everything below starts from the `baxi` folder it makes.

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

### 2. The website

**Start it in practice mode.** It's free and needs no key or account.

Windows:

```powershell
.\.venv\Scripts\python website\server.py
```

Mac or Linux:

```bash
.venv/bin/python website/server.py
```

Open **[localhost:7870](http://localhost:7870)** and press **Look around first**. Then type *Start a timer for two minutes*. You should see a countdown on Baxi's face.

Practice mode uses simple English rules instead of AI, so its answers are basic. Press **Ctrl+C** in the terminal to stop. Everything is forgotten when it stops.

**Use real Sarvam AI.**

1. Copy the settings file. Git ignores the copy, so your key stays on your computer.

   Windows: `Copy-Item .env.example .env` &nbsp; Mac or Linux: `cp .env.example .env`
2. Get a key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai) and paste it after `SARVAM_API_KEY=` in `.env`.
3. Start the server with real AI. This spends your Sarvam credits, up to ₹8 for each guest by default.

Windows:

```powershell
$env:BAXI_AI = "sarvam"
.\.venv\Scripts\python website\server.py
```

Mac or Linux:

```bash
BAXI_AI=sarvam .venv/bin/python website/server.py
```

**Put your own copy online,** with Google sign-in and saved chats: follow the [website guide](website/README.md#put-your-own-online). It uses Supabase, Google Cloud and Vercel.

### 3. The Android app

The app shows your conversations with the desk robot, the emails Baxi drafted and your profile. You also need [Node.js](https://nodejs.org/).

**See it in your browser, with sample chats.** Open two terminals in the `baxi` folder.

First terminal, the sample data:

```powershell
cd phone_app
npm ci
node tests/fake_supabase.mjs
```

Second terminal, the app:

```powershell
cd phone_app
$env:EXPO_PUBLIC_TEST_URL = "http://127.0.0.1:54999"
npx expo start --web --localhost
```

On Mac or Linux, write the middle line as `export EXPO_PUBLIC_TEST_URL=http://127.0.0.1:54999`.

Open **[localhost:8081](http://localhost:8081)**. Sign in as `akshay@example.com` with the sample password at the top of [this file](phone_app/tests/fake_supabase.mjs), then open **Chats**.

**Put it on your own phone.** You need free [Supabase](https://supabase.com) and [Expo](https://expo.dev) accounts, and a robot for it to show chats from. [The app guide](phone_app/README.md#setting-it-up) has every step: make the database, add the logins, build the app and connect the robot.

### 4. The robot

#### Try it without buying parts

This runs the whole robot on your computer, screen included.

```powershell
.\.venv\Scripts\python -m pip install -r pi\requirements.txt -r laptop\requirements.txt
.\.venv\Scripts\python run_on_laptop.py
```

On Mac or Linux, use `.venv/bin/python` and `/` instead of `\`. It opens **[localhost:8765](http://localhost:8765)**. To change who is sitting there, type a name such as `Akshay`, or `nobody`, in the terminal and press Enter.

For real Sarvam AI, put your key in `.env` as above and add `--real`. It stops after about ₹5.

#### Build the real robot

| Part | What it's for |
| --- | --- |
| Raspberry Pi 5 with Raspberry Pi OS | Runs Baxi |
| 2.8 inch SPI touchscreen, 240x320, ILI9341 | Baxi's face, and the YES and NO buttons |
| HC-SR501 movement sensor | Knows when you sit down |
| Female-to-female jumper wires | Connect the screen and sensor |
| A laptop with a webcam, microphone and speaker, on the same Wi-Fi | Recognises you, hears you and speaks |
| 3D-printed body (optional) | Holds it all together. The files for [the body we printed](#baxis-body-designed-then-3d-printed) aren't here yet. [`body/`](body/PRINT_GUIDE.md) has an earlier, smaller design |

> **Read this before you buy parts.** The real robot only talks to a face it knows, so it needs a face model trained on your own photos. Our model and training notebook show our faces, so they aren't in this repository. [`face_id.py`](laptop/face_id.py) lists the three model files it expects in `laptop/face_models/`, and your name goes in `~/baxi2/people.json` on the Pi. Without a model, use the version above, which needs no camera.

1. **Set up the Pi.** Use the username `baxi` and the hostname `baxi`, so the commands below work as they are. Turn on SSH.
2. **Wire the screen and the sensor** with the power off. Follow the [wiring table](docs/WIRING_LCD.md) and the [sensor pins](docs/HARDWARE.md).
3. **Copy the code to the Pi,** from the `baxi` folder on your laptop:

   ```powershell
   scp -r pi baxi@baxi.local:/home/baxi/baxi2
   ```
4. **Install and start it,** on the Pi:

   ```bash
   bash ~/baxi2/setup_pi.sh
   bash ~/baxi2/start_pi.sh
   ```

   You should see `Baxi is ready` in the terminal, and eyes on the screen.
5. **Connect the laptop,** in PowerShell. The first line gives it the same secret key as the Pi:

   ```powershell
   scp baxi@baxi.local:.config/baxi/key.txt laptop\key.txt
   .\.venv\Scripts\python -m pip install -r laptop\requirements.txt
   .\.venv\Scripts\python laptop\talk_app.py --face
   ```
6. **Turn on real Sarvam AI,** once everything works. Run `nano ~/.config/baxi/baxi2.env` on the Pi, fill in `SARVAM_API_KEY=`, set `BAXI_AI=sarvam` and start Baxi again.

Full guides, with fixes for common problems: [Raspberry Pi](docs/SETUP_PI.md) · [Laptop](docs/SETUP_LAPTOP.md) · [Screen and touch](docs/WIRING_LCD.md) · [Google Calendar](docs/GOOGLE_CALENDAR.md)

### 5. Phone calls (optional)

Calls use Sarvam Voice Agents. They work from the website and the robot, and need a Voice Agent in your own Sarvam account. For calls to a real phone, you also rent a number there. [Voice agent guide](docs/VOICE_AGENT.md)

### 6. Run the tests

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
| The app says it can't sign in | Keep the sample data terminal open, and set `EXPO_PUBLIC_TEST_URL` before starting the app |
| "can't reach Baxi" on the laptop | Put the laptop and the Pi on the same Wi-Fi, and check that `start_pi.sh` is still running |
| The robot says "I can't tell who's talking" | It doesn't know your face yet. See the note under [Build the real robot](#build-the-real-robot) |

## The robot and the app in pictures

| Tap YES, or say it | The working parts |
| --- | --- |
| ![A finger taps YES, then tired, and Baxi offers three easy minutes](docs/pictures/touchscreen.gif) | ![Presence sensor, touchscreen and Raspberry Pi 5 on a desk](docs/pictures/on_the_desk.jpg) |

The screen, touch, movement sensor and Raspberry Pi work today. [See the printed body](#baxis-body-designed-then-3d-printed).

| Latest chat | All chats | Email draft | Profile |
| --- | --- | --- | --- |
| ![Latest robot conversation](docs/pictures/app/home.png) | ![Chats by day](docs/pictures/app/chats.png) | ![Review a draft before opening the email app](docs/pictures/app/draft.png) | ![Language and personal settings](docs/pictures/app/profile.png) |

These four app screens show made-up chats. [Robot screens](docs/SCREENS.md) · [App guide](phone_app/README.md) · [What we tested, and how](docs/STATUS.md)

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
- **The robot's body** is printed, but the electronics aren't inside it yet.
- **The Android app** isn't public. Our testers have it, and a public release is planned.
- **Face recognition** only knows the three of us. There's no ready-made way to add your own face yet.

## Folders and guides

| Folder | What's in it |
| --- | --- |
| [`website/`](website/) | The live website: sign-in, chats, profile, and one Baxi for each person |
| [`pi/`](pi/) | Baxi's brain, its Sarvam code and everything that runs on the robot |
| [`laptop/`](laptop/) | The talking page, and face recognition for the robot |
| [`phone_app/`](phone_app/) | The Android app |
| [`body/`](body/), [`face_training/`](face_training/) | An earlier design of the 3D-printed body, and a face recognition test |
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
