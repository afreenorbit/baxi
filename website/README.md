# Baxi's website

Baxi for anyone with a browser: sign in with Google, pick a language, connect a calendar and talk. It runs the same program as the robot.
What a visitor sees and can do is on the site's own Guide page (`ui/guide.html`).

## Try it on your computer

```powershell
.\.venv\Scripts\pip install -r requirements-demo.txt
```
```powershell
.\.venv\Scripts\python website\server.py
```

Open http://localhost:7870 and press **Look around first**. This needs no keys and costs nothing. Everything is forgotten when you stop it.
For real Sarvam, put `BAXI_AI=sarvam` in `.env`.

## Put your own online

You need free accounts at [Supabase](https://supabase.com), [Vercel](https://vercel.com) and [Google Cloud](https://console.cloud.google.com), and a
[Sarvam](https://dashboard.sarvam.ai) key. Every setting goes into `.env`, which is never pushed.

### 1. The database

1. In Supabase, open **SQL Editor**, paste all of [setup.sql](setup.sql) and press **Run**. Supabase warns about "destructive operations": the file
   contains functions that delete, for people who delete their account.
2. Make two long random keys. Run this twice, and put the results after `BAXI_WEB_KEY=` and `BAXI_WEB_SECRET=`:
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. The database only keeps a fingerprint of the first key. This prints the line to run in the SQL Editor:
   ```powershell
   .\.venv\Scripts\python website\put_online.py --key
   ```
4. Press **Connect** in Supabase. Copy the project's address into `BAXI_WEB_SUPABASE_URL=` and the **publishable** key into `BAXI_WEB_SUPABASE_KEY=`.

**Never change `BAXI_WEB_SECRET` later.** It locks everyone's data, and without it nobody's Baxi can be opened again.

### 2. Google sign-in

1. In [Google Cloud](https://console.cloud.google.com), choose your project and enable the **Google Calendar API**.
2. **Google Auth Platform > Branding**: name `Baxi`, your email, and your site's address, with `/privacy` for the privacy policy.
3. **Clients > Create client > Web application.** Under **Authorised redirect URIs** add both:
   - `https://YOUR-NAME.vercel.app/google/back`
   - `http://localhost:7870/google/back`
4. Copy the client ID and the secret into `GOOGLE_CLIENT_ID=` and `GOOGLE_CLIENT_SECRET=`.
5. **Audience > Publish app.** Otherwise only your test users can sign in, and Google disconnects them every 7 days.

Until Google has checked the app, people who connect a calendar see "Google hasn't verified this app", and at most 100 people can do so.
Signing in without a calendar has neither problem.

### 3. Calls (optional)

[docs/VOICE_AGENT.md](../docs/VOICE_AGENT.md) sets up the voice agent and the rented number. The website uses the same `SARVAM_VOICE_…` and
`SARVAM_PHONE_…` lines.

### 4. Vercel

```powershell
npm i -g vercel
```
```powershell
.\.venv\Scripts\python website\put_online.py --name YOUR-NAME
```

It lets you sign in to Vercel, sends the settings and puts the site online. Run it again after you change something, or with `--settings` when
only `.env` changed. Vercel builds [Dockerfile.vercel](../Dockerfile.vercel). [vercel.json](../vercel.json) runs it in Mumbai, close to Sarvam.

To put every push online by itself, open the project on Vercel, then **Settings > Git**, and connect your GitHub repository.

## Limits

| Setting | Usual | What it limits |
| --- | --- | --- |
| `BAXI_PERSON_RUPEES` | 50 | Sarvam for one person, a day |
| `BAXI_GUEST_RUPEES` | 8 | Sarvam for one guest |
| `BAXI_SITE_RUPEES` | 500 | Sarvam for everyone together, a day |
| `BAXI_EMAILS_A_DAY` | 10 | Emails the Sarvam agent writes for one person, a day. After that Baxi writes simpler ones |
| `BAXI_CALLS_A_DAY` | 2 | Phone calls for one person, and to one number |
| `BAXI_CALLS_EVERYONE` | 40 | Phone calls for everyone together, a day |
| `BAXI_GUESTS_A_DAY` | 60 | New guests a day |
| `BAXI_GUESTS_EACH` | 15 | New guests a day from one connection |

The website never sends an email. The draft stays on the page and in Chats, with **Copy** and **Open in my email app**.

Baxi calls only Indian mobiles, only when asked, and only a number its owner ticked as their own. "Stop calling me", said in a call, blocks that number
on the whole website, for good.

## How it works

- `server.py`: the pages, signing in, and one Baxi for each person. `one_baxi.py` is one person's Baxi, with their own calendar, tasks and limits.
- A Baxi sleeps 45 seconds after its page is closed. It is saved every few seconds, and wakes up where it was, even in another copy of the website.
  Only one copy may run it at a time, so nothing is booked twice.
- `cloud.py` encrypts everything personal before it goes to Supabase. Supabase can see how many people and chats there are, but not who or what.
- The website and the phone app share a Supabase project but no tables. An account here is not an account in the app.
- Yes and no work as on the robot: fixed words, never a guess ([docs/SAFETY.md](../docs/SAFETY.md)).

Tests: `python -m pytest -q tests/test_website.py`
