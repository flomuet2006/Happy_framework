**English** · [Français](README.fr.md)

# HAPPY

**A personal AI assistant for your PC. You talk to it, it acts, and nothing irreversible happens without your "yes".**

HAPPY answers by voice or text, remembers what matters to you, keeps your calendar and tasks, and controls your computer. It also helps you study, finds out why your PC is slow, builds small apps and follows you on your phone. For bigger jobs it writes a plan, waits for your approval, then runs it step by step. HAPPY speaks French; English and three more languages arrive with version 10.2.

> **Project status: active development.** HAPPY is a personal project by a French software development student (BTS SIO). It is built and used on Windows. Expect rough edges and frequent changes.

![HAPPY asking for permission before it reads a folder](docs/images/conversation.jpg)
<sub>Desktop screenshots use sample data.</sub>

**[Download for Windows, Mac or Linux](https://github.com/flomuet2006/happy_release/releases/latest)** · [At a glance](#at-a-glance) · [Highlights](#highlights) · [Everything it does](#what-happy-can-do) · [What is new](#what-is-new) · [Run from source](#run-from-source) · [Limits](#known-limits) · [User guide (French)](GUIDE_HAPPY.html)

## At a glance

I'm Florian Muet, a student in **BTS SIO, SLAM track** (a two-year French diploma in IT, software development track). HAPPY is my personal project: an assistant for Windows that people can install and use every day.

- **Technologies**: Python, HTML, CSS, JavaScript, three.js, AI APIs, the MCP protocol, automated tests with GitHub Actions.
- **How I built it**: the idea and a first, very small base are mine. I then developed HAPPY with AI, used as a tool: I decide what it should do, I try it on my PC and I have the problems fixed.

**Three things to look at in the code**

1. [`happy_registre.py`](happy_registre.py): a risky action requested by the AI waits for the user's “yes”, and the AI cannot grant it to itself.
2. [`happy_python_isole.py`](happy_python_isole.py): code written by the AI runs in a separate process, with limited time and access.
3. [`happy_passerelle.py`](happy_passerelle.py): when an AI service is saturated, the same request goes to the next one.

**[Architecture and technical choices](docs/ARCHITECTURE.en.md)**: a diagram, where to find what, and the reason for each choice.

## Highlights

### An agent that acts for you on your PC

<img src="docs/images/agent.jpg" width="100%" alt="A beam of light links HAPPY to the line of code it is fixing, and a question waits for an answer before sending">
<sub>Staged with an example. The interface is shown in French.</sub>

“Take over and fix the rounding in this code”: HAPPY reads the window, chooses the steps, then clicks and types while you watch. It also writes in Word, PowerPoint and Excel. It asks for your “yes” before sending, paying or deleting, never types in a password field, and stops when you press Esc.

### 3D models found online, or created on request

<img src="docs/images/modeles3d.jpg" width="100%" alt="A search for a knight's helmet shows free 3D models with their author and licence">

“Find me a 3D model of a knight's helmet”: HAPPY searches more than 260,000 free models, credits the author and installs it as a hologram. You can turn it with your hands and take it apart piece by piece. “Create a 3D rocket with four fins” builds a new one, ready to export for a 3D printer.

### HAPPY introduces itself

<img src="docs/images/presentation.webp" width="100%" alt="Animated extracts from the introduction: mail, PC, apps, GitHub">

“Happy, introduce yourself”: a full-screen introduction, with its own voice and music. “Make the video of your introduction” exports it as an MP4.

<sub>These three need version 10.2. The search through 260,000 models is not in this repository: when running from source, a free Sketchfab key replaces it.</sub>

<!-- nouveautes:debut -->
## What is new

<!-- nouveautes:v 10.2 d1061059a5 -->
### 10.2 · 3D holograms, HAPPY works in your apps, five lifestyles and five languages

- The hologram becomes a real module: “Hologram” in the menu, with your collection of 3D models, a rotating preview and a single bar to request what you want.
- Request a 3D model, HAPPY installs it: “find me a 3D model of a dragon”.
- HAPPY also creates its own models: “create a 3D rocket with four fins”.
- Any model is disassembled and annotated like the armors.
- HAPPY can act in your windows, with mouse and keyboard: “take the hand and fix the rounding in this code”, “click Next”, “type hello in this window”.
- “Open Word and explain the OSI model to me”: HAPPY opens Word and writes the explanation before your eyes, with real headings, lists and tables.
- “Happy, introduce yourself”: HAPPY presents itself in full screen, like in a movie.
- “Make me a point”: the core transforms according to what HAPPY tells you.

<details><summary>And 43 more</summary>

- HAPPY speaks everywhere with a new natural male voice (Pocket TTS), generated on your PC: a real French narrator in French, a British voice in English.
- “Give me everything you have on Iron Man” gathers your models on the showcase, then searches the Internet to add up to eight free ones, arriving one by one.
- With a free Sketchfab account, HAPPY also searches live among the newest models: paste your key in Hologram › Sketchfab, cameras, folder and fluidity.
- HAPPY truly analyses a character or armor before cutting it: it detects the head, arms, each finger, torso and legs by calculation, without your AI, and gives each piece its proper name.
- Mark II and Mark VII: 175 pieces, each with its proper name (each finger, mask, visor, forearm).
- The webcam sees your hands in a dark room: HAPPY removes grain and brightens the image before looking for your hands (hologram and gesture control).
- The showcase: your entire collection in holograms on illuminated bases.
- Hologram models look better: solid, luminous volumes instead of wires, transparent shells, and your files also disassemble when they have multiple pieces.
- Personal, Work, Concentration, Silence and Night each have their own colors, fonts, sounds and home screen, on PC and phone.
- Each mode is configured in Settings › Modes: colors, fonts, volume, brightness, notifications, answer length.
- The light theme is redone: a soft bluish‑gray, without blinding white.
- “Enhanced contrast” helps reading in full sunlight.
- HAPPY exists in French, English, Spanish, German and Japanese: Settings › General › Language.
- Two hand claps are recognized from the other side of the room.
- Gesture control: five essential gestures, a detection zone adjustable with your hand, a ring that fills before the action, and the gesture list in Settings › System.
- Action log: what HAPPY did, refused or missed, with timestamp, in “Activity”.
- My AI shows in the same place the services, status, model, what you used today and what remains on Groq.
- Projects: all your projects in one place, as cards, list, table by status or timeline, with a deadline and a note.
- Projects and the Workshop share the same bar: all projects, files, editor, open project.
- “Update the repository on GitHub” also adds the new items to the README, in French and English.
- Before a push to GitHub, HAPPY runs the project’s tests itself, on a copy of what will be sent.
- An unknown face is offered its own profile.
- “HAPPY creates the key” opens the service page, creates the key, tests it and stores it (Groq, Gemini, OpenRouter, NVIDIA, DeepSeek).
- A “Camera active” indicator lights up as soon as HAPPY uses the webcam (gestures, face, hologram, PC protection) and turns off when it releases it.
- The HUD is more readable over your windows: larger text, compact size, and transparency that disappears as soon as HAPPY listens or replies.
- The HUD can shrink to a small Ark reactor placed on the desk: Settings › System › HUD Shape, or “HUD reactor”.
- All PC applications: HAPPY also finds Steam and Epic games, Desktop shortcuts and portable apps, even if the name is misheard or only described (“open my video‑editing software”).
- When HAPPY doesn’t know, it searches the Internet, using the Groq key only if no search key is set.
- “Tell me what is written on the screen”: HAPPY reads the exact text of your window, even if its own window is in front.
- It also manages an application that was not prepared for it: “open Paint and take the red brush”.
- It asks for your “yes” before sending, publishing, paying, deleting, installing or launching a command, and never types into a password or credit‑card field.
- The core, the HUD and the hologram show the true voice level, the gesture you are holding and the action performed.
- Explanatory videos on any topic, or from a lesson you paste: HAPPY writes the script and shows you each scene.
- These videos exist in vertical (TikTok, Reels) and landscape 16:9 (presentations), in three styles, in the five languages, with the voice of your choice.
- Natural voice for these videos, free and on your PC: “Install” under video settings, then “Listen to voice”.
- An app created by HAPPY is tested before being shown.
- “Happy, are you there?” lights up the holographic workshop.
- In the workshop, with the hands: one plier rotates the model, two pliers enlarge it, a closed fist moves it (or picks up a spaced piece), two fists separate the pieces, and an open hand drops everything.
- A real conversation: HAPPY takes into account everything that has just been said, including its announcements and instant replies, and reacts to a remark (“makes sense, I’m on vacation”) instead of asking what it means.
- “HOLIDAYS” or a public holiday in EcoleDirecte is no longer announced as a 0‑hour class.
- The presentation is downloaded as video: say “Make the video of your presentation”, or go to Settings › Audio.
- The holographic armor is more readable and requires half the GPU workload.
- The hologram lowers its sharpness before losing fluidity, and calms down

</details>

<!-- nouveautes:v 10.1 8202eb652e -->
### 10.1 · GitHub, background tasks and first steps on macOS and Linux

- HAPPY can analyse, document and publish your GitHub repositories, always after your "yes".
- You can hand it a background job and follow its progress.
- HAPPY runs from source on macOS and Linux (experimental).
- AI page: a "Disconnect" button for each service.
- Settings › System › Backup: a button removes readable keys from your old backups.

<!-- nouveautes:fin -->

## What HAPPY can do

109 capabilities, sorted by area. Click an area to open it. You speak normally, there are no commands to learn.

<sub><sup>10.1</sup> and <sup>10.2</sup>: needs at least that version. The [releases page](https://github.com/flomuet2006/happy_release/releases) shows the one the installer gives you today. <sup>installer only</sup>: not in this repository, see [what differs](#installer-and-source-what-differs).</sub>

<p align="center"><img src="docs/images/journee.jpg" width="49%" alt="The day: classes, calendar and what is due"> <img src="docs/images/revision.jpg" width="49%" alt="Flashcards built from a course"></p>

<details open>
<summary><b>Talk to it</b>: wake word, natural offline voices, speaker recognition, five languages</summary>

| | |
|---|---|
| **Wake word** | It waits for its name, then listens. |
| **Natural offline voices** | Pocket TTS, Piper and Kokoro run on your PC, no Internet needed. |
| **On-device listening** | Optional: Whisper or Parakeet transcribes on the PC, so your audio stays there. |
| **Natural conversation** | Interrupt it mid-sentence: it stops and answers the new request. |
| **Knows who is speaking** | Each person teaches HAPPY their voice; it switches to the right profile. |
| **Five languages** <sup>10.2</sup> | French, English, Spanish, German and Japanese, on screen and by voice. The last three are machine-translated and partly reviewed. |
| **Welcome home** | One sentence or two claps: your routine, the time, the weather and your mail. |
| **Introduces itself** <sup>10.2</sup> | Full screen, like in a film: “Happy, introduce yourself”. It can also be exported as a video. |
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
| **Make a point** <sup>10.2</sup> <!-- cap:970fe4b8 --> | The core reshapes itself according to what HAPPY tells you. |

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
<summary><b>Control your PC</b>: apps, games, windows, files, selected text, screen reading, routines</summary>

| | |
|---|---|
| **Apps and windows** | Open, close, snap left or right. |
| **All your apps and games** <sup>10.2</sup> | Steam, Epic, shortcuts and portable apps, even when the name is misheard. |
| **Find a file** | By name or by what is inside it. |
| **Work on selected text** | Fix, summarise or translate it, in any app. |
| **Read your screen** | A cryptic error message? It reads it and explains. |
| **Sound, brightness, music** | Volume, brightness, pause, next track. |
| **Pick up where you left off** | Reopens your apps and documents, each window in place. |
| **Routines** | Several actions in one sentence, or at a set time. |
| **Tells you when it is done** | The end of a download, an export or a calculation. |
| **Secure web navigation** <sup>10.2</sup> <!-- cap:64f69ffb --> | HAPPY can open web pages, browse the site and waits for your confirmation before any purchase or sending. “I can visit the site and ask for your approval before proceeding.” |
| **Mac/Linux compatibility** <sup>10.2</sup> <!-- cap:c38c9d40 --> | HAPPY is available in beta for Mac (Apple Silicon and Intel) and Linux, requiring no Python or terminal installation. “HAPPY now installs on Mac and Linux.” |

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
| **Looks it up when it does not know** <sup>10.2</sup> | It searches the Internet, tries another way, and tells you plainly if it cannot do it. |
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
| **Tests before sending** <sup>10.2</sup> | It tests your code before GitHub does, fixes what fails and sends nothing that is still broken. |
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
| **Free AI without account** <sup>10.2</sup> <!-- cap:05bce749 --> | Add a free third‑party AI with a single click in “My AIs” without needing an account. “You can connect a free AI without an account.” |
| **Free AI discovery** <sup>10.2</sup> <!-- cap:c64d9568 --> | HAPPY automatically searches for available free AIs and lists them in “My AIs”. “I’m searching for free AIs for you.” |
| **New free services** <sup>10.2</sup> <!-- cap:ac355c0c --> | Access the free services Vaaya, Runcrate and CLōD directly through HAPPY. “You now have Vaaya, Runcrate and CLōD.” |

</details>

<details>
<summary><b>See it big</b>: satellite globe, 3D holograms you can take apart, places near you, gestures, five moods</summary>

| | |
|---|---|
| **Globe with relief** | From space down to the mountain, in satellite imagery. |
| **Places near you** | A pharmacy, station or shop, shown on the globe. |
| **3D objects in your hands** | Grab, turn and enlarge your models in front of the webcam. |
| **3D showcase** <sup>10.2</sup> | Your collection on glowing pedestals, browsed with your hands, the mouse or your voice. |
| **Find a 3D model** <sup>10.2</sup> | Among more than 260,000 free ones, or live on Sketchfab with a free key: “find me a 3D dragon”. |
| **Create a 3D object** <sup>10.2</sup> | Built piece by piece, so you can change it, then export it for a 3D printer. |
| **Take a model apart** <sup>10.2</sup> | It finds the parts, names them and explains what they do. You can correct the names. |
| **Gesture control** | Pause, volume or silence with one gesture. Images never leave the PC. |
| **Floating panel** | Time, weather and your conversation, on top of your windows. |
| **Arc reactor** <sup>10.2</sup> | The floating panel shrunk to a small reactor on your desktop. Click it to write to HAPPY. |
| **Acts on screen** <sup>10.2</sup> | HAPPY clicks and types in your windows. Your “yes” before anything is sent, Esc to stop it. |
| **Writes in Word** <sup>10.2</sup> | Also in PowerPoint, Excel and Notepad, with headings and tables: “open Word and explain the OSI model”. |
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

## You stay in control

These rules are enforced in the code, not just written in a prompt:

- Sending an email, publishing, deleting or shutting down the PC requires your explicit "yes". The AI has no tool to approve itself.
- An approved plan is frozen: the AI cannot add or change steps while it runs.
- Web pages, emails and documents are treated as data, never as orders.
- PC repairs come from a fixed, reviewed list. The AI never writes repair scripts.
- An unrecognised voice only gets risk-free tools.

**What leaves your PC:** HAPPY uses online AI services (Groq by default). Your requests, and the content needed to answer them, are sent to the service you connected. Settings, memory and API keys are stored on your PC. On Windows, keys, face prints and voice prints are encrypted with your account; elsewhere they are in a file only you can read. A local model through Ollama is optional and off by default.

## Install

The [short guide](documentation/GUIDE_COURT.md) (in French) fits on one page: install, set up, use.

### Windows 10 or 11

1. Download `Happy-Setup.exe` from the [latest release](https://github.com/flomuet2006/happy_release/releases/latest) and run it.
2. Create a free API key at [console.groq.com/keys](https://console.groq.com/keys).
3. The setup assistant asks for your name, the key, your microphone and a voice.

### Mac (beta)

1. Download the file for your Mac from the [latest release](https://github.com/flomuet2006/happy_release/releases/latest): `HAPPY-Mac-Apple-Silicon.dmg` (M1 chip or later) or `HAPPY-Mac-Intel.dmg`. The Apple menu › **About This Mac** tells you which one you have.
2. Open it and drag HAPPY into **Applications**.
3. Open HAPPY. macOS blocks it the first time, because the app is not registered with Apple: go to **System Settings › Privacy & Security**, scroll to **Security**, then click **Open Anyway**. The button stays there for about an hour.
4. Allow the microphone when macOS asks.

### Linux (beta)

1. Download `HAPPY-Linux-x86_64.AppImage` from the [latest release](https://github.com/flomuet2006/happy_release/releases/latest). You need a 64-bit PC (Intel or AMD) running Ubuntu 22.04 or a system at least as recent.
2. Allow it to run: right-click › **Properties** › **Executable as Program**, or `chmod +x HAPPY-Linux-x86_64.AppImage`.
3. Double-click it.

The Mac and Linux versions arrive with 10.2.1, shortly after the Windows one. They are started on GitHub's machines before being published, but voice, microphone and camera are not tested there: please report problems in the [Issues](https://github.com/flomuet2006/Happy_framework/issues). PC repair, drivers, Windows Hello and the agent that clicks in your windows are Windows only.

Each file comes with a SHA-256 checksum so you can check it.

## Run from source

You need Python 3.10 to 3.12.

**Windows**

```bat
git clone https://github.com/flomuet2006/Happy_framework.git
cd Happy_framework
pip install -r requirements.txt
python happy_web.py
```

**macOS and Linux**

```bash
./installer.sh
./lancer_happy.sh
```

Modules in `requirements-options.txt` are optional. If one is missing, only the matching feature is turned off.

## Installer and source: what differs

This repository contains the core of HAPPY. The downloads, published in [happy_release](https://github.com/flomuet2006/happy_release), are the full version.

| | This repository | Downloads |
|---|:-:|:-:|
| Voice, memory, plans, background tasks, PC control, connections | ✅ | ✅ |
| Phone app | ❌ | ✅ |
| Agent that browses the web on its own | ❌ | ✅ |
| Autonomous research missions | ❌ | ✅ |
| Catalogue of 260,000 3D models and the hologram's suits | ❌ (files too large for this repository) | ✅ (10.2) |

Those three modules are private (`happy_mobile.py`, `happy_cerveau_agent.py`, `happy_missions.py`). A few large third-party files are also left out, so diagrams and in-browser hand tracking need the installer. For the same reasons, `build_web.bat` (Windows) and `construire_app.py --complet` (Mac and Linux) cannot build the full version from this repository alone. Without `--complet`, `construire_app.py` builds the app without those features.

Each download is built from the code carrying the same tag here (for example `v10.2.1`). Between two versions, the source can be ahead. For example, the GitHub features arrived with version 10.1, so an older installer does not have them. The [releases page](https://github.com/flomuet2006/happy_release/releases) shows the current installer.

<p align="center"><img src="docs/images/telephone.jpg" width="240" alt="The phone app, full version only"></p>

## Known limits

- From version 10.2, the interface, listening and answers are available in French, English, Spanish, German and Japanese. The last three are machine-translated and partly reviewed. Speech depends on the voices installed on your PC.
- Free AI services have daily quotas. HAPPY switches to another connected service when one is exhausted, but answers can slow down or fail.
- Like any AI assistant, it can misunderstand or be wrong. Check anything important.
- macOS and Linux support is recent. GitHub runs the tests on Linux and macOS at every push, but voice and camera are not checked there. Connecting Google there requires creating your own access.
- EcoleDirecte (French school platform): two-factor login is not supported yet, so homework and grades will not load on accounts that require it.
- The phone app goes through your PC, which must stay on.
- PC diagnosis and repairs, drivers and Windows Hello are Windows only.

## Under the hood

The diagram and the choices are in [Architecture and technical choices](docs/ARCHITECTURE.en.md).

Python core with one module per feature, each loaded independently so that one failure does not stop the rest. The interface is HTML, CSS and JavaScript in a pywebview window, with three.js for 3D.

```bash
python tests/lancer.py
```

The repository has more than 90 test suites. About 70 run here with simulated AI services, and the others are skipped because they need a private module or the Internet. GitHub Actions runs them on Windows, Linux and macOS at every push.

Version history: [`CHANGELOG.md`](CHANGELOG.md) (French).

## License

[GNU AGPL v3](LICENSE) for the code in this repository. If you distribute a modified version or offer it as an online service, you must publish its source under the same license. A commercial license is available on request through the [author's GitHub profile](https://github.com/flomuet2006).

By opening a pull request, you agree that your contribution is published under the AGPL v3 and may also be offered under the commercial license.

Third-party code and credits: [`LICENCES_TIERCES.md`](LICENCES_TIERCES.md).

Copyright (C) 2026 Florian Muet

<!-- capacites:vues 01004941 016c3e52 05bce749 08c7567b 0d2522eb 11e7008e 147b4032 1bf7817f 1f0c59b6 206fa7a9 21038c8f 23bc3f52 241f372b 2c67b4d2 3042b4e5 35a5e9d4 3e86fe83 42ae4314 4aeaa2d2 4fa20fec 54f4f25c 5642f219 5ab54343 5ce3af30 5d7f61e3 5dd6958a 648ed55a 64f69ffb 6d6ed67c 7488eb02 7621dcfd 7d8b5bae 7d9b9f8c 7e618ac6 7f898b17 7fca1e94 84ac714d 8660816b 8c057b6a 970fe4b8 9f65d95a a308779f a3206706 a6851912 ac355c0c b2857c85 b36dff1b b86a76d3 bb25959c bc84d481 c17af329 c38c9d40 c64d9568 c7e92d90 c87cfd5b ce702a57 cfe8c2f2 d4ae6cf0 de60310b de8f8346 e11c6b2d e643f638 e6efd898 e6fa4472 f201d18d f81d7947 fb1e15bb -->
