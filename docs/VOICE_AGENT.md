# Baxi's calls

When you keep putting something off, Baxi rings. You press **Answer** and talk with a
[Sarvam Voice Agent](https://docs.sarvam.ai/voice-agents/introduction). That rings on the laptop page, so no phone number is needed.

There is also a **Call my cell phone** button. It rings your real phone, tells you your day and sends you back to the screen.

## When it rings

- You ignored the same task twice, said "later" even after Baxi asked what's in the way, or left it alone for a long time.
- A time you booked for a task began at least 5 minutes ago, and you haven't started.
- You press **Call me about it**, or say "call me".

It rings for 30 seconds, on the page you used last. By itself it won't call in your first 10 minutes at the desk, within half an hour of you saying
you're tired or low, during a meeting or a viva, or about the same task again within 3 hours. It never rings when someone else is there. The Pi's
microphone stays shut during a call, because a call uses the laptop's. Say "stop calling me" and it won't call again that day.

## What happens after the call

Your own words decide. The voice agent has no tool to book, send or delete anything.

| You said | Baxi |
| --- | --- |
| "Okay, let's start" | Starts the timer |
| "I'll do it at 7" | Asks "Book today at 7 PM?" and books it only after a clear yes |
| "It's too big" | Makes the first step smaller |
| "I already finished it" | Ticks it off. "No" puts it back |
| Anything else | Brings it up later |

Sarvam 105B reads the call and suggests which of these it was. Fixed rules in `brain.after_call` then check that you really said it.

## Call my cell phone

Press the button under **Today**, or say "call my cell phone". Baxi never calls your phone unless you ask.

You can ask in advance: "call my cell phone in 10 minutes", "start a timer for 5 minutes and give me a call", or only
"call me in one minute". It then rings even if you've walked away, and only
says that the time is up. If it can't ring, it says why and calls out at the desk instead.

1. Your phone rings. Baxi says hello and reads out what's left of today: events from your calendar and things on your list.
2. It suggests going back to the screen to start, and hangs up.
3. A few seconds after the call ends, Baxi says at the screen that it was good talking to you, and goes on with the first task. If you didn't pick up,
   it says so, which can take up to about 2 minutes. While you talk on the phone, it stays quiet at the desk.

Nothing said on the phone starts, books or finishes anything. Only "stop calling me" counts: no more calls that day. Baxi calls a phone at most
5 times a day, with 2 minutes in between, and only when it sees you alone at the desk. A 45-second call costs ₹3.90 without GST. A call you don't
answer is free. Setting it up: [Your own phone](#your-own-phone).

## Set it up, once

You need a Sarvam account with Voice Agents. It costs ₹3.50 for each started minute, without GST. Baxi hangs up after 3 minutes and stops
calling when `BAXI_CHAT_RUPEES` or `BAXI_DAILY_RUPEES` (or `--rupees`) could be passed.

1. Sign in to [Voice Agents](https://indus.sarvam.ai/samvaad/home). Skip "Get a phone number" and "Upgrade your plan": calls on the page use neither.
2. Open [Agents](https://indus.sarvam.ai/samvaad/build/my-agents) and press **Create from scratch**. The name needs at least 8 characters, so call
   it `Baxi desk robot`.
3. In **Variables**, press **Add** once for each of these. The default values are only used when you test the agent.

| Variable name | Default value |
| --- | --- |
| `person_name` | friend |
| `task` | DBMS assignment |
| `due` | Friday |
| `next_step` | Open your notes and write the heading |
| `minutes` | 5 |
| `place` | screen |
| `day` | 5 PM Dentist; DBMS assignment, due |

   A new agent also has a sample variable, `user_name`. Delete it, or edit it and turn off **Include in context**.

4. In **Instructions**, replace the sample greeting and put in the instructions, both from below. Where you see `{{task}}`, type `@task` and click
   **task** under "Variables" in the list. Don't press Enter there: that makes a new variable. If "translations are out of date" shows, press
   **Regenerate**.
5. In **Settings**, change these and leave the rest. Each change saves by itself.

| Setting | Value |
| --- | --- |
| Voice | Aparna - E-Learning Tutor |
| Per-language voices | On. English: Aparna - E-Learning Tutor. Hindi: Suman - AI Companion. Kannada: Chaitra - Conversational Voice. For the others, any calm voice |
| Starting language | English. Set this before the next one |
| Languages allowed | All 12: English, Hindi, Kannada, Assamese, Bengali, Gujarati, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu |
| Switch language during call | On |
| Nudge quiet callers | On, after 10 seconds |
| Hang up after unanswered nudges | On |
| Voicemail | Off |
| Max call length | 3 |

6. Click **v1 · Draft** at the top, then **Commit agent**, write a short note and press **Commit**. Baxi can only call with a committed version, so
   commit again after every change. **Test agent** lets you talk to it first.
7. Copy these into `.env`:

| In `.env` | Where to find it |
| --- | --- |
| `SARVAM_VOICE_ORG`, `SARVAM_VOICE_WORKSPACE` | At the top of the [API Key page](https://indus.sarvam.ai/samvaad/settings/api-key), next to "Org" and "Workspace" |
| `SARVAM_VOICE_AGENT` | The agent's **···** menu, **Copy agent ID** |
| `SARVAM_VOICE_KEY` | The same API Key page, **Create API key**. This is not your `SARVAM_API_KEY`. Keep it secret |

8. Start Baxi with `python run_on_laptop.py --real --rupees 40`. Tasks now have a **Call me about it** button. Allow the microphone when the browser asks.

### Greeting

```text
Hi {{person_name}}, it's Backsy. {{task}} is still waiting. What's making it hard to start?
```

Baxi sends its own greeting in the person's language. If that is one Voice Agents can't speak, such as Urdu or Nepali, the call is in English. This one is for the test agent. "Backsy" makes the voice say the name right.

### Instructions

```text
Persona
You are Backsy, a small, warm desk robot. You are calling a friend who keeps putting off one task. You are calm, kind and a little playful.
You never scold, and never make them feel guilty.

Context
Their name: {{person_name}}. The task: {{task}}. Due: {{due}}. The first small step: {{next_step}}. It takes about {{minutes}} minutes.

Objective
Help them begin, in under two minutes. The call is done when they agree to start now, name a time, say it is finished, or say no.

How to talk
Speak one or two short sentences at a time, then listen. Use the language they use. Ask what makes it hard.
If it feels too big or confusing, offer only the first small step. If they are tired, suggest just five minutes, or a time later today.
If they agree to start, say you will start the timer together, and end the call.
If they name a time, repeat it once, say you will ask them on the screen before booking it, and end the call.
If they say no, that is fine. Ask once if another time suits them, then say goodbye and end the call.

On a phone
This call is on a {{place}}. On a screen, do everything above. On a phone, only do this: tell them their day, answer short questions about it, then
send them back to the screen. Keep it under one minute.
Their day: {{day}}. The greeting already says it, so repeat it only if they ask. Never add anything that is not in it.
When they answer, say something like "Okay, let's head back to the screen and work on it together", then end the call. On a phone you can't start a
timer or book a time, so never say you will: they can tell you at the screen.

Never
Never say that you booked, sent, saved or changed anything. You can't. Never do the work for them or give answers to homework.
Never ask for passwords, money or personal details. If they ask you to stop calling, say okay and end the call at once.
If it is the wrong person, say sorry and end the call without mentioning the task.
```

## How it fits together

```text
Baxi rings -> you press Answer -> the page asks Baxi for a one-time address -> Baxi asks Sarvam, with the key
           -> the page talks straight with the Voice Agent -> the words come back to Baxi -> 105B and the fixed rules decide
```

- The key stays with Baxi. The page gets one address for one call.
- On the page, the agent gets your first name, the task, its due date and the next step. It never gets your calendar or other tasks.
- For a phone call you asked for, it also gets today's list, with calendar events, because it reads that to you.
- Sarvam keeps call records and recordings in your Voice Agents account. Delete them there.
- `laptop/ui/voice_agents.js` is Sarvam's own page program (`@sarvam/voice-agents-sdk` 0.0.42, MIT licence), bundled so nothing loads from another site.
  The page's lettering, `baxi_font.woff2`, is Shantell Sans, kept there for the same reason. Its open licence is beside it.

## Your own phone

Do [Set it up, once](#set-it-up-once) first. Then rent a number for Baxi to call from. It takes a few minutes, and there's no monthly plan:
**Pay As You Go** is enough, even though the page says "Free plan".

### What it costs

Everything comes out of your Sarvam credits, where 1 credit is ₹1. Prices are without GST and can change.

| What | Price |
| --- | --- |
| The number | ₹59 for 30 days as a launch offer. The standard price is ₹159 |
| Talking | ₹3.50 for each started minute |
| The phone line | ₹0.20 for each started 30 seconds |
| A call you don't pick up | Free |

### 1. Get a number

1. Open [Phone numbers](https://indus.sarvam.ai/samvaad/deploy/phone-numbers) in Voice Agents.
2. Under **Rent from Sarvam**, press **Get started**.
3. Choose **Individual** (PAN or Aadhaar) or **Business** (PAN and GST), and finish the identity check. The account's owner has to do this.
4. Press **Buy number**. Any number in the list works and they cost the same. Numbers that start with +9180 are from Karnataka.
5. Click the circle next to one, then **Buy number**. It should show as **Active**.

### 2. Connect it to Baxi

1. On the same page, open **Sarvam Vobiz** and press **View details**. Copy the **Connection ID**.
2. Fill in `.env`:

| In `.env` | What to put |
| --- | --- |
| `SARVAM_PHONE_CONNECTION` | The Connection ID |
| `SARVAM_PHONE_NUMBER` | The number you rented, with +91 and no spaces |
| `SARVAM_VOICE_VERSION` | The agent's newest **Committed** version, only the number, like `2`. Empty means 1 |
| `BAXI_PHONE_AFREEN`, `BAXI_PHONE_AKSHAY`, `BAXI_PHONE_ABHISHEK` | Whoever is testing adds their own cell phone after their name, like `+919876543210`. Baxi calls the person it sees. Leave the others empty |

Only put in someone's number if they agreed to be called. Never commit `.env`.

### 3. Try it

1. Restart Baxi: `python run_on_laptop.py --real --rupees 60`.
2. Sit in front of it alone and press **Call my cell phone** under **Today**.

| Problem | What to do |
| --- | --- |
| Baxi can't call | It says why: no number, a spending limit, or too many calls. When it starts, the Pi also shows whose numbers it can use |
| There's no button | Check that all the values above are filled in, that your number starts with +91, and that Baxi sees you alone |
| "A call could cost ₹11.7..." | Start Baxi with a higher `--rupees` |
| "Baxi called you a moment ago" | Wait 2 minutes |
| "I can't call your phone right now" | Sarvam refused. Check the Connection ID, the version and your credits |
| It says old things | You changed the agent. Commit it, then raise `SARVAM_VOICE_VERSION` |

### Stop paying for the number

It renews by itself every 30 days, at the standard price once the offer ends. The date is under **Renews At**. Before that day:

1. Open **Sarvam Vobiz** on the Phone numbers page.
2. Press **···** at the end of the number's row, then **Archive**.
3. Open the **Archived** tab and release the number.
4. Check that it shows under **Released**. Archiving alone may not stop the charge.

**Call my cell phone** stops working then, and you may not get the same number back. Calls on the page keep working.
