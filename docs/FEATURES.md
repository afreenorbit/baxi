# Features

Times are the normal settings. "Dodge" means putting off an offer.

## 1. Dump a task on Baxi

Say or type it. Baxi works out the title, the kind of task, who it's for and any due date, repeats it
back, and saves it.

| Kind | Example | What Baxi prepares |
| --- | --- | --- |
| `email` | "I have to email Prof. Rao about the internship" | A draft email |
| `work` | "I need to finish the DBMS assignment by Friday" | An outline and 2 to 6 small steps |
| `form` | A form you show it | A list of what it needs, and small steps |
| `time` | "Find me time to study physics" | A free half hour, 9 am to 9 pm, in the next 7 days |

To correct a date, say "no, it's Monday". To remove a task, say "forget this task" and then yes.
**Code:** `Assistant._understand`, `Brain.understand`. **Language:** Saaras detects it, and Baxi answers in it.

## 2. It starts without you

A background worker prepares each task straight after you add it, and the LCD shows "making a start...".
If the AI fails, the task is kept as one plain step. Unfinished work continues after a restart.
**Code:** `Assistant.prepare`, `Brain.plan`, `Brain.email`.

### Showing it a notice or form

Press `n` in the face window, then `y` to send the photo. Or use the camera, drop a file or choose one on the laptop page: photo, PDF or Word.
Baxi reads the date aloud and waits for you to confirm it. It uses a date only if those words are really
on the page; otherwise it asks.
If your calendar is connected, a clear yes also puts the due date there.

**Bigger work and forms go to the Sarvam agent.** It looks at when you're free, finds sources on the web, writes a first page, makes small steps and
picks one or two free hours before the deadline. Then Baxi asks: "I've started your DBMS report. Shall I book 60 minutes today at 5 PM and Sunday at
9 AM?" Say yes and both go in your calendar. Say "no, tomorrow at 6" and it checks that time and asks again. See [SARVAM.md](SARVAM.md).
**Code:** `agent.py`, `Assistant._agent`, `_ask_slots`, `_book_slots`.
If the page has several coming dates, such as an assignment, a quiz and a viva, Baxi reads them all out, and one clear yes
puts every one on your calendar. The dates come from fixed rules; the AI only gives each one a short name.
**Code:** `Assistant.notice`, `Brain.notice`, `Brain.all_dates`, `Assistant._save_dates`, `SarvamAI.read_document`.

## 3. It catches you at the right moment

The laptop reports who it sees about once a second. After three matching reports, Baxi greets you warmly and asks how you are.
**It says nothing about tasks for the first 10 minutes** (`BAXI_SETTLE_MINUTES`), unless you ask. If you say you're tired, sad or had a hard day,
it stays with that and leaves tasks alone for half an hour. Calendar reminders still come.

After that it gently brings up **one** task: the nearest due date first. The same task isn't raised again for 20 minutes.

- Once a day, after you've settled in, Baxi tells you about **your day** (section 9).
- A task you give Baxi during this visit doesn't wait for that: as soon as its first page is ready, Baxi says so. If you sound tired or low, it stays quiet.
- Each person gets their own name, tasks, language and colour on every screen ([SCREENS.md](SCREENS.md)).
- If a different known face appears, the last person's things are hidden at once.
- If someone else is there, the task disappears from the screen and Baxi won't talk about it.
- A lone "Unknown" is forgiven for 4 seconds, in case you turned your head.
- With no face or movement for 2 minutes, Baxi decides you've left.

**Code:** `Assistant.seen`, `_read_day`, `tick`, `_choose`, `_offer_line`.

## 4. You finish it together

**Emails.** Baxi reads the draft. Say what to change, or "send it". If it has no address, type one on the
laptop page. The LCD then shows the name, the address, YES and NO. Only a clear yes sends. After 60 seconds
with no answer, nothing is sent. Before you hear a draft, Sarvam Prism checks each sentence for things you never said, such as an excuse. They are
written again, or left out. If it doubts the whole email, Baxi tells you to check it well.
The draft is written by a Sarvam agent that can search the web, for example for the right office. A detail only you know stays blank, and
Baxi asks you for it. Each person gets 10 of these a day; after that Baxi writes simpler ones ([SARVAM.md](SARVAM.md)).
**Code:** `mail_agent.py`, `Assistant._write_email`, `Brain._unsaid`, `_review`, `_ask_send`, `_send`, `mailer.py`.

