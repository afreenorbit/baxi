#!/usr/bin/env bash
# Sets up Baxi on the Raspberry Pi. Safe to run again: it never replaces settings you already have.
#     bash ~/baxi2/setup_pi.sh
# It changes no boot or display settings, and doesn't touch the older Baxi in ~/baxi.
set -e
cd "$(dirname "$0")"
umask 077                                  # settings are readable only by you
conf=~/.config/baxi; env=$conf/baxi2.env

echo "1/4  Letters for Hindi and Kannada"
sudo apt-get install -y fonts-noto-core libraqm0 libfribidi0 </dev/null || echo "     Skipped. Baxi will use English on its screen for now."

echo "2/4  Python packages (a few minutes)"
[ -d ~/baxi-venv ] || python3 -m venv --system-site-packages ~/baxi-venv
~/baxi-venv/bin/pip install -q -r requirements.txt

echo "3/4  Settings"
mkdir -p "$conf" ~/baxi2_data
[ -f "$env" ] || cp baxi.env.example "$env"
if grep -q '^BAXI_KEY=$' "$env"; then
    sed -i "s|^BAXI_KEY=\$|BAXI_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')|" "$env"
fi
chmod 600 "$env"
sed -n 's/^BAXI_KEY=//p' "$env" > "$conf/key.txt"      # the laptop needs a copy of this file
# Everyone starts in English. Baxi still answers in the language it hears.
[ -f people.json ] || printf '{\n  "Afreen": {"language": "en-IN"},\n  "Abhishek": {"language": "en-IN"},\n  "Akshay": {"language": "en-IN"}\n}\n' > people.json

echo "4/4  Checking"
~/baxi-venv/bin/python -c "import baxi_server; print('     Baxi can start.')"
echo "Ready. Start it with:  bash ~/baxi2/start_pi.sh"
