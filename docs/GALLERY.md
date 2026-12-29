# Baxi in pictures

[Try the website](https://heybaxi.vercel.app/) · [Setup](../README.md#run-it-yourself) · [Robot screens](SCREENS.md)

[Website routes](#website-routes) · [New Year list](#from-one-sentence-to-two-tasks) · [Study tools](#study-from-a-page) · [Weekly report](#timer-and-weekly-report) · [Mobile website](#website-on-a-phone) · [Android app](#android-preview)

Open a picture to see it at full size. The DSA and chess example comes from a live guest session with a demo calendar. The other examples use sample data. The local practice screens illustrate the controls and use simulated answers.

## Website routes

Start at Home and choose **Look around first** or sign in with Google to open the workspace links.

| Page | Route | What to look for |
| --- | --- | --- |
| Home | [`/`](https://heybaxi.vercel.app/) | Sign in, enter as a guest or preview a language |
| Guide | [`/guide`](https://heybaxi.vercel.app/guide) | Sample prompts and setup help |
| Privacy | [`/privacy`](https://heybaxi.vercel.app/privacy) | What Baxi stores and shares |
| **Workspace** | **Requires a session** | |
| Baxi | [`/baxi`](https://heybaxi.vercel.app/baxi) | Talk, type, upload a page or start your list |
| Chats | [`/chats`](https://heybaxi.vercel.app/chats) | Reopen an earlier conversation |
| Profile | [`/start`](https://heybaxi.vercel.app/start) | Choose a language and personalise your desk |
| This week | [`/api/report`](https://heybaxi.vercel.app/api/report) | Review water, breaks, mood and notes |

## Getting in

| [Home](https://heybaxi.vercel.app/) | Guest desk |
| --- | --- |
| ![Sign in with Google or look around first](pictures/web/home.png) | ![The guest desk with Talk, typed input and the year-end list](pictures/web/desk.png) |

Choose a language on the homepage to preview the screen.

| English | Hindi | Kannada |
| --- | --- | --- |
| ![English greeting](pictures/web/en-IN.png) | ![Hindi greeting](pictures/web/hi-IN.png) | ![Kannada greeting](pictures/web/kn-IN.png) |

## From one sentence to two tasks

| 1. Open the year-end list | 2. Listen to the question |
| --- | --- |
| ![Clear my 2026 list button](pictures/web/year.png) | ![Baxi asks what you kept putting off](pictures/web/question.png) |
| **3. Say it or type it** | **4. Check the two tasks** |
| ![I kept skipping DSA and not learning chess](pictures/web/typed.png) | ![Two unfinished tasks, Practice DSA and Learn chess](pictures/web/list.png) |

![The website preparing the first task while both tasks remain open](pictures/web/result0.png)

The agent prepared a first page and six steps for data structures and algorithms (DSA). Baxi then asked about two study sessions. This screenshot stops at the question. Neither slot was booked.

| The offer | The full desk |
| --- | --- |
| ![Baxi offers two study sessions with Yes and No buttons](pictures/web/chat.png) | ![The same offer on the virtual robot and in chat](pictures/web/result4.png) |

### Finishing the list

In this separate practice session, the first task is to call the dentist. Saying **done** checks it off and brings up the next task. After the second **done**, both lists show two green ticks.

| Start ten minutes | Move to the next task |
| --- | --- |
| ![Call the dentist with the countdown running](pictures/web/focus.png) | ![One task done and a prompt to buy new shoes](pictures/web/next-task.png) |

![Both tasks checked off in the New Year list and Today](pictures/web/finished.png)

## Study from a page

Choose a PDF, Word file or photo under **Show Baxi a page**. This example uses a one-page assignment about database indexing. Choose **Take my viva** to practise answering questions or **Sum it up** to get a summary.

| 1. Choose a page | 2. Check the assignment |
| --- | --- |
| ![Use the camera or choose a file up to 4 MB](pictures/web/upload.png) | ![Database indexing PDF with quiz and summary buttons](pictures/web/document.png) |
| **3. Answer the first question** | **4. Read the feedback** |
| ![The viva asks what the report is about](pictures/web/quiz.png) | ![Practice feedback and a follow-up about the examples](pictures/web/feedback.png) |

## Timer and weekly report

Try *I had three glasses of water*, *My mood is 4* and *Start a timer for 10 minutes*. The countdown appears on Baxi's face. Open **This week** to see the water and mood entries together.

| Timer on the desk | This week |
| --- | --- |
| ![A ten-minute countdown after logging water and mood](pictures/web/timer.png) | ![Guest report showing three glasses and a mood of four out of five](pictures/web/week.png) |

## Finding your way back

| Chats | Profile |
| --- | --- |
| ![The year-end conversation and checklist in Chats](pictures/web/history.png) | ![Sam's profile with language and colour choices](pictures/web/profile.png) |
| **Google Calendar** | **[Guide](https://heybaxi.vercel.app/guide)** |
| ![New connections are paused pending Google verification](pictures/web/calendar.png) | ![The guide explains guest access, setup and sample prompts](pictures/web/guide.png) |

[Read the privacy page](https://heybaxi.vercel.app/privacy) for details on chat storage and connected services.

![Privacy page covering storage, external services and Google Calendar](pictures/web/privacy.png)

## Website on a phone

Use the bottom bar to switch between the desk, Chats, Profile and Guide. Tap the house icon to return to Home.

| Home | Baxi | Chats | Profile |
| --- | --- | --- | --- |
| ![Mobile sign-in and guest entry](pictures/web/mobile-home.png) | ![Talk, type or tap an example in a mobile browser](pictures/web/mobile-desk.png) | ![Guest chat about an internship email](pictures/web/mobile-chats.png) | ![Guest language settings](pictures/web/mobile-profile.png) |

## Android preview

The companion app shows conversations from the desk robot. The website has its own accounts and history. These screenshots use the Expo web preview at phone width with fictional chats.

| Choose a language | Read a viva | Review a draft | Manage chat saving |
| --- | --- | --- | --- |
| ![Language picker before sign-in](pictures/app/languages.png) | ![A follow-up question about cricket](pictures/app/viva.png) | ![Copy a draft or open it in an email app](pictures/app/draft.png) | ![Profile controls for saving chats and signing out](pictures/app/settings.png) |

[All 12 app screens](../phone_app/README.md#screen-tour) · [App overview](../phone_app/screens.png) · [Run the app with sample chats](../phone_app/README.md#local-preview)

## At the desk

| Touchscreen and presence sensor | A viva from uploaded notes |
| --- | --- |
| ![The LCD and Raspberry Pi on the desk](pictures/on_the_desk.jpg) | ![Baxi gives feedback on an answer](pictures/viva.jpg) |
| **Calendar confirmation** | **Phone call** |
| ![The robot asks before adding an event](pictures/asks_first.jpg) | ![A real phone call with an illustrated phone overlay](pictures/call.jpg) |

[Back to the project](../README.md)
