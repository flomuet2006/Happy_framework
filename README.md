**English** · [Français](README.fr.md)

# H.A.P.P.Y. 9.9

**A Jarvis-style personal voice assistant for Windows, macOS and Linux that runs on your own PC.**
It talks, listens, and looks after your calendar, tasks, revision, PC and home, and you can also drive it from your phone. A personal project by a French BTS SIO (software development) student. The assistant itself speaks French.

> **Version 9.9.** Everyday features that work without AI (reminders, alarm, calendar, tasks, notes, shopping list, morning brief), face recognition when the app opens (one profile per person), connection quality, HAPPY CORE on the phone and safer confirmations for MCP tools. Existing installs can update from Settings › System › Updates.

![The HAPPY console](docs/captures/console.jpg)

---

## What it can do

| | |
|---|---|
| 🎙️ **Voice** | Say "Happy" to wake it (or **the name you give it**: Max, Nova…), real-time conversation, natural voices on the PC (Piper, Kokoro), local transcription (Whisper), recognition of who is speaking |
| 🧠 **Brain** | Groq online + a **multi-provider gateway** (Gemini, Mistral, OpenRouter, NVIDIA, Cloudflare, Cohere, Z.ai, Ollama Cloud and other compatible services). HAPPY switches over when a service is saturated or down, and tries it again when it comes back. Ollama is an optional local engine, off by default. Gateway keys are protected by the operating system's secure store |
| 🧭 **Multi-step plans** | "Make me a revision sheet on the OSI model and send it to my phone": HAPPY proposes a plan, **you approve it**, and it runs it step by step. A successful plan becomes a reusable **skill** |
| 🛠 **Work mode** | For an open-ended goal, HAPPY acts, looks at the result, corrects itself and **checks** its work (a second model reviews it). It asks before any action on the PC. A **Python sandbox** to compute, analyse an Excel file or draw a chart |
| 🧠 **Model council** | "Think it through": one model drafts, **another** critiques, the first one fixes. Free |
| ▦ **Mini-apps** | "Build me a tracker for my grades": HAPPY codes a small isolated app (no network, no access to HAPPY) that keeps its own data |
| ⚕ **PC Doctor** | Measures disk, memory, boot time, Wi-Fi, DNS and power, proposes **verified** repairs with the expected gain, creates a restore point, measures before and after, and can undo. **Drivers**: searches Windows Update, the Microsoft catalogue and the manufacturer (HP) on its own, downloads, **checks the signature**, installs after your "yes" |
| ❖ **Revision** | Quizzes and flashcards generated from **your own course notes**, spaced repetition (missed cards come back quickly), on PC and phone |
| 📌 **Personalisation** | Visible, editable memory, pinned memories, **standing instructions**, quiet hours, **weekly review**, **searchable conversations** ("what did we talk about on Tuesday?"), **watchers** ("tell me if my disk drops below 20 GB") |
| 🗓️ **Everyday life** | Calendar and reminders, tasks, notes, timers, Pomodoro, morning briefing, weather, news, price watches ("tell me when the price drops") |
| 📚 **Studies** | AI chat with your course documents, revision sheets, YouTube video summaries, a "To remember" folder, UML diagrams |
| 🖥️ **PC** | Open apps and websites, windows, volume, media, read the screen, modes ("start work mode"), security protocol |
| 🌍 **Hologram** | Google Earth-style 3D globe, 3D objects, hand control (webcam), voice or mouse |
| 📱 **Phone** | Web app (iPhone, Android): chat, voice, photos and documents, remote control, wake the PC remotely, cinematic HAPPY armoury with its PC commands, **notifications with buttons**, "**Hey Siri, ask HAPPY**". **Several PCs** linked: one link on the phone (it goes to whichever PC is on), and the same memories, tasks, calendar and notes on each |
| 🔌 **Integrations** | Gmail and Google Calendar, Telegram, Discord, Instagram, Home Assistant, Spotify, MCP tools (optional Consensus search and Zapier actions), and a native **GitHub Manager** that audits, documents and publishes your repositories, always after your "yes" |
| 🎬 **Demo mode** | HAPPY films itself and edits a vertical video (subtitles, music, thumbnail) |
| ✨ **Explainer videos** | "Make an explainer video about…": an animated, popular-science-style video (animated illustrations, titles, word-by-word subtitles, voice, music), rendered on your PC |

<p align="center"><img src="docs/captures/plan.jpg" width="49%" alt="A plan to approve"> <img src="docs/captures/atelier.jpg" width="49%" alt="The Workshop"></p>
<p align="center"><img src="docs/captures/diagnostic.jpg" width="49%" alt="Brain health"> <img src="docs/captures/outils.jpg" width="49%" alt="Tools and GitHub Manager"></p>
<p align="center"><img src="docs/captures/docteur.jpg" width="49%" alt="PC Doctor"> <img src="docs/captures/mes-ia.jpg" width="49%" alt="My AIs"></p>
<p align="center"><img src="docs/captures/telephone.jpg" width="260" alt="The phone app"></p>

---

## Human in control, by design

The safety rules live **in the code**, not only in a prompt:

- **Nothing irreversible without you.** An email is sent, a post is published or the PC is shut down only after **your** "yes". The AI has no tool to approve itself.
- **PC repairs written in advance.** The AI never generates scripts: the PC Doctor only runs reviewed repairs, approved by you and by the Windows permission prompt, after a restore point.
- **External (MCP) tools restricted.** A tool that can modify or delete is never started by the AI: it waits for your "yes".
- **Verified drivers.** Only from Microsoft or HP, over HTTPS, with signature and hash checked, and checked again at install time.
- **Frozen plans.** An approved plan runs as is. Only the results of earlier steps are inserted, and they are treated as data. An allow-list forbids sending, deleting and shutting down inside a plan.
- **Phone and unknown voices.** From the phone, Telegram or an unrecognised voice, only risk-free tools are allowed.
- **Your content stays data.** Web pages, emails and documents cannot give HAPPY orders.
- **Your settings belong to you.** Your instructions can neither change the safeguards nor be changed by the AI.
- **Your keys stay on your PC.** Notifications are end-to-end encrypted to your phone. Notification buttons use a single-use key.

