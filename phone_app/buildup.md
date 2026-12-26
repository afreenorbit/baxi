# Baxi app: the build plan

**Status: version 1 is built and works on a real Android phone, with real chats from the robot. Setup steps are in [README.md](README.md).**

## The idea

A native phone app for Baxi. You sign in and see two things: your own profile, and every conversation you've had with Baxi.
Afreen and Abhishek do the same on their phones. Nobody sees anyone else's.

You keep talking to Baxi at the desk as you do now. The app is where those talks are kept.

## The screens

### 1. Sign in
Baxi itself (it closes its eyes while you type your password), an email box, a password box and one button. There is no "create account", because only the three of you get in.

### 2. Baxi (the first screen after signing in)
Baxi's laptop page on a phone: the robot with its blinking eyes, "Hi Akshay", and the newest words of the talk you are having. New words appear within
about 15 seconds. Below it are the last few chats. There is no Talk button, because you talk to Baxi at the desk.

### 3. Chats
Like the ChatGPT sidebar, newest first:

```
  Baxi                         (A)

  TODAY
   Cricket viva
   Robotics meeting
  YESTERDAY
   Hello Baxi
  EARLIER
   Physics notes, 21 Dec

   Baxi       Chats       Profile
```

Pull down to refresh. Hold a chat to delete it.

### 4. One chat
The same bubbles as Baxi's laptop page: yours on the right, Baxi's on the left, with the time.
English, Hindi and Kannada all show properly.

### 5. Profile
- Name
- Age
- What I do (student, branch, year)
- What I'm working on now
- Anything Baxi should know about me
- **Save my chats**: on or off
- Change password, Delete all my chats, Sign out

**Look:** Baxi's orange, ink outlines and hand lettering, like its poster and laptop page, with the robot itself and its blinking eyes.

## What counts as one chat

- It starts when Baxi recognises you and you say something.
- It ends when you leave the desk or press New chat.
- Its title comes from what you talked about first. Fixed rules make it, so it costs no Sarvam credits.

## How it works

```
You talk to Baxi  ->  the Pi  ->  Supabase (online)  ->  your phone
Your profile      <-  the Pi  <-  Supabase           <-  your phone
```

- **The Pi** sends each message to Supabase. If the internet drops, it keeps the message and sends it later.
- **The phone** talks only to Supabase, so the app works from anywhere, even when Baxi is switched off.
- **Baxi reads your profile**, so it knows what you're working on. Those words then go to Sarvam along with your question.

## What is stored

| Table | What is in it |
|---|---|
| `profiles` | One row per person: name, age, what I do, working on, about me, save chats on or off |
| `sessions` | One row per chat: whose it is, title, when it started |
| `messages` | One row per bubble: which chat, who said it (you or Baxi), the words, the time |

**Never uploaded:** your PDFs and photos, face pictures, voice recordings, the Sarvam key, Google sign-ins.
If a chat talks about your notes, those words are in the chat.
The same goes for your mood, sleep or worries: if you say it to Baxi, it is in the chat. Today those words stay on the Pi or go only to Sarvam,
so this is a real change, and Baxi's safety page (`docs/SAFETY.md`) has to say so.

## Privacy

- **Supabase itself blocks the others.** Every table has a rule: you can only read and delete rows that are yours. Even a changed copy of the app couldn't get past it.
- **Public sign-up is switched off.** Only accounts made in the Supabase dashboard can sign in.
- **Baxi gets its own robot login.** It can read the three profiles and add chats, but it can't read chats back. No master key is put on the Pi or in the app.
- **Baxi saves a chat only when it knows who is talking and that person is alone.** This is the rule it already follows for private things.
- **One honest limit:** whoever owns the Supabase project can open the dashboard and see all the rows, including the others' chats. Afreen and Abhishek should know this before they sign in. That is why "Save my chats" can be turned off.

## What we use

| Part | Choice | Cost |
|---|---|---|
| App | Expo (React Native) | Free |
| Database and login | Supabase, Free plan (500 MB) | Free |
| Making the Android app file (APK) | Expo's online builder, so no Android Studio | Free, up to 15 Android builds |

- **Android only for now.** Putting it on an iPhone this way needs Apple's paid developer account ($99 a year).
- **Supabase pauses a free project after 1 week without use.** Open the app now and then while the judges are looking.

## Where the code goes

- `phone_app/`: the app and the Supabase setup files
- `pi/baxi/phone_app.py`: the small part of Baxi that sends chats. It stays off until its settings are filled in.

## Order of work

1. **Tables and privacy rules**, tested on this laptop: can Afreen's login read Akshay's chats? It must fail.
2. **The app's four screens**, with made-up chats first
3. **Baxi's side**: save chats, wait when offline, read the profile
4. **Tests**, all free, plus every test Baxi already has
5. **Your part**, with exact steps from me
6. **On the real robot**: talk to Baxi, then see that chat on your phone

## Your part

I can't do these for you, because they need your accounts and passwords:

1. Make a free Supabase account and a project
2. Paste in the setup file I give you, and switch off public sign-up
3. Make four logins: Akshay, Afreen, Abhishek and the robot
4. Put the project's address and its **publishable** key into the app's settings file, and the robot login into the Pi's settings file
5. Make a free Expo account and start the build
6. Install the app on your phone

Never paste passwords into a chat, a voice call or GitHub.

## Not in version 1

- Typing or talking to Baxi from the phone
- Notifications on the phone
- Your task list and calendar in the app
- Baxi remembering old chats when you talk to it (this uses a little Sarvam credit each time)
- Chats from before the app. Baxi never saved those, so they can't be brought back.

## Decided

1. Version 1 is for reading. Typing or talking from the phone can come later.
2. Sign-in is by email and password.
3. Android first, because an iPhone needs Apple's paid developer account.
