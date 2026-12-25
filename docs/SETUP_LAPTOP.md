# Set up the laptop

The laptop recognises faces, and lends Baxi its microphone and speaker. Do [SETUP_PI.md](SETUP_PI.md) first.

## 1. Install once (PowerShell)

```powershell
cd "C:\Users\ADMIN\OneDrive\Desktop\Afreen\baxi_codes"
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
