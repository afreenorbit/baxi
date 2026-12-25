"""Sends one approved email, or saves it to outbox/ in practice mode.

Returns "sent", "practice", "failed" (nothing went out) or "unknown" (the connection dropped at
the last moment, so nobody can be sure). Baxi never retries by itself.
"""
import os
import re
import smtplib
import ssl
import time
from email.message import EmailMessage
from email.utils import make_msgid

ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")


def valid_address(text):
    return bool(ADDRESS.fullmatch(text or "")) and len(text) <= 254


class Mailer:
    def __init__(self, settings, env=None, smtp=smtplib.SMTP_SSL):
        self.settings, self.env, self.smtp = settings, os.environ if env is None else env, smtp
        self.host = self.env.get("BAXI_SMTP_HOST", "smtp.gmail.com")

    def send(self, person, to, subject, body):
        if not valid_address(to):
            return "failed"
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = person.email or "practice@example.invalid", to, subject
        m.set_content(body)
        if not self.settings.send_email:
            box = self.settings.data_dir / "outbox"
            box.mkdir(parents=True, exist_ok=True)
            (box / f"{time.time_ns()}.eml").write_bytes(bytes(m))
            return "practice"
        password = self.env.get(person.password_env, "") if person.password_env else ""
        if not (valid_address(person.email) and password):
            print("Email not set up for this person")
            return "failed"
        m["Message-ID"] = make_msgid(domain=person.email.split("@")[1])
        handed_over = False
        try:
            with self.smtp(self.host, 465, timeout=20, context=ssl.create_default_context()) as s:
                s.login(person.email, password)
                handed_over = True
                s.send_message(m)
                handed_over = "accepted"
        except smtplib.SMTPServerDisconnected as e:
            print("Email problem:", type(e).__name__)
            return "sent" if handed_over == "accepted" else "unknown" if handed_over else "failed"
        except smtplib.SMTPException as e:   # the server clearly refused it
            print("Email refused:", type(e).__name__)
            return "sent" if handed_over == "accepted" else "failed"
        except OSError as e:
            print("Email problem:", type(e).__name__)
            return "sent" if handed_over == "accepted" else "unknown" if handed_over else "failed"
        return "sent"
