# The public demo

The full website, with sign-in, calendars, calls and past chats, is in [website/](../website/README.md). This page is about the smaller demo.

`public_demo.py` puts Baxi on a web page that anyone can open. It is the robot's own program, without the robot.

| On the robot | On the public page |
| --- | --- |
| The webcam recognises you | "Guest" is always there, alone. Each browser gets a Baxi of its own, and can't see another's |
| Your Google Calendar | A pretend calendar in memory. The page says so |
| Emails, if you turn them on | Never sent |
| Phone calls | None |
| ₹20 a conversation, ₹60 a day | ₹8 a visitor and ₹150 a day for everyone together (`BAXI_VISITOR_RUPEES`, `BAXI_DEMO_RUPEES`). "New chat" gives nothing extra |
| Everything stays on the Pi | Deleted about 20 minutes after the visitor leaves |

At most 40 visitors at once, and 12 new ones an hour from one address. The daily total is kept in memory, so it starts again if the program restarts.
Keep only as many credits in the Sarvam account as you can afford to lose.

## Try it here

```powershell
.\.venv\Scripts\pip install -r requirements-demo.txt
.\.venv\Scripts\python public_demo.py
```

That is practice mode, on http://localhost:7860.

## Put it online

Any host that runs a `Dockerfile` as **one** always-on program works. Serverless hosts such as Vercel don't, because the visitors are kept in memory. The [website](../website/README.md) does run there.

1. Give it this folder.
2. In the host's own secrets page, add `SARVAM_API_KEY`. Never put it in a file here.
3. Set `BAXI_AI` to `sarvam`. Without it the page runs in practice mode, and says so.

Don't add the phone or voice-agent settings. The page ignores them, but they don't belong there.
