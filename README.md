**English** · [Français](README.fr.md)

# HAPPY

**A personal AI assistant for your PC. You talk to it, it acts, and nothing irreversible happens without your "yes".**

HAPPY answers by voice or text, remembers what matters to you, keeps your calendar and tasks, and controls your computer. For bigger jobs it writes a plan, waits for your approval, then runs it step by step. The assistant speaks French.

> **Project status: active development.** HAPPY is a personal project by a French software development student (BTS SIO). It is built and used on Windows. Expect rough edges and frequent changes.

![HAPPY asking for permission before it reads a folder](docs/images/conversation.jpg)
<sub>Desktop screenshots use sample data.</sub>

**[Download for Windows](https://github.com/flomuet2006/happy_release/releases/latest)** · [Run from source](#run-from-source) · [Limits](#known-limits) · [User guide (French)](GUIDE_HAPPY.html)

## What it does

| | |
|---|---|
| **Voice** | Wake word, natural offline voices (Piper, Kokoro), speech recognition on the PC (Whisper) or online |
| **Plans** | Turns a request into steps, shows them to you, runs them only once you approve |
| **Background tasks** | Works on a longer job while you do something else, and pauses to ask before any sensitive action |
| **Memory** | Memories you can see, edit and delete, plus searchable past conversations |
| **Everyday life** | Calendar, reminders, tasks, notes, timers, weather, morning briefing |
| **Studies** | Questions about your course documents, revision sheets, quizzes and flashcards |
| **PC** | Opens apps and files, controls windows and volume, diagnoses slowdowns, proposes repairs |
| **Connections** | Gmail and Google Calendar, Telegram, Discord, Spotify, Home Assistant, GitHub, MCP tools |

<p align="center"><img src="docs/images/documents.jpg" width="49%" alt="Asking a question about a PDF"> <img src="docs/images/memoire.jpg" width="49%" alt="The memory map"></p>
<p align="center"><img src="docs/images/scanner.jpg" width="49%" alt="Live PC scanner"> <img src="docs/images/globe.jpg" width="49%" alt="The 3D globe"></p>

## You stay in control

These rules are enforced in the code, not just written in a prompt:

- Sending an email, publishing, deleting or shutting down the PC requires your explicit "yes". The AI has no tool to approve itself.
- An approved plan is frozen: the AI cannot add or change steps while it runs.
- Web pages, emails and documents are treated as data, never as orders.
- PC repairs come from a fixed, reviewed list. The AI never writes repair scripts.
- An unrecognised voice only gets risk-free tools.

**What leaves your PC:** HAPPY uses online AI services (Groq by default). Your requests, and the content needed to answer them, are sent to the service you connected. Settings, memory and API keys are stored on your PC. A local model through Ollama is optional and off by default.

## Install on Windows 10 or 11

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

- The interface and voice commands are in French only.
- Free AI services have daily quotas. HAPPY switches to another connected service when one is exhausted, but answers can slow down or fail.
- Like any AI assistant, it can misunderstand or be wrong. Check anything important.
- macOS and Linux support is recent. It is tested with simulated systems, not yet on a real Mac.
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
