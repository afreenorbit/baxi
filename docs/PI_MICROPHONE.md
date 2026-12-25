# Microphone on the Pi

Normally the laptop page is Baxi's microphone and speaker. When a USB microphone such as the M305 works on the Pi, `pi_audio.py` can
replace it. **Run only one of them**, or they'll take each other's lines. A microphone has no sound output: without a USB speaker,
replies appear as text.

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
