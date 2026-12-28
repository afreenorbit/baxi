# Baxi · Stop putting it off

**[Try Baxi in your browser](https://heybaxi.vercel.app/) · [Watch the 90-second film](docs/videos/baxi_90s.mp4) · [See the screenshots](docs/GALLERY.md) · [Set it up](#setup)**

Tell Baxi what you keep putting off. It can draft the email, open a study session with a first page, or turn a year's worth of unfinished plans into a short list. You can start on the website without a kit or an account.

**Sarvam AI** handles speech, translation, documents and planning. **Supabase** saves your website workspace and delivers the desk robot’s conversations to the Android companion.

## Contents

| Explore | Go straight to |
| --- | --- |
| The project | [Problem and solution](#problem-and-solution) · [New Year resolution](#new-year-resolution) · [Thinks before it plans](#it-thinks-before-it-plans) · [Impact](#impact) · [What people told us](#what-people-told-us) |
| Try Baxi | [Website](#use-it-now-on-the-website) · [Android app](#the-phone-app) · [Desk robot](#tap-it-or-just-say-it) · [What to say](#what-to-say) |
| Videos | [90 seconds and 15 seconds](#videos) · [What runs each scene](#what-you-see-and-what-runs-it) · [Dubbed into 11 languages](#one-film-twelve-languages) |
| Screen tours | [Website routes](docs/GALLERY.md#website-routes) · [Mobile website](docs/GALLERY.md#website-on-a-phone) · [Android screens](phone_app/README.md#screen-tour) |
| Under the hood | [Sarvam AI and Cowork](#made-with-sarvam-ai) · [Supabase](#supabase) · [Architecture](#how-it-works) · [Privacy](#privacy-and-approvals) · [Languages](#languages) |
| Setup | [Website and server](#website-and-server) · [Android preview and installation](#android-preview-and-installation) · [Laptop](#run-it-on-your-own-computer) · [Robot](#build-the-robot) · [Tests](#tests) |
| Reference | [Features](#what-it-does) · [Screens](#the-screens) · [Settings](#all-the-settings) · [Folders](#folders) · [Guides](#read-more) |

![Baxi on the desk with the word Later crossed out](docs/pictures/baxi.jpg)

## Problem and solution

A reminder that says *study DSA* still leaves you staring at a blank page. Where do you begin? How much can you do before class? What if you are already tired?

Baxi tackles that first decision. A Sarvam agent can prepare a first page and split the work into steps. If you put a task off twice, Baxi asks why. Say **I'm tired** and it can offer a step of three minutes or less. At the desk, the robot can wait for you to return before bringing the task back.

| Where | What you can do | What you need |
| --- | --- | --- |
| [Website](https://heybaxi.vercel.app/) | Talk, type, upload notes, make a plan and review drafts | A browser. Guest access is available now. |
| Desk robot | Resume work at your desk, use touch controls and keep personal tasks private | Raspberry Pi 5, 2.8 inch LCD touchscreen, HC-SR501 presence sensor and a laptop for face recognition |
| Android companion | Read conversations from your robot and update your profile | A configured robot account and an Android build. Public release is planned. |

## New Year resolution

<a id="dont-carry-it-into-2027"></a>

**Don’t carry it into 2027.** Stop Procrastinating is our [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon) track. Our resolution is simple. Finish something we kept postponing in 2026 before it follows us into 2027.

Open the [website](https://heybaxi.vercel.app/), choose **Look around first** and press **Clear my 2026 list**. Try this sentence from our guest demo.

> I kept skipping DSA and not learning chess.

| What Baxi heard | What appeared on the list |
| --- | --- |
| ![Typing the two avoided activities](docs/pictures/web/typed.png) | ![Practice DSA and Learn chess, both still open](docs/pictures/web/list.png) |

Baxi turned *skipping DSA* into **Practice DSA**. It treated chess as a second goal. If you only say *applying*, Baxi asks what you are applying for. Say *skip* to leave that item out.

For a mixed list, Baxi offers emails first because it can draft them immediately, then quick errands, then longer work. Mark one item done to move on. You can return to the unfinished list later.

## It thinks before it plans

Tell Baxi you want to drink 10 litres of water every day and it won't just find you a free half hour. It says why that is too much, suggests 2 to 3 litres through the day, and saves nothing until you say yes.

| It questions the goal | It plans the better one after a yes |
| --- | --- |
| ![In Hindi, Baxi says 10 litres of water a day is too much for the body and suggests 2 to 3 litres](docs/pictures/web/goal_asks.jpg) | ![After a yes, Baxi says it is starting on 2 to 3 litres of water](docs/pictures/web/goal_yes.jpg) |

These are from the live website, in Hindi, with real Sarvam. **Sarvam 105B** does the check. A habit that lasts all day, like drinking water, gets small steps and no calendar slot. Ordinary tasks go straight through. It isn't perfect: a harmless but oversized goal, such as ten books by tonight, can still slip past. [The check](pi/baxi/brain.py) · [Its tests](tests/test_sense.py)

## Impact

In the guest demo, one sentence became **two tasks**. For the first, data structures and algorithms (DSA), the agent prepared **a first page and six steps**. Baxi offered two study times and waited for a decision. The demo stopped before any booking.

![Baxi offers two study sessions after preparing the DSA task](docs/pictures/web/chat.png)

| What we tried | What happened |
| --- | --- |
| Resume a task after a server restart | In a separate English guest run, preparation took about 10 seconds and cost an estimated ₹0.21. The task survived the restart. |
| Work from a PDF at the desk | In one hands-free session, the Pi asked three oral exam questions and heard all three replies. |
| Review work away from the desk | A real Android phone showed one person's robot chats through Supabase. |

These are individual runs. We have yet to measure how often people start or finish avoided tasks with Baxi. [Test conditions, language limitations and open questions](docs/STATUS.md)

## What people told us

We shared the link and watched people use it. At our last count the website had **8 sign-ups, 93 guest sessions and 137 messages**, including some of our own tests. We also swapped projects with eight other builders: we tried theirs, and they tried Baxi.

| What happened | What we changed |
| --- | --- |
| Someone asked for 10 litres of water a day and Baxi offered to book 30 minutes for it. They told us to add some intelligence before accepting a task. | Baxi now [checks that a goal makes sense](#it-thinks-before-it-plans) and suggests a better one first. |
| A student with a lab exam the next day couldn't find the start button on a phone. It was below Baxi. | The start buttons are now at the top, and Talk, YES and NO [stay in sight on phones](#on-a-phone). |
| Someone on X opened a setup guide and lost their place, because it replaced Baxi in the same tab. | Links to other websites open in a new tab. |
| A builder felt that a new user has to fill in a lot before starting. | Signing in opens Baxi at once. The name, language, voice and phone number wait on the Profile page. |
| Another wanted to keep talking without pressing Talk each time, and to interrupt. | After you press Talk, Baxi listens again each time it has answered. Press Talk while it speaks to interrupt. Say nothing for ten seconds and the microphone closes. |
| The same person heard "18 : 24" read out as two numbers. | Baxi now says "6:24 PM". |
| One liked Baxi but wanted another voice. | Profile has a **Soft** and a **Deep** voice. Malayalam, Odia and Punjabi have one voice. |

## Use it now, on the website

[Open the website](https://heybaxi.vercel.app/) · [Read the guide](https://heybaxi.vercel.app/guide) · [View every screen in the walkthrough](docs/GALLERY.md)

| Home | Baxi's desk |
| --- | --- |
| ![The website offers Google sign-in and guest access](docs/pictures/web/home.png) | ![Guest view with two example sentences, Talk, typing, the year-end list and document upload](docs/pictures/web/desk.png) |

The first page shows the idea before you sign in. Baxi takes a task out of **Later**, starts it and asks first. This part is only a show, so nothing is booked.

![Baxi celebrates a yes, files the page under Started, then takes the next task out of Later](docs/pictures/web/baxi_show.gif)

1. Choose **Look around first** for a one-day guest session. Returning guests can choose **Continue as guest** or **Sign in with Google**. Guest work stays separate from your Google account.
2. For a personal workspace, sign in with Google. Set your name, language, colour, reminders and session length. Choose **Start with Baxi**.
3. Press **Talk** or type. New here? Tap one of the two example sentences, and Baxi starts on it. Or try *Start a timer for two minutes*. Use **Show Baxi a page** for a PDF, Word file or photo up to 4 MB. Ask *Take my viva* for an oral quiz.
4. Open **Chats** to revisit a conversation, **Profile** to change settings, or **Home** to return to the landing page. Keep the Baxi page open during timers and scheduled calls.

Here's how a study session looks in local practice mode. Upload an assignment, answer a question about it, then start a timer. **This week** shows the water and mood entries you logged.

| Choose a study tool | Get feedback on an answer |
| --- | --- |
| ![An uploaded assignment with Take my viva and Sum it up](docs/pictures/web/document.png) | ![Practice feedback and a follow-up question about the assignment](docs/pictures/web/feedback.png) |
| **Start a timer** | **Review the week** |
| ![Ten-minute timer on the robot face](docs/pictures/web/timer.png) | ![Weekly water, breaks, mood and notes](docs/pictures/web/week.png) |

### On a phone

The start buttons come first. **Talk**, the text box, **YES** and **NO** stay just above the menu while you scroll.

| Start | Baxi's desk | A question |
| --- | --- | --- |
| ![The start buttons above Baxi on a phone](docs/pictures/web/mobile-home.png) | ![Talk and two example sentences on a phone](docs/pictures/web/mobile-desk.png) | ![Baxi questions 10 litres of water a day, with YES and NO in sight](docs/pictures/web/mobile-asks.png) |

These phone pictures are from the free practice mode.

[Follow a list to completion](docs/GALLERY.md#finishing-the-list) · [More phone screens](docs/GALLERY.md#website-on-a-phone)

**Share it.** Send someone [heybaxi.vercel.app](https://heybaxi.vercel.app/) and this picture is set to appear with the link.

![The picture for shared links: Baxi holds a DBMS assignment and asks to add it to the calendar](website/ui/pictures/card.jpg)

**Calendar access.** New Google Calendar connections are paused pending Google verification. New users get a demo calendar. Existing connections can still be disconnected in Profile. Google sign-in is separate.

**Gmail.** Profile shows a greyed-out **Connect my Gmail** button marked *Coming soon*. It is not built yet. The plan is one Google permission, to send only. Baxi would send after your yes and could not read your inbox.

**Email and calls.** The website prepares a draft. You choose **Copy** or **Open in my email app** and send it yourself. Phone calls require a signed-in account and a confirmed Indian mobile number. Guests cannot place calls. [Service limits](website/README.md#limits) · [Privacy](https://heybaxi.vercel.app/privacy)

## The phone app

The Android companion brings conversations from the **desk robot** to your phone. Open **Baxi** for the latest exchange, **Chats** for earlier conversations and **Profile** to change language or chat saving.

| Baxi | Chats | Email draft | Profile |
| --- | --- | --- | --- |
| ![Latest robot conversation](docs/pictures/app/home.png) | ![Chats by day](docs/pictures/app/chats.png) | ![Review a draft before opening the email app](docs/pictures/app/draft.png) | ![Language and personal settings](docs/pictures/app/profile.png) |

These screens use fictional conversations in the Expo web preview. [See all 12 screens](phone_app/README.md#screen-tour), including [Hindi and Kannada sign-in](phone_app/README.md#sign-in-and-language) and [chat privacy settings](phone_app/README.md#profile).

The app is available to our testers. A public release is planned. Website accounts and Android logins are separate. [Try sample conversations locally](phone_app/README.md#local-preview) or [set up an installed build](phone_app/README.md#using-an-installed-build).

## Tap it, or just say it

This is the real screen, filmed on a desk. A tap says yes. A tap on "tired" turns "later" into three easy minutes.

![A finger taps YES, then "tired", and Baxi offers three easy minutes](docs/pictures/touchscreen.gif)

| | |
| --- | --- |
| ![Presence sensor, LCD touchscreen and Raspberry Pi 5 on a desk](docs/pictures/on_the_desk.jpg) | ![Baxi corrects a wrong number to six](docs/pictures/viva.jpg) |
| **Real parts on a desk.** A Raspberry Pi 5, an LCD touchscreen and an HC-SR501 presence sensor. | **It takes your viva.** Three questions from your own PDF. It catches a wrong answer and tells you the right one. |
| ![The LCD asks: Add Robotics meeting, today at 1 PM? YES or NO](docs/pictures/asks_first.jpg) | ![Baxi is calling you, on a phone](docs/pictures/call.jpg) |
| **It asks first.** Nothing goes into your Google Calendar without your yes. | **It calls your real phone.** It tells you your day and sends you back to work. |

The pictures come from our videos, which are cut shorter. The phone with Baxi's eyes is drawn; the call was real.

## What it does

1. **You dump a task on it.** "I have to email my professor about the internship, I keep avoiding it."
2. **It starts without you.** A Sarvam agent checks when you're free, looks up sources, writes the first page, splits the rest into
   small steps and picks times. Baxi asks, you say yes, and it's in your calendar.
3. **It catches you at the right moment.** You sit down, it recognises you and asks how you are. Only once you have settled in does it gently bring up one task.
4. **You finish it together.** For an email, a second Sarvam agent finds the right office on the web and writes a draft. Change it by talking.
   The website leaves sending to you. A mail-enabled robot requires your explicit confirmation.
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

## Made with Sarvam AI

We used **Sarvam Cowork** for research and to build Baxi's [email agent](pi/baxi/mail_agent.py), and **Content Studio** to dub our film. At runtime, [Managed Agents](pi/baxi/agent.py) prepare work and Baxi checks the results before offering them to the person.

| Sarvam product | What it does in Baxi | Where you meet it | Code |
| --- | --- | --- | --- |
| **Saaras v4** | Hears you, in all 23 languages | Press **Talk**, or speak to the robot | [`transcribe`](pi/baxi/sarvam_ai.py) |
| **Sarvam 105B** | Understands what you mean, checks that a goal makes sense, plans, and answers questions about your pages | "10 litres of water a day" gets a safer plan before anything is booked, the list it makes from one sentence, the plan for your day, a viva | [`choose`, `ask`, `write`](pi/baxi/sarvam_ai.py) · [brain](pi/baxi/brain.py) |
| **105B Conversations** | Friendly talk | Chatting with Baxi | [`chat`](pi/baxi/sarvam_ai.py) |
| **Managed Agents** | Two agents. One starts the work: searches, writes, splits it into steps, picks free times. One writes the emails you avoid | The first page, the small steps and the draft under **Your tasks** | [Task agent](pi/baxi/agent.py) · [email agent](pi/baxi/mail_agent.py) |
| **Sarvam Prism** | Checks each sentence of an email against what you really said, before you hear it | Before every draft is read out | [`decide`](pi/baxi/sarvam_ai.py) |
| **Bulbul v4** | Speaks, and always asks before anything is booked or sent | Every spoken reply | [`speak`](pi/baxi/sarvam_ai.py) |
| **Document AI** | Reads assignments, notices and forms | **Show Baxi a page** | [`read_document`](pi/baxi/sarvam_ai.py) |
| **Token Factory** (EmbeddingGemma 2) | Finds the right part of a long PDF when you ask about it | Questions about a long document | [`vectors`](pi/baxi/sarvam_ai.py) |
| **Dictate** | Keeps the tidy version of what you say, without the "um"s | "Take a note" | [`dictate`](pi/baxi/sarvam_ai.py) |
| **Voice Agents** | Calls you about a task you avoid, on the page or on your own phone | "Call my phone in 5 minutes" | [Voice agent](pi/baxi/voice_agent.py) · [guide](docs/VOICE_AGENT.md) |
| **Translate** | Carries twenty more languages both ways between you and Baxi, and put the words on every screen into them | "Speak in Tamil" | [Interpreter](pi/baxi/interpreter.py) |
| **Cowork** | Helped us research, and build the email agent | While building Baxi | [Email agent](pi/baxi/mail_agent.py) |
| **Content Studio** | Dubbed our short film into 11 Indian languages, in Baxi's own voice | [The dubbed films](#one-film-twelve-languages) | Used in the browser for our films. Baxi's code does not call it |

The **Sarvam at work** panel shows activity during a request. More in [docs/SARVAM.md](docs/SARVAM.md).

### What to say

| To | Say, in your own language |
| --- | --- |
| Hand over a task | "My DBMS assignment is due Friday, I keep avoiding it" |
| Hear your day | "What's on my calendar today?" |
| Add an event | "Add project review tomorrow at 5 pm", then "yes" |
| Start | "Let's start", or "start a timer for 10 minutes" |
| Don't carry it into 2027 | "Clear my 2026 list", then "email my professor, renew my passport and book the dentist" |
| Write an email | "I keep avoiding that email to the passport office" |
| Change the draft | "Make it shorter", "more polite", or "mention that I'm free on Friday". A shorter email keeps its times and numbers |
| Set a big goal | "I want to drink 10 litres of water every day". Baxi suggests a safer one first |
| Wake the robot | "Hello", or "Baxi, who won the final?" in the language you chose |
| Put it off | "Later", "I'm tired", "it's too big" |
| Get a call | "Call my phone in 5 minutes" |
| Study | Show it a PDF, then "take my viva" |
| Keep notes | "Take a note", then talk freely |
| Change language | "Speak in Tamil" |

The robot listens for its name in all 23 languages. So far that has automatic tests with typed words, not real voices in every language.

## Supabase

Sarvam helps Baxi understand the request and prepare work. Supabase keeps the hosted workspace available between visits and carries conversations from the physical robot to the phone. These two paths use separate tables and identities.

| Path | How it works | Source |
| --- | --- | --- |
| Website | Google sign-in or a temporary guest session identifies the visitor. The server encrypts profiles, saved state and chats before storage. A lock and version check keep server copies from overwriting each other. | [Web storage](website/cloud.py) · [Website SQL](website/setup.sql) |
| Robot to Android | The Pi queues messages in SQLite until Supabase acknowledges them. The robot login can write chats and read profiles. Row-level security limits each person's access to their own conversations. | [Pi sync](pi/baxi/phone_app.py) · [App SQL](phone_app/supabase/setup.sql) |
| Local practice | A clean checkout can use temporary local storage. The Android preview can run a local PostgreSQL stand-in with fictional chats. | [Website server](website/server.py) · [App test database](phone_app/tests/fake_supabase.mjs) |

## Privacy and approvals

- On the robot, private tasks are shown and spoken only to the recognised owner alone. The laptop sends names to the Pi. Our current face model recognises Afreen, Abhishek and Akshay. The website uses no face recognition.
- The agents can research and suggest. Baxi checks confirmation words in the person's original language. An AI translation cannot supply a yes.
- On a robot configured for mail, the person enters the address on the laptop and reviews the exact draft. A single send attempt is claimed in the database. After a lost connection, check Sent before taking any further action.

[Safety rules](docs/SAFETY.md) · [How the assistant handles decisions](pi/baxi/assistant.py)

## How it works

![You talk, Saaras hears, Sarvam 105B understands, the Sarvam agent decides, Bulbul asks, you say yes, and it goes to Google Calendar](docs/pictures/sarvam_flow.jpg)

### The parts

The diagram shows the physical robot. The [hosted server](website/one_baxi.py) runs the same assistant for each visitor and saves the session to Supabase.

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

## Languages

Baxi supports **23 language choices**: English and 22 Indian ones. Say "speak in Tamil", start talking in another language, or pick one on
the website, the laptop page or in the phone app. Its voice, the robot's screen, the pages and the app all change.

Voice quality varies, especially in the twelve languages that borrow another voice. The table describes configured capabilities. [See what was tested](docs/STATUS.md#tested-with-real-sarvam).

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

## Videos

| The whole of Baxi, 90 seconds | The short one, 15 seconds |
| --- | --- |
| [![Baxi and its web address, from the 90-second film](docs/pictures/poster_90s.jpg)](docs/videos/baxi_90s.mp4) | [![Baxi saying hi, from the 15-second film](docs/pictures/poster_15s.jpg)](docs/videos/baxi_15s.mp4) |
| [Watch it](docs/videos/baxi_90s.mp4) | [Watch it](docs/videos/baxi_15s.mp4) |

### What you see, and what runs it

![Nine moments from the film: talking, the email, the check, sending it, notes, timers and calls, the Android app, 23 languages and the dubs](docs/pictures/film_scenes.jpg)

| Time | What happens | What runs it |
| --- | --- | --- |
| 0:06 | The website opens. No robot needed | [Website](website/README.md) |
| 0:12 | "I keep avoiding an email to my professor..." | Saaras v4 |
| 0:18 | One sentence becomes a **Don't carry it into 2027** list | Sarvam 105B |
| 0:22 | The email is already written | Managed Agents |
| 0:26 | It is checked against the person's own words | Sarvam Prism |
| 0:30 | The email is sent from Gmail, and it arrives | The person's own email app. Baxi never sends it on the website |
| 0:37 | A first page and small steps for a bigger task, then a question before booking | Managed Agents |
| 0:45 | Baxi reads the notes, asks viva questions and corrects a wrong answer | Document AI, Sarvam 105B |
| 0:54 | A tidy note, a timer and a phone call | Dictate, Voice Agents |
| 1:00 | The robot's chats on a phone | [Android app](phone_app/README.md), Supabase |
| 1:05 | The real screen on a desk | Raspberry Pi 5 |
| 1:10 | 23 languages | Saaras v4, Bulbul v4, Translate |
| 1:15 | The short film, dubbed | Content Studio |
| 1:21 | Every Sarvam product and its job, with Token Factory and Cowork | |

Bulbul v4 speaks all of Baxi's lines.

### One film, twelve languages

We made the 15-second film in English and dubbed it into 11 Indian languages with **Sarvam Content Studio**, keeping Baxi's voice.

[English](docs/videos/baxi_15s.mp4) · [हिंदी Hindi](docs/videos/dubbed/hindi.mp4) · [தமிழ் Tamil](docs/videos/dubbed/tamil.mp4) · [తెలుగు Telugu](docs/videos/dubbed/telugu.mp4) · [ಕನ್ನಡ Kannada](docs/videos/dubbed/kannada.mp4) · [മലയാളം Malayalam](docs/videos/dubbed/malayalam.mp4) · [मराठी Marathi](docs/videos/dubbed/marathi.mp4) · [বাংলা Bengali](docs/videos/dubbed/bengali.mp4) · [ગુજરાતી Gujarati](docs/videos/dubbed/gujarati.mp4) · [ଓଡ଼ିଆ Odia](docs/videos/dubbed/odia.mp4) · [ਪੰਜਾਬੀ Punjabi](docs/videos/dubbed/punjabi.mp4) · [অসমীয়া Assamese](docs/videos/dubbed/assamese.mp4)

Our first dubs told the viewer to ask before booking, when it is Baxi who asks. We made that line clearer in English, added a translation note and dubbed it again. We then checked the words of all 11 with Saaras. No fluent speaker has reviewed them yet.

### What is real in the films

- The website, its replies, the email, the viva and the note were recorded with real Sarvam. Waiting was cut out.
- The email was really sent once, between two of our own accounts. For the recording we put Baxi's draft into Gmail ourselves. Addresses and inboxes are blurred.
- The person's voice is Bulbul's too. The calendar was a demo calendar, and the app shows sample chats.
- The Android app is with our testers. A public release is planned. The robot's 3D body is still printing.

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
