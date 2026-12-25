# Baxi's calls

When you keep putting something off, Baxi rings. You press **Answer** and talk with a
[Sarvam Voice Agent](https://docs.sarvam.ai/voice-agents/introduction). For now it rings on the laptop page, so no phone number is needed.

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

## Set it up, once

You need a Sarvam account with Voice Agents. It costs ₹3.50 for each started minute, without GST. Baxi hangs up after 3 minutes and stops
calling when `BAXI_DAILY_RUPEES` (or `--rupees`) could be passed.

1. Open [Voice Agents](https://indus.sarvam.ai/samvaad/build/my-agents) and choose **Create from Scratch**. Name it `Baxi`.
2. In **Variables**, add five input variables: `person_name`, `task`, `due`, `next_step`, `minutes`.
3. In **Instructions**, paste the greeting and the instructions below. Type `@` to put in each variable where you see `{{...}}`.
4. In **Settings**: allow English, Hindi and Kannada, start in English, and turn on **Switch language during call**. Choose a **Bulbul V4** voice.
   Set **Max call length** to 3 minutes, and turn on **Nudge quiet callers** and **Hang up after unanswered nudges**.
5. Try it in **test agent**, then **commit** it. Baxi can only call with a committed version.
6. Copy these into `.env`:

| In `.env` | Where to find it |
| --- | --- |
| `SARVAM_VOICE_KEY` | **Settings → API Key** in Voice Agents |
| `SARVAM_VOICE_ORG`, `SARVAM_VOICE_WORKSPACE` | [Deploy with code](https://indus.sarvam.ai/samvaad/deploy/with-code), in the example code |
| `SARVAM_VOICE_AGENT` | The agent's **···** menu, **Copy agent ID** |

7. Start Baxi with `python run_on_laptop.py --real --rupees 40`. Tasks now have a **Call me about it** button.

### Greeting

```text
Hi {{person_name}}, it's Backsy. {{task}} is still waiting. What's making it hard to start?
```

Baxi sends its own greeting in the person's language. This one is for the test agent. "Backsy" makes the voice say the name right.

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
- The agent gets your first name, the task, its due date and the next step. It never gets your calendar or other tasks.
- Sarvam keeps call records and recordings in your Voice Agents account. Delete them there.
- `laptop/ui/voice_agents.js` is Sarvam's own page program (`@sarvam/voice-agents-sdk` 0.0.42, MIT licence), bundled so nothing loads from another site.

## Not done yet: ringing a real phone

Sarvam's [instant outbound call](https://docs.sarvam.ai/api-reference/instant-outbound/create) can ring a phone with the same agent. It needs a phone
number rented in Voice Agents (₹59 for 30 days when this was written) and an identity check by the account owner.
