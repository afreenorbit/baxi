# Set up the Raspberry Pi

This assumes the older Baxi already ran on this Pi, with the LCD and presence sensor wired the same way
and the environment `~/baxi-venv`. If not, wire the LCD first ([WIRING_LCD.md](WIRING_LCD.md)), then run on the Pi:

```bash
python3 -m venv --system-site-packages ~/baxi-venv
```

## 1. Copy the code (laptop, PowerShell)

```powershell
cd "C:\Users\ADMIN\OneDrive\Desktop\Afreen\baxi_codes"
```

```powershell
scp -r pi baxi@baxi.local:/home/baxi/baxi2
```

If `/home/baxi/baxi2` already exists, use `scp -r pi/* baxi@baxi.local:/home/baxi/baxi2/` instead.

## Quick way: steps 2 to 4 in two commands (on the Pi)

```bash
bash ~/baxi2/setup_pi.sh
bash ~/baxi2/start_pi.sh
```

`setup_pi.sh` installs what's missing, makes the settings and a key, and never replaces settings you already have. Then give the laptop the same key
(laptop, PowerShell, in the main folder):

```powershell
scp baxi@baxi.local:.config/baxi/key.txt laptop\key.txt
```

The steps below do the same by hand.

## 2. Install (on the Pi)

```bash
sudo apt install -y fonts-noto-core libraqm0 libfribidi0
source ~/baxi-venv/bin/activate
pip install -r ~/baxi2/requirements.txt
```

## 3. Settings (on the Pi)

```bash
mkdir -p ~/.config/baxi ~/baxi2_data
cp ~/baxi2/baxi.env.example ~/.config/baxi/baxi2.env
chmod 600 ~/.config/baxi/baxi2.env
cp ~/baxi2/people.example.json ~/baxi2/people.json
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
nano ~/.config/baxi/baxi2.env
nano ~/baxi2/people.json
```

- Put the printed password after `BAXI_KEY=`. The laptop needs the same one.
- Keep `BAXI_AI=practice` and `BAXI_SEND_EMAIL=off` for now.
- In `people.json`, names must match the face model exactly: `Abhishek`, `Afreen`, `Akshay`. Only `language`
  is needed. Delete the email and calendar lines you don't use. To choose a screen colour, add `"colour": "#50b4ff"`.

## 4. Start

Stop the older Baxi first. Both use port 5000, the LCD and the sensor.

```bash
cd ~/baxi2 && source ~/baxi-venv/bin/activate
set -a; source ~/.config/baxi/baxi2.env; set +a
python baxi_server.py
```

You should see `Baxi is ready | AI: practice | email: practice`, and eyes on the LCD.

Check that every language can be drawn. It should say `23 of 23`:

```bash
python -m baxi.screens /tmp/screens
```

## 5. Optional extras

**Calendar.** Each person needs their own Google token, made with `laptop/authorize_google.py`
(see [GOOGLE_CALENDAR.md](GOOGLE_CALENDAR.md)). Put its path in `calendar_token`, then `chmod 600` the file.

**Real email.** For Gmail, make an app password in your Google account. Put it after the name used in
`password_env`, such as `BAXI_MAIL_AFREEN=`, and set `BAXI_SEND_EMAIL=on`. Send the first one to yourself.

**Sarvam.** See [SARVAM.md](SARVAM.md).

**Start by itself.** Only after everything works by hand:

```bash
sudo cp ~/baxi2/baxi2.service.example /etc/systemd/system/baxi2.service
sudo systemctl daemon-reload && sudo systemctl enable --now baxi2
journalctl -u baxi2 -f
```

**Microphone and speaker on the Pi.** When they work, `pi_audio.py` ([PI_MICROPHONE.md](PI_MICROPHONE.md)) can replace the laptop page for voice.
It needs `BAXI_KEY` in its environment. Don't run both at once, or they'll take each other's lines.

## Problems

| You see | Try |
| --- | --- |
| `LCD not available` | Check the wiring and SPI. The laptop page still shows the screen |
| `only this computer can connect` | `BAXI_KEY` is empty, or the settings weren't loaded |
| English on the LCD instead of your language | Repeat the `apt install` line |
| `Address already in use` | The older Baxi is still running |
