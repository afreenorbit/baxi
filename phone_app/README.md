# Baxi app

Your talks with Baxi, on your phone. Sign in and see your own chats and profile, nobody else's.
The idea and the choices behind it are in [buildup.md](buildup.md).

The Android app is a preview for provisioned robot users. Public release is planned. An installed build needs a login from the Supabase project configured in that build. Website accounts are separate.

## Screen tour

[Sign in](#sign-in-and-language) · [Baxi and Chats](#baxi-and-chats) · [Open a conversation](#open-a-conversation) · [Profile](#profile) · [Run the preview](#local-preview)

These are the Android companion's screens in the Expo web preview at phone width. They use a local database with fictional conversations. The app uses tabs and a back button. Website routes such as `/chats` are separate.

### Sign-in and language

Tap **Change** below the sign-in button to pick a language before entering your account details.

| Sign in | Language picker | Hindi | Kannada |
| --- | --- | --- | --- |
| ![Email and password fields](../docs/pictures/app/sign-in.png) | ![Language choices with English selected](../docs/pictures/app/languages.png) | ![Hindi sign-in form](../docs/pictures/app/sign-hindi.png) | ![Kannada sign-in form](../docs/pictures/app/sign-kannada.png) |

### Baxi and Chats

**Whole chat** opens the latest conversation. The **Chats** tab groups older ones by day. Open any row and use the back arrow to return.

| Baxi tab | Whole chat | Chats tab |
| --- | --- | --- |
| ![The most recent conversation on the home tab](../docs/pictures/app/home.png) | ![A cricket viva with a follow-up question](../docs/pictures/app/viva.png) | ![Recent and earlier chats grouped by date](../docs/pictures/app/chats.png) |

### Open a conversation

The robot's saved messages can include a draft or an earlier calendar exchange. **Copy** takes the draft text. **Open in my email app** lets you review the message before sending it yourself. The meeting shown here is a sample transcript.

| Email draft | Meeting confirmation | Kannada conversation |
| --- | --- | --- |
| ![Request for a lab report extension with Copy and Open in my email app](../docs/pictures/app/draft.png) | ![A sample robot conversation about a robotics meeting](../docs/pictures/app/meeting.png) | ![An earlier conversation in Kannada](../docs/pictures/app/kannada.png) |

### Profile

Choose the language Baxi should speak and tell it what you are working on. Scroll down for chat saving and account controls. Turning off **Save my chats** stops new messages from being saved. Existing conversations stay available until you delete them.

| Personalisation | Chat and account controls |
| --- | --- |
| <img src="../docs/pictures/app/profile.png" width="300" alt="Profile language, name and current work"> | <img src="../docs/pictures/app/settings.png" width="300" alt="Save my chats switch, change password and sign out"> |

## Local preview

Use Node.js and npm. From the repository root, start the sample database in one PowerShell window.

```powershell
cd phone_app
npm ci
node tests/fake_supabase.mjs
```

In a second PowerShell window, also starting at the repository root, open the Expo web preview.

```powershell
cd phone_app
$env:EXPO_PUBLIC_TEST_URL = "http://127.0.0.1:54999"
npx expo start --web --localhost
```

Use the sample login in [the local fixture](tests/fake_supabase.mjs) under the constants for Akshay and the test password. Open **Cricket viva** in **Chats**. These conversations are fictional. Closing the database process resets the sample data. Close both terminals before making a real build so the local test URL stays out of it.

## Using an installed build

1. Sign in with the account provided for your robot. Choose a language on the sign-in page or in **Profile**.
2. Turn on **Save my chats** if you want the robot to sync conversations. Your account must match the person mapped on the Pi.
3. Open **Baxi** for the latest conversation or **Chats** for previous ones. Use **Profile** to update your preferences.
4. If you manage the installation, follow [Making a new version](#making-a-new-version) to distribute an updated APK. No public store link is available yet.

# Setting it up

Do these once, in order. Supabase and Expo sometimes move their buttons, so a name may look a little different.
**Type passwords only into Supabase, Expo, the app and the Pi. Never into a chat, a call or GitHub.**

## 1. Make the Supabase project

1. Go to https://supabase.com and make a free account.
2. Press **New project**. Name: `baxi`. Region: Mumbai, if it is offered. Let it make a database password and keep it safe.
3. Wait until the project is ready.

## 2. Make the tables

1. Open **SQL Editor** on the left.
2. Open `supabase\setup.sql` from this folder in Notepad, copy all of it, paste it there and press **Run**.
3. If it warns that the query is destructive, that is expected: it replaces its own rules. Continue.

You should see: **Baxi's tables are ready.**

## 3. Close public sign-up

**Authentication > Sign In / Providers**: switch off **Allow new users to sign up**, and save.

## 4. Make four logins

This example uses the three people in our robot setup. For another household, adapt the names and addresses in the mapping SQL to the people your robot recognises. Keep the robot account separate.

**Authentication > Users > Add user > Create new user**, with **Auto Confirm User** ticked:

- one each for Akshay, Afreen and Abhishek, with their own emails
- one for the robot. It needs its own email that no person uses, such as `robot@example.com`, and a long password. No mail is ever sent to it.

Give each person only their own sign-in details privately. They can change it in the app under Profile.

## 5. Say who is who

In **SQL Editor**, paste `supabase\people.sql`, change the four emails there, and press **Run**.

You should see four lines: Akshay, Afreen, Abhishek and the robot are ready.

## 6. Connect the app

Press **Connect** at the top of the project. Copy the **Project URL** and the **Publishable key** into `src\settings.ts`:

```powershell
notepad phone_app\src\settings.ts
```

These two are safe to be public. A key that starts with `sb_secret_` is not: never put it here.

## 7. Make the app for Android

Make a free account at https://expo.dev, then run these on the laptop, one at a time. `app.json` holds the id of our own Expo project: with another account,
take out its `extra` part first, and Expo makes a new one.

```powershell
cd phone_app
npm ci
```
```powershell
$env:EAS_NO_VCS = "1"
```
```powershell
npx eas-cli@latest login
```
```powershell
npx eas-cli@latest build -p android --profile phone
```

Say **yes** when it asks to create the project and to make a new Android keystore. It then waits in a queue and builds online.
At the end it shows a link and a QR code. Open it on the phone, download the app and install it. Android asks you to allow installing from the browser.

Share the build link only with your intended testers. This is an internal APK distribution.

## 8. Connect Baxi

Copy the new `pi` folder to the Pi, as in [SETUP_PI.md](../docs/SETUP_PI.md).

On the Pi, open its settings:

```bash
nano ~/.config/baxi/baxi2.env
```

Add these four lines at the bottom and fill them in. Keep the quotes around the password, and don't use a `'` inside it.

```
BAXI_APP_URL=https://YOUR-PROJECT.supabase.co
BAXI_APP_KEY=sb_publishable_YOUR-KEY
BAXI_APP_EMAIL=robot@example.com
BAXI_APP_PASSWORD='the robot password'
```

Save with Ctrl+O, Enter, then Ctrl+X. Start Baxi:

```bash
bash ~/baxi2/start_pi.sh
```

You should see: **Phone app: on.** Talk to Baxi, then open the app. The chat appears within about 15 seconds.

# Making a new version

A change in this folder reaches the phones only after a new build. Each one counts towards Expo's free Android builds, so collect a few changes first.

Build with the **same Expo account** as before. The new app then installs over the old one; with another account, everyone has to remove the old one first.

Run these one at a time, from the `baxi` folder:

```powershell
git pull
```
```powershell
cd phone_app
```
```powershell
npm install
```
```powershell
notepad src\settings.ts
```

Check that your real address and key are there, not `YOUR-PROJECT`. The copy on GitHub has only placeholders, and an app built from it can't connect.

```powershell
npx eas-cli@latest whoami
```

If it says "Not logged in", run `npx eas-cli@latest login`. Then:

```powershell
$env:EAS_NO_VCS = "1"
```
```powershell
npx eas-cli@latest build -p android --profile phone
```

Send the link it shows at the end to everyone. Try it on one phone first.

# If something is wrong

| You see | Do this |
|---|---|
| "This app isn't connected yet" in the app | Step 6, then build again (step 7) |
| "Baxi doesn't know this login yet" in the app | Step 5 for that email |
| "Supabase refused the robot's email, password or key" on the Pi | Check the four lines from step 8 |
| "this login isn't the robot" on the Pi | Step 5 for the robot's email |
| "the tables aren't there yet" on the Pi | Step 2 |
| "can't reach Supabase" on the Pi | Check the internet. If the project is paused, open it on supabase.com and restore it. The chats wait on the Pi |
| No chats, and no message | Is **Save my chats** on? Baxi also saves nothing while it sees a second person |

# For whoever changes the code

Run these from `phone_app`:

```powershell
npm install
npm test
npm run check
```

- **Email drafts:** a message that begins with ✉ is a draft from Baxi (`letter()` in `pi/baxi/phone_app.py`). `src/letter.ts` reads it, and the app shows it with
  **Copy** and **Open in my email app**. The app never sends it. This needs no new tables.
- **Languages:** the app is in all 23, picked on the sign-in page or in Profile. Baxi then speaks it too. If your database is older than this, run
  `setup.sql` once more: it adds one column and deletes nothing. Until then the app still changes, but Baxi isn't told.
- `npm test` runs the real `setup.sql` in a small PostgreSQL on this computer and checks that nobody can reach anyone else's rows. No account is needed.
- `node tests/fake_supabase.mjs` starts a stand-in for Supabase with made-up chats.
- The look is in `src/ui.tsx`. `robot.png`, `logo.png` and the icons in `assets` are pictures of the drawings in `laptop/ui/index.html`, so change them together. The lettering is Shantell Sans; its open licence is in `assets/fonts`.
- Baxi's side is [pi/baxi/phone_app.py](../pi/baxi/phone_app.py). The two meet in `baxi_save` and `baxi_profiles` in `setup.sql`.