**Bigger tasks.** Say yes and a 10-minute ring starts. Say "done" to finish early or "stop" to end it. When
time is up, Baxi asks whether you finished. If not, it offers 5 more minutes.
**Code:** `_start`, `_finish_step`.

**Free time.** Baxi suggests a time, and books it only after a clear yes.
**Code:** `_book`, `gcal.py`.

## 5. Dodge twice and it asks why

Saying "later", or ignoring an offer for 90 seconds while sitting there, is a dodge. Walking away isn't.
Ask "what should I do now?" and Baxi offers one task to begin; "later" to that counts too.
On the second dodge, the LCD shows four icons and you answer by voice:

| Answer | What Baxi does |
| --- | --- |
| Too big | Offers a much smaller step, up to 5 minutes |
| Confusing | Explains it in one sentence, then a small step |
| Tired | Offers up to 3 easy minutes, a 10-minute break, or tomorrow |
| Forgot | Offers a small step right now |

It also asks why when a task has gone quiet: 4 hours without progress if it's due within a day, 18 hours within 3 days,
36 hours within a week, otherwise 3 days.

For a finished email draft, it simply offers to read it. You can also say "it's too big" at any offer or
during a session.
**Code:** `_dodge`, `_ask_why`, `_help`, `words.reason`, `Brain.smaller`.

If the Sarvam Voice Agent is set up, Baxi can also **call you** about it and talk it through. **Call my cell phone** rings your real phone and tells you your day: [VOICE_AGENT.md](VOICE_AGENT.md).

## 6. Documents

Show Baxi a report or notes and it gives a short summary, then answers questions: "what does the document say about cost?"
It answers only from the document. It remembers the words only until it restarts, and only for the person who shared it.
"Forget this document" removes it at once. In a very long one it first finds the parts your question is about, with Token Factory.
**Code:** `Assistant._document`, `Brain.about_document`, `Brain._part`.

### Viva

Say it in your own words, such as "take my viva", "can you ask me something from this PDF?" or "मेरा viva लो", or press **Take my viva** under the document. "Quiz me on composting" asks about that part.

- Baxi asks 3 questions aloud, one at a time. "Ask me five questions" gives 5, which is the most. The question is also on the LCD and the laptop page.
- Each answer is marked right, partly right or not quite, only against the answer written from your document. Baxi then says what was missing.
- "I don't know" tells you the answer and costs nothing. "Repeat" asks again. "Stop the viva" ends it, and so do 4 quiet minutes.
- At the end you hear the score. Baxi offers to put the weakest topic on today's list, and does so only after a clear yes.
- Each viva looks at different parts of the document, and a second one brings new questions while the document has any. It ends at once if someone else sits down.

The marks are practice feedback from an AI, not a grade. A question or remark with a number that isn't in the document is dropped.
**Code:** `Assistant._viva`, `_viva_answer`, `_viva_end`, `Brain.viva`, `Brain.mark`, `words.wants_viva`.

## 7. Calendar by voice

"Add dentist to my calendar on Monday at 4 pm", "What's on my calendar tomorrow?", "Delete the dentist event on Monday".
Baxi asks for anything missing, reads back exactly what it will do, and does it only after a clear yes. If several events
match, it asks which one. It always uses the calendar of the person whose face it recognises, and nobody else's. It reminds you 20 and 5 minutes before events, only when you're alone.
"Do I have any work tomorrow?" looks in the calendars and at the tasks due that day. If the calendar can't be read, Baxi says so, never "nothing".
"I have a meeting at 5 PM" is enough to start. "Add it to my calendar" means what you said just before, "Did you add it?" gets a truthful answer, and a time
that has passed is asked again. You can just talk. If something is missing, Baxi asks and remembers the rest: "Put the submission on the 29th", "What time?", "5 in the evening".
"Team practice on the 26th and 29th" makes one on each day. "No, I meant Tuesday" or "make it 7 pm" moves what it has just booked. A move is
read out and needs a clear yes; the new time is added before the old one is removed. "Never mind" drops it. Friendly talk can't change the
calendar, so a reply that says it did is never spoken.
**Code:** `calendar_voice.py`, `gcal.py`, `Assistant._calendar`, `_whats_on`, `watch_calendar` in `baxi_server.py`.

## 8. A small companion

- **Chat:** anything that isn't a task. If you sound low, it may suggest talking to a friend.
- **Diary:** "I drank two glasses of water", "my mood is 4", "note down that...". Only what you really said is saved.
- **Notes:** say only "take a note", then talk for up to two minutes. Dictate leaves out the "um"s and false starts, Baxi reads it back, and it is
  on your weekly page. "Never mind" drops it, and "never mind, start a timer" starts the timer. It works whatever Baxi was
  doing: a session or viva goes on afterwards, and a question it was asking counts as not answered. **Code:** `words.wants_note`, `Assistant._note`.
