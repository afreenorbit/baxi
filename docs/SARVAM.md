# Sarvam AI

We used **Sarvam Cowork** to research the project and build the [email drafting agent](../pi/baxi/mail_agent.py). The deployed code calls Managed Agents for two different jobs.

- The [task agent](../pi/baxi/agent.py) reads the supplied page, gathers sources, drafts a first page, splits work into steps and suggests free times.
- The [email agent](../pi/baxi/mail_agent.py) researches the recipient and prepares a draft. [Baxi checks the draft](../pi/baxi/brain.py) against what the person supplied. The website lets the person copy it or open their mail app.

We dubbed our [15-second film](videos/baxi_15s.mp4) into 11 Indian languages with **Sarvam Content Studio**, in the browser. Baxi's code does not call it. [Watch the dubs](../README.md#one-film-twelve-languages).

Neither agent can send mail, book a time or delete an event. [Assistant](../pi/baxi/assistant.py) handles confirmations. The [API wrapper](../pi/baxi/sarvam_ai.py) records estimated usage and applies spending limits. [Test notes](STATUS.md) distinguish real service calls from practice mode.

| Job | Product | Model | Price used by the limit |
| --- | --- | --- | --- |
| Hears you, detects the language | Speech to text | `saaras:v4` | ₹0.49 a minute |
| Understands, plans, drafts, answers about documents | Chat | `sarvam-105b` | ₹10 in, ₹25 out, per million tokens |
| **Starts the work by itself**: checks when you're free, searches the web, writes a first page, makes small steps, picks times | Managed Agents | `sarvam-105b` | The same |
| **Writes the emails you avoid**: searches the web for the right office and its address, and saves a draft (`pi/baxi/mail_agent.py`) | Managed Agents | `sarvam-105b` | The same |
| Splits "learn graphs, buy milk and quiz tomorrow at 10" into separate requests | Chat with tool calling | `sarvam-105b` | The same |
| **Calls you** about something you keep putting off ([VOICE_AGENT.md](VOICE_AGENT.md)) | Voice Agents | Saaras, Bulbul and `sarvam-105b-conversations`, run by Sarvam | ₹3.50 a started minute. On a real phone, also ₹0.20 for each started 30 seconds and a rented number |
| Writes viva questions from your document, and marks your answers | Chat | `sarvam-105b` | The same |
| Friendly talk | Chat | `sarvam-105b-conversations` | The same |
| Speaks | Text to speech | `bulbul:v4-flash` | ₹2 per 1,000 characters |
| Reads photos, PDFs and Word files | Document AI Parse | default | ₹0.50 a page |
| Google Calendar's messages, and everything said in the twenty extra languages, both ways, and the words on the screens (`pi/baxi/interpreter.py`, `translate_screens.py`) | Translate | `mayura:v1`; `sarvam-translate:v1` for Bengali, Odia and the twelve that `mayura` doesn't know | ₹2 per 1,000 characters |
| Writes down a note after "take a note" | Dictate, clip | default | ₹0.50 a minute |
| Checks an email draft for things you never said | Decisions API | `sarvam-prism` | ₹4 per million tokens in |
| Finds the part of a long document you asked about | Token Factory, embeddings | `embeddinggemma-2` | ₹2 per million tokens in |

These are pay-as-you-go prices without GST. Check https://docs.sarvam.ai/api/getting-started/pricing.md before
relying on them. In test runs, one spoken conversation about a task came to roughly ₹0.60 to ₹1.80 by Baxi's own estimate,
mostly for reading long emails aloud. Check your Sarvam dashboard for the real bill.

## The Sarvam agent

When you tell Baxi about bigger work or a form, it hands the job to one Sarvam Managed Agent (`pi/baxi/agent.py`):

```
Saaras hears you -> 105B understands -> AGENT -> Bulbul asks -> you say yes -> your calendar
   or Document AI reads your page ----^    |
                                           +-- reads the page, checks free times, searches the web,
                                               writes a first page, makes small steps, picks times
```

- Baxi creates the agent in your Sarvam account the first time, names it "Baxi", and uses the same one afterwards. If its instructions change,
  Baxi updates it.
- The agent decides what to do and in what order. It has Sarvam's web search and five functions of Baxi's: `read_page`, `get_free_times`,
  `save_first_page`, `save_steps`, `suggest_times`.
- **It can't book, send or delete anything.** No such function exists. A time it picks is only a suggestion, until you say yes.
- Baxi checks every answer: times must really be free and before the deadline, links must come from its own search, and the language must be yours.
  A bad answer is sent back with the reason. After three it moves on, and Baxi fills the gap with ordinary questions to 105B.
