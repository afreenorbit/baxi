# Baxi's website

[Open Baxi](https://heybaxi.vercel.app/) · [User guide](https://heybaxi.vercel.app/guide) · [Server setup](#put-your-own-online) · [Limits](#limits)

New guest workspaces stay saved until deleted in Profile. The browser cookie renews for a year on return. Apply setup.sql before deploying the server. Google sign-in opens a separate personal workspace. New Google Calendar connections are paused pending verification. Use the demo calendar to try planning without changing real events.

[Website routes](../docs/GALLERY.md#website-routes) · [Finish a list](../docs/GALLERY.md#finishing-the-list) · [Upload and quiz](../docs/GALLERY.md#study-from-a-page) · [Mobile screens](../docs/GALLERY.md#website-on-a-phone)

## Try it on your computer

Use Python 3.11 or newer. From the repository root in PowerShell, create the virtual environment once and install the server dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-demo.txt
$env:BAXI_AI = "practice"
.\.venv\Scripts\python website\server.py
```

Open [localhost:7870](http://localhost:7870) and choose **Look around first**. Type **Start a timer for 2 minutes**. With a clean checkout the server uses in-memory storage and forgets the session when stopped. An existing Supabase configuration still enables persistence in practice mode.

For a local-only server that ignores saved settings, run this from the root instead of the last command.

```powershell
.\.venv\Scripts\python -c "from website.server import create_site, from_env; from waitress import serve; serve(create_site(from_env({})), host='127.0.0.1', port=7870, threads=32, send_bytes=1)"
```

For real inference, set `SARVAM_API_KEY` and `BAXI_AI=sarvam` in your private configuration and start the normal server in a new terminal. Real requests spend credits.

## Put your own online

You need free accounts at [Supabase](https://supabase.com), [Vercel](https://vercel.com) and [Google Cloud](https://console.cloud.google.com), and a
[Sarvam](https://dashboard.sarvam.ai) key. Use a private `.env` in the repository root. If you do not already have one, copy `.env.example` and set `SARVAM_API_KEY`. Keep secrets out of Git. The deployment helper enables paid Sarvam calls on the published server.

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

1. In [Google Cloud](https://console.cloud.google.com), choose your project. Basic sign-in uses identity and email. The Calendar API is only needed for real calendars.
2. **Google Auth Platform > Branding**: name `Baxi`, your email, and your site's address, with `/privacy` for the privacy policy.
3. **Clients > Create client > Web application.** Under **Authorised redirect URIs** add both:
   - `https://YOUR-NAME.vercel.app/google/back`
   - `http://localhost:7870/google/back`
4. Copy the client ID and the secret into `GOOGLE_CLIENT_ID=` and `GOOGLE_CLIENT_SECRET=`.
5. Choose the intended audience for your OAuth app. For a test deployment, add your testers in Google Auth Platform. Check that the callback URL matches the deployed domain exactly.

The Profile screen disables **Connect my calendar** for new connections. Existing connections can be disconnected. Google sign-in and demo calendars work independently of this setting.

### 3. Calls (optional)

[docs/VOICE_AGENT.md](../docs/VOICE_AGENT.md) sets up the voice agent and the rented number. The website uses the same `SARVAM_VOICE_…` and
`SARVAM_PHONE_…` lines.

### 4. Vercel

Install Node.js and npm. Run these from the repository root. Replace YOUR-NAME with the project name used for the Google callback. The helper uploads production settings and deploys the server to that project.

```powershell
npm i -g vercel
```
```powershell
.\.venv\Scripts\python website\put_online.py --name YOUR-NAME
```

It lets you sign in to Vercel, sends the settings and puts the site online. Run it again after you change something, or with `--settings` when
only `.env` changed. Vercel builds [Dockerfile.vercel](../Dockerfile.vercel). [vercel.json](../vercel.json) runs it in Mumbai, close to Sarvam.

To put every push online by itself, open the project on Vercel, then **Settings > Git**, and connect your GitHub repository.

## Check the deployment

1. Open the homepage in a fresh browser and choose **Look around first**. Type a sample task and check the response and spending indicator.
2. Return via **Home**. Check that **Sign in with Google** and **Continue as guest** are both available.
3. With a test account, complete setup and return to **Chats** after reloading. Guest tasks should stay separate.
4. If guest mode fails, check the Supabase schema and key fingerprint. If Google rejects the redirect, compare the full HTTPS callback with the URL configured for the OAuth client.

## Usage report

Run [usage.sql](usage.sql) in Supabase SQL Editor. Guest starts count daily quota reservations, including any that failed to save. One person can start several guest sessions. Use signed_up for current Google accounts. Tracked totals include rows present when tracking began and subsequent activity, even after deletion. Earlier deleted messages cannot be reconstructed from guest counts.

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
