# Microphone on the Pi

Normally the laptop page is Baxi's microphone and speaker. When a USB microphone such as the M305 works on the Pi, `pi_audio.py` can
replace it. **Run only one of them**, or they'll take each other's lines. A microphone has no sound output: without a USB speaker,
replies appear as text.

## The easy way: the Pi listens, the laptop talks

`start_pi.sh` starts this by itself when a USB microphone is plugged in. On the laptop, run
`.\.venv\Scripts\python laptop\talk_app.py --face`. Nothing else is needed; the sections below are for a speaker on the Pi.

- The mic opens for 10 seconds after everything Baxi says to you, so a conversation or viva needs no buttons. **Talk** (or a touch on the LCD) opens it too.
- After that it listens only for **"hello"** or **"Baxi"**, in the language that person chose, while someone it knows is there alone: "Baxi, who won the final?" works in one go. What it hears
  then goes to Sarvam to be checked, and is dropped if it wasn't for Baxi. After four such times it rests for a minute. `BAXI_WAKE=off` in
  `baxi2.env` turns this off.
- Your turn ends after 5 quiet seconds, so a pause to think never cuts you off. To send at once, press **Send** on the page or touch the LCD.
  For quicker answers: `BAXI_SILENCE=3 bash ~/baxi2/start_pi.sh`.
- It is shut while Baxi talks, so it doesn't hear itself, and while nobody it knows is there. Sound is sent on only while it's open.
- Noise without words gets no answer. After two in a row the mic shuts until you press Talk.

**Code:** `pi/baxi/mic.py` (when it's open), `pi/pi_audio.py --laptop` (cuts out your turn), `/mic` and `/pi_talk` in `baxi_server.py`.

## 1. Find it

Plug it into a USB port on the Pi, then:

```bash
sudo apt install -y alsa-utils
arecord -l
```

If it says `card 2: Device` and `device 0`, its name is `plughw:CARD=Device,DEV=0`. Use your own card's name below.

## 2. Test it

```bash
cd ~/baxi2
python3 pi_audio.py --input 'plughw:CARD=Device,DEV=0' --record-test ~/mic-test.wav
```

Speak once, then pause. If it never notices you, try `--threshold 300`. If noise sets it off, try `--threshold 1000`.

## 3. Use it

Start Baxi ([SETUP_PI.md](SETUP_PI.md)), then in a second window:

```bash
cd ~/baxi2
set -a; source ~/.config/baxi/baxi2.env; set +a
python3 pi_audio.py --input 'plughw:CARD=Device,DEV=0'
```

Speak, then pause for a second. You should see `You: ...` and `BAXI: ...`. Stop it with Ctrl+C.

## 4. Add a speaker

Use a USB speaker with its own sound card. Find its name with `aplay -l`, start quietly, and add `--output`:

```bash
python3 pi_audio.py --input 'plughw:CARD=Device,DEV=0' --output 'plughw:CARD=Speaker,DEV=0'
```

Keep `speaker.enabled` as `false` in `hardware_settings.json`, or everything plays twice.
