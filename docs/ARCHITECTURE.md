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
