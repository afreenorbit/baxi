"""Puts Baxi's website on Vercel, with the settings from .env. You sign in to Vercel yourself; no value is ever shown.

    python website/put_online.py                    settings and code
    python website/put_online.py --settings         only the settings, then it starts again with them
    python website/put_online.py --key              prints the line that tells Supabase about BAXI_WEB_KEY
    python website/put_online.py --name my-baxi     another address: my-baxi.vercel.app
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pi"))
from baxi.config import read_env_file  # noqa: E402

NEEDED = ("SARVAM_API_KEY", "BAXI_WEB_SUPABASE_URL", "BAXI_WEB_SUPABASE_KEY", "BAXI_WEB_KEY", "BAXI_WEB_SECRET")
MORE = {"GOOGLE_CLIENT_ID": "Google sign-in", "GOOGLE_CLIENT_SECRET": "Google sign-in", "SARVAM_VOICE_KEY": "calls", "SARVAM_VOICE_ORG": "calls", "SARVAM_VOICE_WORKSPACE": "calls",
        "SARVAM_VOICE_AGENT": "calls", "SARVAM_VOICE_VERSION": "calls", "SARVAM_PHONE_CONNECTION": "phone calls", "SARVAM_PHONE_NUMBER": "phone calls",
        **{n: "" for n in ("BAXI_PERSON_RUPEES", "BAXI_GUEST_RUPEES", "BAXI_SITE_RUPEES", "BAXI_EMAILS_A_DAY", "BAXI_CALLS_A_DAY", "BAXI_CALLS_EVERYONE", "BAXI_GUESTS_A_DAY", "BAXI_GUESTS_EACH")}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--name", default="heybaxi", help="the project, and the first part of the address")
    p.add_argument("--settings", action="store_true", help="send only the settings")
    p.add_argument("--key", action="store_true", help="only print the line for Supabase's SQL Editor. It holds a fingerprint, not the key")
    args = p.parse_args()
    read_env_file()
    if args.key:
        key = os.environ.get("BAXI_WEB_KEY", "").strip()
        return print(f"insert into baxi_web.key values ('{hashlib.sha256(key.encode()).hexdigest()}');" if key else "Put BAXI_WEB_KEY in .env first")
    program = shutil.which("vercel")
    if not program:
        raise SystemExit("Install Vercel's program first:  npm i -g vercel")

    def vercel(*words, **how):
        return subprocess.run([program, *words, "--cwd", str(ROOT)], **how).returncode == 0

    def quietly(*words, value=None):
        """For the small steps. Vercel's program may not ask anything here, because nobody would see the question."""
        try:
            return vercel(*words, "--non-interactive", input=value or b"", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        except subprocess.TimeoutExpired:
            return False

    missing = [n for n in NEEDED if not os.environ.get(n, "").strip()]
    if missing:
        raise SystemExit("Put these in .env first: " + ", ".join(missing) + ". See website/README.md")
    without = sorted({what for n, what in MORE.items() if what and not os.environ.get(n, "").strip()})
    if without:
        print("Not set up yet, so these stay off:", ", ".join(without))

    if not quietly("whoami"):
        print("Sign in to Vercel. Your browser opens, or open the link it prints.", flush=True)
        if not vercel("login"):
            raise SystemExit("You aren't signed in to Vercel. Run this again.")
    print("Opening the project on Vercel...", flush=True)
    quietly("project", "add", args.name)           # it may be there already
    ignore = ROOT / ".gitignore"
    ours = ignore.read_bytes()
    linked = quietly("link", "--project", args.name, "--yes")
    ignore.write_bytes(ours)                                # Vercel's program adds lines that are there already, and that would stop a push
    if not linked:
        raise SystemExit(f"Vercel couldn't open a project called {args.name}. Try --name with another name.")
    quietly("project", "update", args.name, "--framework", "container", "--yes")      # Dockerfile.vercel usually says this by itself

    settings = {"BAXI_AI": "sarvam", **{n: os.environ[n].strip() for n in (*NEEDED, *MORE) if os.environ.get(n, "").strip()}}
    for i, (n, value) in enumerate(settings.items(), 1):
        print(f"Sending setting {i} of {len(settings)}: {n}", flush=True)
        if not quietly("env", "add", n, "production", "--sensitive", "--force", "--yes", value=value.encode()):
            raise SystemExit(f"Vercel didn't take {n}. Nothing was put online. Run this again.")
    print(f"{len(settings)} settings are on Vercel: {', '.join(settings)}", flush=True)

    print("Building and starting it. This takes a few minutes.", flush=True)
    if not vercel("deploy", "--prod", "--yes", *(["--force", "--with-cache"] if args.settings else [])):
        raise SystemExit("It didn't go online. The lines above say why.")
    print(f"\nOnline. Your address should be https://{args.name}.vercel.app (the lines above show the real one).")
    print(f"For Google sign-in, allow this address in your Google client: https://{args.name}.vercel.app/google/back")


if __name__ == "__main__":
    main()
