# Safety and privacy

## Sending, booking and deleting

| Danger | Protection |
| --- | --- |
| A misheard yes | Fixed word lists. "Okay", "yes?" and "yes, but..." don't send. Unclear means no |
| A translation turns something into "yes" | A yes counts only if the words really spoken are on that language's fixed list. A yes that appears only in the translation is treated as unclear |
| Someone else says yes | Their face must match the task's owner, seen in the last minute, with nobody else there |
| The draft changes after you agreed | The exact text and address are frozen when the question is asked |
| Wrong address | Only typed addresses are used, and the LCD shows the address |
| Sent twice | Only one attempt is let through, even after a crash |
| Connection drops mid-send | Baxi says it isn't sure and asks you to check your Sent folder |
| An email with made-up facts | Drafts are checked for numbers, days and "I have finished" claims you never said, and you hear the draft first |
| An email goes out with "[your account number]" in it | An email with a blank is never sent. Baxi asks you for the missing part |
| A visitor asks the agent who owns the Sarvam account | The agent isn't told. Each session runs as a nameless end user ([SARVAM.md](SARVAM.md)) |
| Someone runs up a bill with emails | Each person gets 10 agent emails a day, counted online on the website, inside the daily spending limits |
| A web page gives a wrong address | The laptop page shows it for you to check. It is saved only when you press Save |
| The Sarvam agent does something you didn't ask for | It can only read, search and suggest. Baxi checks every answer, reads the times aloud, and books exactly those after your yes |
| The wrong event is deleted | Baxi names the event, day and time first. If the event changed meanwhile, it isn't deleted |
| Someone else opens your Baxi on the website | Google says who you are. What is stored is encrypted, and only the website's own key opens the database |
| The website calls a stranger | Only Indian mobiles, only after a press or a request, only a number ticked as your own, twice a day. "Stop calling me" blocks the number for good |
| Another website presses YES | The laptop page rejects requests from other sites |

Real email is off until `BAXI_SEND_EMAIL=on`.

## Private things

- **Changing people:** the first sight of another known face hides the screen, tasks and voice lines, and a yes stops
  counting. The laptop page also clears the last person's words and stops reading them aloud. An unknown
  face alone takes up to 4 seconds to do the same, because turning your head can also look "Unknown".
- **Faces:** pictures stay on the laptop. The page can show your webcam with names on it; that picture is only in memory, and only this laptop can open it.
- **Recognised once** (`run_on_laptop.py --face`): Baxi stays with the person it recognised until someone clicks **Change face** under the webcam
  picture. Click it before another person sits down, or Baxi treats them as the last one. It still notices an empty chair, and a second person
  beside you: then private things are hidden and a yes doesn't count. The Pi gets names and a count of unknown people. Get everyone's
  permission before training on their face.
- **What you're doing on the laptop:** off unless you start `laptop/activity.py`. It looks at the name of the window in front, turns it into
  one word there (`code`, `write`, `read`, `learn`, `meeting`, `fun`, `other`) and forgets the name. The Pi gets that word and how long nothing
  was touched. No pictures of the screen, no names, no typing. Baxi keeps only the current word, in memory, and drops it when you leave; if you drift
  during a session it notes the time, not what you were doing. None of it goes to Sarvam.
- **The Sarvam agent** gets the task, the page you shared and when you're free. It never gets your name, or what your events are. It may search the
  web for the topic. Baxi deletes the conversation afterwards.
- **Your other calendars** are only read, to see when you're busy and show your day. Baxi adds and deletes only in your main one.
- **Notices, speech and drafts** go to Sarvam when `BAXI_AI=sarvam`. Tell people that.
- **Shared files** go to Sarvam, which may keep them for up to 8 days. Baxi keeps only the words, in memory, until it restarts.
- **The diary** (water, mood, notes) stays on the Pi, and only its owner can open it.
- **The phone app** is off unless the `BAXI_APP_` settings are filled in. Then what you and Baxi say to each other is saved online, in Supabase, for your
  own login. That includes anything you tell it about your mood, health or documents. It's saved only while you are recognised and alone. Files, photos and sound are
  never uploaded. In the app you can delete chats or turn saving off. Whoever owns the Supabase project can open everyone's chats there, so tell people before they use it.
  What you write in your profile is given to Sarvam with your chats.
- **Tasks and drafts** are stored on the Pi without encryption. Anyone with the SD card can read them.
- **The laptop-to-Pi link is not encrypted.** Use your own Wi-Fi, not a public one.

## Never commit or share

`.env`, `*.env`, `key.txt`, `people.json`, Google token and client files, `baxi_face_model.npz`, face photos, the training notebook (it shows faces), `baxi.db`, `outbox/`.
`.gitignore` covers these, but it doesn't protect a zip file.
