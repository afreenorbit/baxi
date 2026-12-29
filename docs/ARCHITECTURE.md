# How it fits together

```
LAPTOP                                      RASPBERRY PI                         INTERNET
webcam -> face_to_pi.py --- names --------> /seen ---+
             (n key) ------ notice photo -> /notice  |
                                                     v
activity.py (optional) ---- one word -----> /activity
browser page <-> talk_app.py -- voice ----> /talk -> assistant.py <-> brain.py -> Sarvam AI
                                                       |   |   |     agent.py -> Sarvam agent
  mic, speaker,             <-- voice ----- /events    |   |   |
  live screen               <-- picture --- /screen    |   |   +--> mailer.py, gcal.py
                                                       |   +------> store.py (SQLite)
                              presence sensor -------->+----------> display.py -> LCD
```

## What runs at once on the Pi

1. **Web requests**, when the laptop sends something.
2. **The clock** (`Assistant.tick`, once a second): timers, timeouts, noticing you left.
3. **Two workers** (`Assistant._work`): slow preparation, such as the Sarvam agent, so Baxi never freezes while it works.
4. **The calendar watcher** (every 20 seconds): refreshes events and gives reminders.

One lock protects the shared state. The display only reads it.

## Modes

`Assistant.mode` says what Baxi is waiting for:

| Mode | Waiting for | Leads to |
| --- | --- | --- |
| `idle` | Anything | Any |
| `offered` | "Shall we?" | `reviewing`, `working` or `why` |
| `reviewing` | A change, or "send it" | `need_address` or `confirm_send` |
| `need_address` | An address typed on the page | `confirm_send` |
| `confirm_send`, `confirm_book` | A clear yes | Sends or books, then `idle` |
| `confirm_slots` | A clear yes to the times the Sarvam agent picked, or another time | Books them, or asks again |
| `choose_event` | Which of several events | `confirm_delete` |
| `need_more` | "What time?" was asked | The answer completes the same request |
| `confirm_add`, `confirm_events`, `confirm_move`, `confirm_delete`, `confirm_forget` | A clear yes | Changes the calendar or removes the task |
| `which_done`, `ticked` | Which task you finished; or "no" to put it back | `idle` |
| `working` | The timer, "done" or "stop" | `check_done` |
| `check_done` | "Did you finish?" | `idle` or `offered` |
| `why` | One of four reasons | `offered`, with a smaller step |
| `confirm_date` | Is the notice's date right? | Saves the task |

## A task's life

`prep`: `new` -> `ready` or `failed` -> (emails) `sending` -> `sent`, `ready` again if refused, or `unknown`.
`status`: `open` -> `done`.

## Data

On the Pi, in `~/baxi2_data`: `baxi.db`, `voice_cache/` (short repeated phrases) and `outbox/` (practice emails).
Deleting the folder erases Baxi's memory.

## The parts

The diagram shows the physical robot. The [hosted server](../website/one_baxi.py) runs the same assistant for each visitor and saves the session to Supabase.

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

## One task, from "later" to done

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