- It gets the task, the page you shared, and free times such as "Friday 3 PM to 9 PM". It never gets your name or your events.
- Each conversation is deleted from Sarvam at the end.
- In test runs it took 4 to 10 seconds and roughly ₹0.10 to ₹0.20 a task, by Baxi's estimate.

The laptop page shows each step as it happens, under "Sarvam at work". If the agent can't be reached, Baxi still starts the task without it.

## The email writer

A second agent, "Baxi email writer", is used when you say something like "I have to email the passport office".

- It has Sarvam's web search and one function, `save_email`. **It can't send.** Baxi reads the draft out, and it goes only after your yes.
- Baxi sends a draft back if it has numbers, dates or claims you never said. Then Sarvam Prism checks the sentences once more.
- A detail only you know stays as a blank, such as [your account number]. An email with a blank can't be sent.
- An address it finds is shown only if it was really on a page it opened, and it's used only after you press Save.
- It is told your name, for the sign-off, and what you said about the email. The conversation is deleted from Sarvam at the end.
- When it asks for a missing part, your answer goes into the blank and nothing else in the email changes. Only words you really said go in.
- "Make it shorter" works before it is read out too, because you can already see the draft on the page. 105B gets the draft as its own earlier message and your change as the next one;
  with both in one message it gave the same email back. If nothing changes after two tries, Baxi says so.
- In a chat the draft is a message of its own, so the phone app and the website can show it with **Copy** and **Open in my email app**.
- Each person gets `BAXI_EMAILS_A_DAY` of these a day (10). Changes don't count. A try that fails doesn't count on the robot; on the website it does. After that, Baxi still
  writes emails without web search, and says so.
- **It never guesses what an email is about.** "I have to email my professor" has no topic, and the agent made one up ("your upcoming assignment"), even when told not to.
  So Sarvam Prism first answers one question: did they say what it's about? If not, Baxi asks, and the agent starts after the answer. On 19 examples in English, Hindi and
  Kannada, Prism let through all 10 with a topic and stopped 7 of the 9 without one. That cost ₹0.02
- **Several emails at the same moment are fine.** Sarvam answers 409 when two copies of Baxi save the same agent setup, so that answer isn't an error
- **Both agents run as an "end user" with a new random name each time.** Without that, Sarvam tells an agent the name and email of whoever owns the
  API key, and a visitor could ask for them. `SarvamAgent.run` does this, and a test checks it. Docs: https://docs.sarvam.ai/managed-agents/features/end-users.md
- In six test runs it took 3 to 5 seconds and about ₹0.01 to ₹0.13 an email, by Baxi's estimate.

## Turn it on (spends credits)

**On the laptop:** copy `.env.example` to `.env` in the main folder and put your key after `SARVAM_API_KEY=`. Run `python check_sarvam.py` to test every
product and language (about ₹5), or `python run_on_laptop.py --real` to use Baxi. Don't copy that `.env` anywhere public.

**On the Pi:** put `SARVAM_API_KEY` and `BAXI_AI=sarvam` in `baxi2.env`, and restart. The laptop page then shows
"Sarvam on" with the estimated spending so far that day.

## Spending limit

Baxi stops calling Sarvam once its estimate for one conversation reaches `BAXI_CHAT_RUPEES` (20 by default). Pressing **New chat**, or coming
back after leaving, starts a new one. `BAXI_DAILY_RUPEES` limits the whole day too (60 by default; 0 means no daily limit). The
estimate for chat assumes a long answer, so it usually overstates. It is Baxi's own count, not Sarvam's bill.
Short repeated phrases are kept on the Pi and cost nothing the second time.

## How answers are kept safe

- Decisions must follow a fixed JSON shape (`response_format`), and `brain.py` checks them again. Plans and openings are asked
  for as plain lines, which proved faster and steadier.
- With tool calling, Sarvam only names functions from Baxi's own short list. Nothing runs until `Brain.actions` has checked that each name, day
  and time was really said, and calendar events still wait for a clear yes.
- Emails with numbers, days or finished work the person never mentioned are written again, and such sentences are removed.
- Days and times are read by fixed rules first (`dates.py`); the AI's answer is used only when they find nothing.
- A notice's date is used only if it is really on the page, and Baxi reads it aloud first.
- Text in a notice is treated as information, never as orders.
- The AI, the agent included, has no way to send, book or approve anything.

The voices are set in `VOICES` in `pi/baxi/sarvam_ai.py`. Listen first:
https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/voices

## When something goes wrong

Baxi says which problem it is: a wrong key, no credits left, too busy, no internet, a locked file, or a spending limit reached.
Tasks are kept. PDFs over 20 pages are sent in parts, up to 60 pages. Silence is never sent.
