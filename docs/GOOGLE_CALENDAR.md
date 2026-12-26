# Connect Google Calendar to BAXI

This is for the robot and `run_on_laptop.py`. On the website, people press **Connect my calendar** instead; its Google setup is in
[website/README.md](../website/README.md#2-google-sign-in).

You only do this once. Google changes its menu names now and then, so look for the closest match.

## 1. Create BAXI's Google access (about 10 minutes)
1. Go to console.cloud.google.com and create a project called `BAXI`.
2. Search for **Google Calendar API** and click **Enable**.
3. Open **Google Auth Platform** (or **APIs & Services > OAuth consent screen**) and click **Get started**.
   App name `BAXI`, your email as support and contact, audience **External**.
4. Under **Audience**, click **Publish app**. Without this, Google signs BAXI out every 7 days.
5. Under **Clients**, click **Create client**, choose **Desktop app**, name it `BAXI`, and create it.
6. Click **Download JSON** and save it as:
   `laptop\google_client.json` in this project

## 2. Sign in, on the laptop (PowerShell)
```powershell
.\.venv\Scripts\pip install google-auth-oauthlib
```
```powershell
.\.venv\Scripts\python laptop\authorize_google.py --person Afreen
```
Do this once for each person, with the name Baxi knows them by. They sign in with **their own** Google account, and it's saved as
`laptop\google_token_Afreen.json`. When Baxi recognises a face, it uses that person's calendar and nobody else's.

**If someone isn't with you,** add `--link`. It prints a link they open on their own phone. After allowing it they land on a page that
can't be opened; they send you that page's whole address within a few minutes, and you paste it into the window. While the app is in Testing,
their email must be under **Test users**. Tell them what they are agreeing to: this laptop will be able to see, add and delete their events.

On "Google hasn't verified this app", click **Advanced**, then **Go to BAXI**. This is your own app.
Tick **both** permissions: seeing and changing events, and seeing the list of your calendars. With the second one, Baxi also looks at your other
ticked calendars, such as classes or contests, before it says you're free. It only ever adds to your main calendar.
If you signed in before Baxi could do this, run the same command once more. Until then it uses your main calendar only.

To try it on this computer: `.\.venv\Scripts\python run_on_laptop.py --real --calendar --face`. The webcam decides
who is there, and the page shows what it sees. Without `--face`, type a name to switch. Type `day 2030-01-07 09:00` in that window
to jump ahead and see what Baxi does on that day.

## 3. Give it to Baxi

On the laptop, in the project folder:
```powershell
scp laptop\google_token_Afreen.json baxi@baxi.local:/home/baxi/baxi2_data/
```
On the Pi, with Baxi stopped:
```bash
~/baxi-venv/bin/python ~/baxi2/connect_calendar.py Afreen
```
It tries the sign-in and only then uses it. (Baxi also finds the file by itself when it starts, and says whose calendar is connected.) Reminders come 20 and 5 minutes before an event, and when it starts. Each person needs their own
token. Start Baxi and ask "what's on my calendar today?".

Then delete the `google_token` files and `google_client.json` from the laptop. They work like passwords.
To disconnect Baxi later, remove its access at myaccount.google.com/permissions.