- **Gentle reminders:** stretch, rest your eyes, water, mood, bedtime. Never two within 5 minutes, never during a task,
  never with company. `BAXI_NUDGES=off` turns them off.
- **This week:** a private page with water, desk time, breaks and mood, opened from the laptop page.

Baxi is a companion, not a medical device.
**Code:** `wellness.py`, `Brain.talk`, `words.diary`.

## 9. Your day

Say everything at once: "Today I want to learn graph algorithms, buy a notebook, and lab quiz tomorrow at 10". Baxi splits it up:

| What you said | Where it goes |
| --- | --- |
| Small things and things to learn | Today's list. Learning goals also get small steps |
| Bigger work with a date | Your tasks, and today's list on the day it's due |
| Something at a set time | Your calendar, after a clear yes. Without a calendar, the list |
| "I finished the lab record" | Ticked off. Say "no" within half a minute to put it back |

The list shows on the LCD and the laptop page, and changes as you finish things. Unfinished things stay for the next day.
Each day opens with its own screen and face:

| The day | Screen | Face |
| --- | --- | --- |
| Something is due | Deadline day | Wide eyes, and that task is offered first |
| 3 or more events, or 5 or more things | Busy day | Calm |
| Something to learn | Learning day | Happy |
| Nothing yet | Free day, "One small thing?" | Happy |
| Everything ticked | All done! | Hearts |

After 8 pm, once, Baxi says how much you finished.
**Code:** `day.py`, `Brain.actions`, `Assistant._several`, `_read_day`, `_tick_off`, `_recap`.

### Don't carry it into 2027

Press **Clear my 2026 list**, or say it. Baxi asks what you kept putting off, and you say it all at once: "Renew my passport, email my professor, book the dentist".

| Step | What Baxi does |
| --- | --- |
| It sorts the list | The easiest first: an email it can write, then a quick errand, then bigger work |
| It starts at once | It writes the email, or makes small steps and looks for free times, while you wait |
| You finish one | It's ticked under "Not into 2027", and Baxi goes on with the next |
| "Later" twice | It asks what's in the way and makes the task smaller, as with any task |

Nothing is sent or booked without a clear yes. The LCD shows the list too. Only things you said go on it: a title with none of your words is replaced by your own words.
Until June, the list is still last year's. In the phone app and under Chats, the list is a message with ⬜ and ✅, so it needs no new app.
**Code:** `Brain.put_off`, `Assistant._old_year`, `_year_list`, `_year_next`, `_year_done`.

## 10. It notices what you're doing

Optional. Start `laptop/activity.py`, or `start_laptop.ps1 -Activity`. The laptop then sends one word, never names or pictures
([SAFETY.md](SAFETY.md)).

| What happens | What Baxi does |
| --- | --- |
| You're coding, writing, reading or learning | Shows it for a few seconds each minute, and mostly holds back other tasks |
| You're in a meeting | Stays silent. Event reminders only show on the screen |
| 45 seconds of videos or chats during a session | Asks once, gently: "Still on DBMS assignment?" Not again for 5 minutes |
| 10 minutes of videos or chats otherwise | Brings up one task |
| Nothing touched for 5 minutes | Gets sleepy |
| You leave during a session (works without the helper too) | Pauses the timer after about 20 seconds, and carries on when you're back |

It works from fixed lists of programs and words, so it will sometimes guess wrong: a lecture without "lecture" in its name counts as fun.
**Code:** `laptop/activity.py`, `day.Activity`, `Assistant._watch_session`, `_bring_up`.

## Settings

In `pi/baxi.env.example`: session length, time between offers, daily spending limit, real or practice email.
Other timings are in `pi/baxi/config.py`.

## Timers and rest

Say "start a timer for 2 minutes", "I want to stretch for 5 minutes" or "call me back in 10 minutes", in English, Hindi or Kannada. The countdown is on
Baxi's screen, and it calls you when it's over, up to three times if you've walked away. "Two more minutes", "how much time is left?" and "stop the timer" work too.

- No tasks or reminders come up while it runs, or for 20 minutes after it.
- "No" and "later" also stop all offers for 20 minutes, unless you ask.
- Telling Baxi that you're tired is only talk. It becomes a task only if you ask for that or name a deadline.
- "I was just telling you" makes Baxi offer to take off what it has just added.

## What to say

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
