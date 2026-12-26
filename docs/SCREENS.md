# LCD screens

320 x 240 pixels. Touch is optional ([WIRING_LCD.md](WIRING_LCD.md)). One thing at a time, in big text. The laptop page shows a live copy.

| Moment | Screen | `kind` |
| --- | --- | --- |
| You sit down | ![greeting](screens/1_greeting.png) | `greeting` |
| Working together | ![countdown](screens/2_countdown.png) | `countdown` |
| It asks why you're stuck | ![why](screens/3_why.png) | `why` |
| It needs your OK | ![confirm](screens/4_confirm.png) | `confirm` |
| It picked times, and asks before booking them | ![book](screens/13_book.png) | `confirm` |
| You finish a step | ![done](screens/5_done.png) | `done` |
| It's reading or preparing | ![working](screens/6_working.png) | `working` |
| Nothing going on, 15 seconds in every minute | ![clock](screens/7_clock.png) | `clock` |
| Your first time at the desk each day, when your list changes, and for 10 seconds each minute | ![today](screens/9_today.png) | `today` |
| You're busy on the laptop (optional) | ![doing](screens/10_doing.png) | `doing` |
| You left during a session | ![paused](screens/11_paused.png) | `paused` |
| You drifted during a session | ![drift](screens/12_drift.png) | `drift` |
| It calls you about a task | ![call](screens/14_call.png) | `call` |
| It takes your viva | ![viva](screens/15_viva.png) | `viva` |
| An event is about to start | ![reminder](screens/8_reminder.png) | `reminder` |
| Nothing going on | Baxi's animated face | `face` |

- The confirm screen also asks about dates, bookings, calendar changes, removing a task and "Did you finish?". For emails, it shows the real address.
- The ring turns green near the end.
- With company, only the face or the timer ring shows. The ring never shows the task.
- Long text shrinks first, and is cut with "..." only at the smallest size.

## Every screen changes with the person

![Afreen, Abhishek and Akshay](screens/each_person.png)

Baxi recognises who sat down, and everything follows them: their name, their own tasks, their language and
their colour. The eyes, the ring, the icons and a strip along the bottom use the colour. So do the
buttons, your own words and your name on the laptop page. The page itself always stays Baxi's orange.

- Baxi picks the colours in `people.json` order: blue, pink, yellow, violet, turquoise. After five people they repeat.
  To choose one, add `"colour": "#50b4ff"` to that person.
- YES stays green and NO stays red for everyone.
- Orange is Baxi's own colour. It means Baxi is not showing anyone's private things.
- **When someone else sits down,** the last person's screen is hidden at the first sight of the new face. The new
  person's screen comes after three matching looks, about 2 seconds later. If it was a mistake, the
  first person's screen comes straight back.

## Every language

![The same seven screens in 23 languages](screens/every_language.png)

Fixed words come from `words.py` (English, Hindi, Kannada) and `pi/baxi/screen_words.json` (the other twenty). Questions are translated when Baxi asks
them: the screen shows English for about a second, then changes. If a number or time got lost on the way, the English stays. The YES and NO buttons
always show words Baxi really accepts.

Indian letters join together, and Urdu and Kashmiri run from right to left, which needs the Raqm library and Noto fonts
([SETUP_PI.md](SETUP_PI.md)). If either is missing, Baxi draws English instead of broken letters.

**Code:** `pi/baxi/screens.py` draws, `pi/baxi/display.py` animates, `Assistant._show` chooses.
