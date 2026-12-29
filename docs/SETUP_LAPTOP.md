# Set up the laptop

The laptop recognises faces, and lends Baxi its microphone and speaker.

- **No robot?** [Try it without a robot](#try-it-without-a-robot).
- **Have one?** Do [SETUP_PI.md](SETUP_PI.md) first, then start at step 1.

## Try it without a robot

`run_on_laptop.py` plays both the robot and the laptop on one computer. From the `baxi` folder, after [getting the code](../README.md#1-get-the-code), run these. It opens [localhost:8765](http://localhost:8765).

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
| `--language ta-IN` | Starts in Tamil. [All the codes](LANGUAGES.md) |
| `--rupees 20` | Lets it spend more |
| `--face` | Your webcam decides who is there. Needs [your own face model](../face_training/) |
| `--calendar` | Your real Google Calendar, after [connecting it](GOOGLE_CALENDAR.md) |

### All the settings

They go in `.env`, which is never pushed. Practice mode needs no key. Real Sarvam inference needs the first setting.

| Setting | What it turns on | How to get it |
| --- | --- | --- |
| `SARVAM_API_KEY` | Everything Sarvam does, except calls | [dashboard.sarvam.ai](https://dashboard.sarvam.ai) |
| `SARVAM_VOICE_KEY`, `_ORG`, `_WORKSPACE`, `_AGENT`, `_VERSION` | Calls on the page | [docs/VOICE_AGENT.md](VOICE_AGENT.md) |
| `SARVAM_PHONE_CONNECTION`, `SARVAM_PHONE_NUMBER` | Calls to your real phone | [Rent a number](VOICE_AGENT.md#your-own-phone) |
| `BAXI_PHONE_YOURNAME` | Whose phone rings | Your own number, like +919876543210 |
| `BAXI_WEB_…`, `GOOGLE_CLIENT_…` | Your own copy of the website | [website/README.md](../website/README.md) |

To see the screens change, type one of these in the same window and press Enter: a name such as `Akshay`, `nobody`, `doing fun 60`,
or `day 2030-01-07 09:00` to jump ahead. To check every Sarvam product and language (about ₹5): `.\.venv\Scripts\python check_sarvam.py`

## 1. Install once (PowerShell)

```powershell
git clone https://github.com/afreenorbit/baxi
cd baxi
```

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\pip install -r laptop\requirements.txt
```

Make a file called `key.txt` in the `laptop` folder holding only the `BAXI_KEY` value from the Pi. Don't share it.

## 2. Start

Camera, page and speaker on the laptop, everything else on the Pi:

```powershell
.\.venv\Scripts\python laptop\talk_app.py --face
```

Or, with the face program in a window of its own:

```powershell
powershell -ExecutionPolicy Bypass -File .\laptop\start_laptop.ps1
```

Add `-Activity` to also tell Baxi one word about what you're doing, such as `code` or `fun`. To see what it would say without sending
anything: `.\.venv\Scripts\python laptop\activity.py --show`. What it does and doesn't see is in [SAFETY.md](SAFETY.md).

If `baxi.local` isn't found, add the Pi's address: `-Pi http://10.0.0.5:5000` (run `hostname -I` on the Pi).

Two things open:

- **Baxi's eyes:** the webcam window. The yellow line should say "Baxi sees: Afreen". Press `n` to photograph a
  notice and `q` to quit.
- **The Baxi page:** `http://localhost:8765`. Press Talk (or Space) and speak; it sends when you stop. Or type.

To open that page by itself whenever Baxi sees someone it knows, run `python laptop\talk_app.py --wait`.

## Problems

| You see | Try |
| --- | --- |
| "can't reach Baxi" | Same Wi-Fi? Is the server running? Use the Pi's number address |
| "wrong key" | `key.txt` must match `BAXI_KEY` exactly |
| It calls you Unknown | Better light. Then add photos and retrain. `python laptop\face_to_pi.py --threshold 0.45` is looser, but may let a stranger through |
| Wrong camera | `python laptop\face_to_pi.py --camera 1` |
| No sound at first | Click the page once. Browsers block sound until you do |