---

## Installation (Windows 10 / 11)

**The easiest way:** download `Happy-Setup.exe` from the [Releases](../../releases) and run it. On first launch, a **setup assistant** walks you through it in 2 minutes: first name, Groq key, microphone and voice, colours, instructions.

**From source:**

1. Install **Python 3.10 to 3.12** from python.org, ticking "Add python.exe to PATH".
2. Run `build_web.bat`. It creates the environment, installs the dependencies and builds the executable.
   For a quick try without an executable: `pip install -r requirements.txt`, then double-click `Lancer_HAPPY_Web.pyw`.
3. Create a free key at [console.groq.com/keys](https://console.groq.com/keys) and paste it into the setup assistant.

The modules in `requirements-options.txt` are optional: if one is missing, only the matching feature is turned off.

## Installation (macOS and Linux)

From source, without administrator rights:

```bash
./installer.sh        # creates .venv, installs the modules, adds HAPPY to the applications menu
./lancer_happy.sh     # starts HAPPY (WebKit window on macOS, Qt on Linux, otherwise the browser)
```

On Linux, a few system tools make PC control complete (all optional):
`sudo apt install xdg-utils playerctl brightnessctl wmctrl xdotool xprintidle libnotify-bin espeak-ng portaudio19-dev`.
The global keyboard shortcut uses `pynput` (installed by `installer.sh`).

| | Windows | macOS | Linux |
|---|:-:|:-:|:-:|
| Interface, brain, memory, calendar, revision, phone, voice (Piper, Kokoro, Whisper, Parakeet) | ✅ | ✅ | ✅ |
| Open files, folders and apps, volume, music, brightness, lock, shut down (after your "yes") | ✅ | ✅ | ✅ |
| Windows (list, bring to front, minimise, close) | ✅ | ✅ | ✅ X11 (wmctrl) |
| Start with the session, global shortcut, PC screen on the phone, security protocol | ✅ | ✅ | ✅ |
| Taskbar icon | ✅ | ❌ | ✅ |
| PC Doctor, drivers, Windows Hello, act on the selection | ✅ | ❌ | ❌ |

On macOS, accept the "Accessibility" request the first time HAPPY controls a window or locks the screen.

**The phone:** Settings › Phone, then scan the QR code. Away from home, use Tailscale (free).

The full guide (in French) is in [`GUIDE_HAPPY.html`](GUIDE_HAPPY.html).

---

## Tests

```bash
python tests/lancer.py
```

More than 90 automated suites, also run by GitHub Actions on Windows at every push. Most run offline and without keys: the AI, Groq and the providers are simulated. The `t_reveil` suite needs the Internet; to skip it, set `JARVIS_SANS_RESEAU=1`. The suites cover the safeguards, plans, multi-provider fallback, phone, drivers, voice, reminders and the local Ollama brain.

---

## Technical overview

- **Python**: the core, plus one module per feature, each loaded independently. A broken module never brings HAPPY down.
- **Interface**: HTML/CSS/JS in pywebview. 3D is done with three.js.
- **AI**: Groq and OpenAI-compatible providers, with switching between connected services. Ollama is optional and off by default; turn it on in Settings › Happy AI, then restart HAPPY. It prefers the local model for simple requests and the main model for code, research and reasoning. Model downloads need an explicit click. HAPPY's experimental in-house AI stays a separate component. Local Whisper voice transcription remains available.
- **Phone**: PWA with Web Push (RFC 8030/8291/8292), implemented with the `cryptography` module only.

The `docs/` folder holds the screenshots; `CHANGELOG.md` (in French) holds the version history.

### CPU load

Whisper loads the first time it is used. Its thread count is set in `~/.happy/config.json` with `whisper_threads`. When the optional router is on, Ollama uses the `ollama_threads` setting, capped at the number of available cores. HAPPY never installs Ollama or downloads a model without a user action.

## License

HAPPY is **free software** under the **GNU AGPL version 3** (see [`LICENSE`](LICENSE)).

    Copyright (C) 2026 Florian Muet

    This program is free software: you can redistribute it and/or modify it under the terms
    of the GNU Affero General Public License as published by the Free Software Foundation,
    either version 3 of the License, or (at your option) any later version.
    This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY.

In short: you can use, study, modify and redistribute HAPPY. If you distribute a modified version, **or offer it as an online service**, you must publish its complete source code under the AGPL v3.

**Commercial license available on request**: to build HAPPY into a product or service without the AGPL obligations, contact the author through their GitHub profile.

This repository holds the core of HAPPY. Three modules of the full version stay private: the agent brain that plans on its own (`happy_cerveau_agent.py`), background missions (`happy_missions.py`) and phone access (`happy_mobile.py`). Without them, HAPPY starts and works; those features are simply turned off.

Contributions: by proposing a change (pull request), you agree that it is published under the AGPL v3 and that the author may also offer it under a commercial license.

Third-party code keeps its own license: see [`LICENCES_TIERCES.md`](LICENCES_TIERCES.md). The router and the local brain are inspired by the architecture of OpenJarvis (Stanford, Apache 2.0, compatible with the AGPL v3; see `LICENCE_OpenJarvis_Apache-2.0.txt`).
