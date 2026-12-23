**English** · [Français](README.fr.md)

# HAPPY

**A personal AI assistant for your PC. You talk to it, it acts, and nothing irreversible happens without your "yes".**

HAPPY answers by voice or text, remembers what matters to you, keeps your calendar and tasks, and controls your computer. It also helps you study, finds out why your PC is slow, builds small apps and follows you on your phone. For bigger jobs it writes a plan, waits for your approval, then runs it step by step. HAPPY speaks French; English and three more languages arrive with version 10.2.

> **Project status: active development.** HAPPY is a personal project by a French software development student (BTS SIO). It is built and used on Windows. Expect rough edges and frequent changes.

![HAPPY asking for permission before it reads a folder](docs/images/conversation.jpg)
<sub>Desktop screenshots use sample data.</sub>

**[Download for Windows](https://github.com/flomuet2006/happy_release/releases/latest)** · [Everything it does](#what-happy-can-do) · [What is new](#what-is-new) · [Run from source](#run-from-source) · [Limits](#known-limits) · [User guide (French)](GUIDE_HAPPY.html)

## What HAPPY can do

92 capabilities, sorted by area. Click an area to open it. You speak normally, there are no commands to learn.

<sub><sup>10.1</sup> and <sup>10.2</sup>: needs at least that version. The [releases page](https://github.com/flomuet2006/happy_release/releases) shows the one the installer gives you today. <sup>installer only</sup>: not in this repository, see [what differs](#installer-and-source-what-differs).</sub>

<p align="center"><img src="docs/images/journee.jpg" width="49%" alt="The day: classes, calendar and what is due"> <img src="docs/images/revision.jpg" width="49%" alt="Flashcards built from a course"></p>

<details open>
<summary><b>Talk to it</b>: wake word, natural offline voices, speaker recognition, five languages</summary>

| | |
|---|---|
| **Wake word** | It waits for its name, then listens. |
| **Natural offline voices** | Piper and Kokoro run on your PC, no Internet needed. |
| **On-device listening** | Optional: Whisper or Parakeet transcribes on the PC, so your audio stays there. |
| **Natural conversation** | Interrupt it mid-sentence: it stops and answers the new request. |
| **Knows who is speaking** | Each person teaches HAPPY their voice; it switches to the right profile. |
| **Five languages** <sup>10.2</sup> | French, English, Spanish, German and Japanese, on screen and by voice. The last three are machine-translated and partly reviewed. |
| **Welcome home** | One sentence or two claps: your routine, the time, the weather and your mail. |
| **Personality** | Set its humour, from plain to very sarcastic. |

</details>

<details open>
<summary><b>Run your day</b>: morning briefing, calendar, reminders, tasks, shopping list, timers, weekly review</summary>

| | |
|---|---|
| **Morning briefing** | Weather, classes, appointments and what is due, when you first sit down. |
| **Calendar and reminders** | At an exact time, repeating if you want, kept after a restart. |
| **All your calendars** | Google, Apple and Outlook calendars join your classes on one timeline. |
| **Spots appointments** | Mention an exam on Thursday and it offers to add it. Nothing is added without your yes. |
| **Tasks, notes, shopping** | Lists you fill by voice. |
| **Timers and Pomodoro** | Work and break cycles; HAPPY keeps quiet while you work. |
| **Weather, news, currencies** | A direct answer. |
| **Weekly review** | Time spent, focus sessions, finished tasks and the ones dragging on. |

</details>

<details open>
<summary><b>Study</b>: questions about your courses, quizzes, flashcards, lecture notes, timetable, portfolio</summary>

| | |
|---|---|
| **Ask your documents** | PDF, Word, PowerPoint, Excel or a photo of an exercise, with the pages it read. |
| **Quizzes and flashcards** | Built from your course. What you miss comes back more often. |
| **Live lecture notes** | It listens, writes, then prepares a revision sheet. Ask the teacher first. |
| **YouTube summaries** | A summary or a sheet, from the subtitles. |
| **Timetable** | An iCal link from your school tool. It warns you when a class is cancelled or moved. |
| **EcoleDirecte homework and grades** | Evening reminders and new grades from this French school platform. Two-factor login is not supported yet. |
| **Diagrams** | UML and data models drawn in the answer, ready for Word. |
| **Explainer videos** <sup>10.2</sup> | Paste a course, get an animated video. You approve each scene before export. |
| **Student portfolio** | A full site for the French BTS SIO diploma, with its E5 summary table. |

</details>

<details>
<summary><b>Control your PC</b>: apps, windows, files, selected text, screen reading, routines</summary>

| | |
|---|---|
| **Apps and windows** | Open, close, snap left or right. |
| **Find a file** | By name or by what is inside it. |
| **Work on selected text** | Fix, summarise or translate it, in any app. |
| **Read your screen** | A cryptic error message? It reads it and explains. |
| **Sound, brightness, music** | Volume, brightness, pause, next track. |
| **Pick up where you left off** | Reopens your apps and documents, each window in place. |
| **Routines** | Several actions in one sentence, or at a set time. |
| **Tells you when it is done** | The end of a download, an export or a calculation. |

</details>

<details>
<summary><b>Look after your PC</b>: live scanner, explained crashes, repairs, drivers, Boost mode</summary>

| | |
|---|---|
| **Live scanner** | CPU, GPU, memory, disk: what slows what, second by second. |
| **Explained crashes** | Blue screens and crashes from the last 30 days, with the likely cause. |
| **Safe repairs** | A fixed, reviewed list. You tick, you approve, then it measures the result. |
| **Automatic upkeep** | Does risk-free cleaning by itself, asks for the rest. |
| **Drivers** | From Windows Update and Microsoft, plus HP on HP machines. It prepares, you authorise. |
| **Boost mode** | Gives priority to the running game, then puts everything back. |
| **Benchmark** | Tests disk, CPU and memory, compared with your earlier runs. |

</details>

<details>
<summary><b>Hand it a job</b>: plans, background tasks, research, web browsing, price watching</summary>

| | |
|---|---|
| **Multi-step plans** | It shows you the steps. Nothing starts without your approval. |
| **Background tasks** | It works while you play or study, and stops before any sensitive action. |
| **Research missions** <sup>installer only</sup> | Reads several sites, cross-checks, then delivers a sourced report. |
| **Web agent** <sup>installer only</sup> | Browses in a separate window while you watch. Never a password, never a payment. |
| **Page watch** | A price, a result, a release: it keeps checking and alerts you. |
| **Watch this for me** | Your own rules on disk space, battery, mail or calendar. |
| **Scheduled requests** | A question asked for you every day. |
| **Skills** | A plan that worked becomes a recipe you can run again. |

</details>

<details>
<summary><b>Create and code</b>: Mini-apps, code workshop, images, charts, GitHub, projects</summary>

| | |
|---|---|
| **Mini-apps** | Describe it, HAPPY writes the app and opens it. Then ask for changes. |
| **Apps tested before opening** <sup>10.2</sup> | It tries the app, fixes what breaks, and says so plainly when it cannot. |
| **Code workshop** | Reads your project, explains it, fixes it, extends it. |
| **Images** | A logo, a poster, an illustration, saved in your documents. |
| **Calculations and charts** | A small isolated Python program analyses your spreadsheet and draws the chart. |
| **GitHub** <sup>10.1</sup> | Reviews, documents and publishes your projects, always after your yes. |
| **All your projects** <sup>10.2</sup> | As cards, a board or a timeline, with due dates. |

</details>

<details>
<summary><b>Remember you</b>: editable memories, searchable conversations, knowledge folder, profiles</summary>

| | |
|---|---|
| **Memories** | You see them, edit them, delete them. |
| **Constellation** | A 3D map of what it remembers, by theme. |
| **Searchable conversations** | Looks through your past exchanges. |
| **Knowledge folder** | Drop a file in it and HAPPY uses it from then on. |
| **Standing instructions** | Your rules, applied to every answer. |
| **One profile per person** | Separate memory and conversation for each. |
| **Learns from mistakes** | At night it reviews the day and suggests improvements. You accept or refuse. |

</details>

<details>
<summary><b>On your phone</b>: app linked to the PC, notifications, live PC screen, Telegram, Discord</summary>

| | |
|---|---|
| **App linked to your PC** <sup>installer only</sup> | Same conversation and memory, even away from home. The PC must be on. |
| **Photos and documents** <sup>installer only</sup> | Take a picture of an exercise and ask. |
| **Notifications** <sup>installer only</sup> | Reminders, timers and alerts, even with the app closed. |
| **Live PC screen** <sup>installer only</sup> | See what is happening on your PC from your phone. |
| **Remote control** <sup>installer only</sup> | Music, volume, locking the PC. |
| **Remote wake** <sup>installer only</sup> | Turn the PC screen back on from the app. |
| **Telegram and Discord** | Message your HAPPY privately. It only answers you. |

</details>

<details>
<summary><b>Connect your services</b>: Gmail, Google Calendar, WhatsApp, Discord, Instagram, Spotify, smart home, MCP tools</summary>

| | |
|---|---|
| **Gmail and email** | Searches, reads and drafts. Sending waits for your yes. |
| **WhatsApp** | The message opens already written. You press Enter. |
| **Discord and Instagram** | Prepares the post, shows it, and waits for your approval. |
| **Spotify** | Your playlists by voice, with a Premium account. |
| **Smart home** | Lights, heating and shutters through Home Assistant. It never unlocks a door. |
| **MCP tools** | Notion, databases, scientific search: a catalogue to plug in. |
| **Linked to other AIs** | An AI such as Claude can read your HAPPY calendar, if you turn it on. |

</details>

<details>
<summary><b>See it big</b>: satellite globe, places near you, 3D objects, gestures, five moods</summary>

| | |
|---|---|
| **Globe with relief** | From space down to the mountain, in satellite imagery. |
| **Places near you** | A pharmacy, station or shop, shown on the globe. |
| **3D objects in your hands** | Grab, turn and enlarge your models in front of the webcam. |
| **Gesture control** | Pause, volume or silence with one gesture. Images never leave the PC. |
| **Floating panel** | Time, weather and your conversation, on top of your windows. |
| **Five life modes** <sup>10.2</sup> | Personal, Work, Focus, Silence, Night: colours, sounds and answering style. |
| **Restful light theme** <sup>10.2</sup> | A soft blue-grey, with a high-contrast option. |

</details>

<details>
<summary><b>Stay in control</b>: your yes, encrypted keys, PC protection, choice of AI, backups</summary>

| | |
|---|---|
| **Your yes first** | Sending, publishing, deleting or shutting down waits for you. |
| **Action log** <sup>10.2</sup> | What it did, refused or missed, with the time. |
| **Encrypted keys** <sup>10.1</sup> | All your keys in a vault tied to your Windows account. |
| **Security protocol** | Someone touches your PC? A photo on your Telegram, and the session locks. |
| **Face recognition** | Opens your profile. The face print stays on the PC. |
| **Several AI services** | Groq, Gemini, Mistral, OpenRouter and more. When one hits its limit, another takes over. |
| **AI on your PC** | An optional local model through Ollama. |
| **Backups** | Weekly and automatic. You can roll back. |
| **Several PCs** | Two linked PCs share memories, tasks and calendar, with no server in between. |

</details>

<p align="center"><img src="docs/images/documents.jpg" width="49%" alt="Asking a question about a PDF"> <img src="docs/images/memoire.jpg" width="49%" alt="The memory map"></p>
<p align="center"><img src="docs/images/scanner.jpg" width="49%" alt="Live PC scanner"> <img src="docs/images/globe.jpg" width="49%" alt="The 3D globe"></p>
<p align="center"><img src="docs/images/modes.jpg" width="98%" alt="Four of the five modes in version 10.2: Work, Focus, Night and Silence"></p>
<p align="center"><img src="docs/images/gestes.jpg" width="49%" alt="Gestures recognised by the webcam"> <img src="docs/images/video.jpg" width="49%" alt="A scene from an explainer video, version 10.2"></p>

<!-- nouveautes:debut -->
## What is new

<!-- nouveautes:v 10.2 3c6ff171aa -->
### 10.2 · Five life modes, a restful light theme, and HAPPY in five languages

- Personal, Work, Focus, Silence and Night each have their own colours, fonts, sounds and home screen, on the PC and on the phone.
- Each mode can be adjusted in Settings › Modes: colours, fonts, volume, brightness, notifications, answer length.
- The light theme is redone: a soft blue-grey, with no glaring white.
- High contrast helps you read in full sunlight.
- HAPPY is available in French, English, Spanish, German and Japanese: Settings › General › Language.
- Two hand claps are recognised from across the room.
- Gesture control: five essential gestures, a detection area you set with your hand, a ring that fills before the action, and the list of gestures in Settings › System.
- Action log: what HAPPY did, refused or missed, with the time, in Activity.

<details><summary>And 14 more</summary>

- The AI page shows in one place the services, their state, the model, what you used today and what is left at Groq.
- Projects: all your projects in one place, as cards, a list, a status board or a timeline, with a due date and a note.
- Projects and the Workshop share the same bar: all projects, files, editor, open project.
- Saying "update the repository on GitHub" also adds the new features to the README, in French and in English.
- An unknown face is offered its own profile.
- "HAPPY creates the key" opens the service's page, creates the key, tests it and stores it (Groq, Gemini, OpenRouter, NVIDIA, DeepSeek).
- A "Camera active" light comes on whenever HAPPY uses the webcam (gestures, face, hologram, PC protection) and goes off when it releases it.
- The floating panel is easier to read on top of your windows: larger text, a compact size, and transparency that disappears as soon as HAPPY listens or answers.
- The core, the floating panel and the hologram show the real voice level, the gesture you are holding and the action performed.
- Explainer videos on any subject, or from a course you paste: HAPPY writes the script and shows you every scene.
- These videos come in vertical (TikTok, Reels) and 16:9 landscape (presentations), in three styles, in the five languages, with the voice you choose.
- A natural male voice for these videos (calm, deep or livelier), free and running on your PC: "Install" under the video settings, then "Listen to the voice" to choose.
- An app created by HAPPY is tried out before it is shown to you.
- The hologram lowers its sharpness before losing smoothness, and calms down when nobody touches it.

</details>

<!-- nouveautes:v 10.1 8202eb652e -->
### 10.1 · GitHub, background tasks and first steps on macOS and Linux

- HAPPY can analyse, document and publish your GitHub repositories, always after your "yes".
- You can hand it a background job and follow its progress.
- HAPPY runs from source on macOS and Linux (experimental).
- AI page: a "Disconnect" button for each service.
- Settings › System › Backup: a button removes readable keys from your old backups.

<!-- nouveautes:fin -->

## You stay in control

These rules are enforced in the code, not just written in a prompt:

- Sending an email, publishing, deleting or shutting down the PC requires your explicit "yes". The AI has no tool to approve itself.
- An approved plan is frozen: the AI cannot add or change steps while it runs.
- Web pages, emails and documents are treated as data, never as orders.
- PC repairs come from a fixed, reviewed list. The AI never writes repair scripts.
- An unrecognised voice only gets risk-free tools.

**What leaves your PC:** HAPPY uses online AI services (Groq by default). Your requests, and the content needed to answer them, are sent to the service you connected. Settings, memory and API keys are stored on your PC. On Windows, keys, face prints and voice prints are encrypted with your account; elsewhere they are in a file only you can read. A local model through Ollama is optional and off by default.

## Install on Windows 10 or 11

The [short guide](documentation/GUIDE_COURT.md) (in French) fits on one page: install, set up, use.

1. Download `Happy-Setup.exe` from the [latest release](https://github.com/flomuet2006/happy_release/releases/latest) and run it.
2. Create a free API key at [console.groq.com/keys](https://console.groq.com/keys).
3. The setup assistant asks for your name, the key, your microphone and a voice.

Each release includes a SHA-256 checksum so you can check the file.

## Run from source

You need Python 3.10 to 3.12.

**Windows**

```bat
git clone https://github.com/flomuet2006/Happy_framework.git
cd Happy_framework
pip install -r requirements.txt
python happy_web.py
```

**macOS and Linux (experimental)**

```bash
./installer.sh
./lancer_happy.sh
```

Modules in `requirements-options.txt` are optional. If one is missing, only the matching feature is turned off.

## Installer and source: what differs

This repository contains the core of HAPPY. The installer, published in [happy_release](https://github.com/flomuet2006/happy_release), is the full version.

| | This repository | Windows installer |
|---|:-:|:-:|
| Voice, memory, plans, background tasks, PC control, connections | ✅ | ✅ |
| Phone app | ❌ | ✅ |
| Agent that browses the web on its own | ❌ | ✅ |
| Autonomous research missions | ❌ | ✅ |

Those three modules are private (`happy_mobile.py`, `happy_cerveau_agent.py`, `happy_missions.py`). A few large third-party files are also left out, so diagrams and in-browser hand tracking need the installer. For the same reasons, `build_web.bat` cannot build the installer from this repository alone.

The source can be ahead of the installer. For example, the GitHub features arrived with version 10.1, so an older installer does not have them. The [releases page](https://github.com/flomuet2006/happy_release/releases) shows the current installer.

<p align="center"><img src="docs/images/telephone.jpg" width="240" alt="The phone app, full version only"></p>

## Known limits

- From version 10.2, the interface, listening and answers are available in French, English, Spanish, German and Japanese. The last three are machine-translated and partly reviewed. Speech depends on the voices installed on your PC.
- Free AI services have daily quotas. HAPPY switches to another connected service when one is exhausted, but answers can slow down or fail.
- Like any AI assistant, it can misunderstand or be wrong. Check anything important.
- macOS and Linux support is recent. It is tested with simulated systems, not yet on a real Mac.
- EcoleDirecte (French school platform): two-factor login is not supported yet, so homework and grades will not load on accounts that require it.
- The phone app goes through your PC, which must stay on.
- PC diagnosis and repairs, drivers and Windows Hello are Windows only.

## Under the hood

Python core with one module per feature, each loaded independently so that one failure does not stop the rest. The interface is HTML, CSS and JavaScript in a pywebview window, with three.js for 3D.

```bash
python tests/lancer.py
```

The repository has more than 90 test suites. About 70 run here with simulated AI services, and the others are skipped because they need a private module or the Internet. GitHub Actions runs them on Windows at every push.

Version history: [`CHANGELOG.md`](CHANGELOG.md) (French).

## License

[GNU AGPL v3](LICENSE) for the code in this repository. If you distribute a modified version or offer it as an online service, you must publish its source under the same license. A commercial license is available on request through the [author's GitHub profile](https://github.com/flomuet2006).

By opening a pull request, you agree that your contribution is published under the AGPL v3 and may also be offered under the commercial license.

Third-party code and credits: [`LICENCES_TIERCES.md`](LICENCES_TIERCES.md).

Copyright (C) 2026 Florian Muet
