**English** · [Français](README.fr.md)

# HAPPY: downloads and updates

**HAPPY is a personal AI assistant for Windows, with Mac and Linux versions in beta. You talk to it, it acts, and nothing irreversible happens without your "yes".** The assistant speaks French, English, Spanish, German and Japanese.

**[Download the latest version](../../releases/latest)** · [What HAPPY does, with screenshots](https://github.com/flomuet2006/Happy_framework)

> **Project status: active development.** HAPPY is a personal project by a French software development student (BTS SIO). Expect rough edges and frequent changes.

![HAPPY asking for permission before an action](https://raw.githubusercontent.com/flomuet2006/Happy_framework/main/docs/images/conversation.jpg)

## What HAPPY does for you

| | |
|---|---|
| **Talk to it** | Wake word, natural offline voices, speaker recognition, five languages |
| **Run your day** | Morning briefing, calendar, reminders, tasks, shopping list, timers, weekly review |
| **Study** | Questions about your courses, quizzes, flashcards, lecture notes, timetable, portfolio |
| **Control your PC** | Apps, windows, files, selected text, screen reading, routines |
| **Look after your PC** | Live scanner, explained crashes, repairs, drivers, Boost mode |
| **Hand it a job** | Plans, background tasks, research, web browsing, price watching |
| **Create and code** | Mini-apps, code workshop, images, charts, GitHub, projects |
| **Remember you** | Editable memories, searchable conversations, knowledge folder, profiles |
| **On your phone** | App linked to the PC, notifications, live PC screen, Telegram, Discord |
| **Connect your services** | Gmail, Google Calendar, WhatsApp, Discord, Instagram, Spotify, smart home, MCP tools |
| **See it big** | Satellite globe, places near you, 3D objects, gestures, five moods |
| **Stay in control** | Your yes, encrypted keys, PC protection, choice of AI, backups |

The [full list of 92 capabilities](https://github.com/flomuet2006/Happy_framework#what-happy-can-do), with screenshots, is in Happy_framework. The most recent ones are marked 10.1 or 10.2 there: they need an installer of that version or later.

## Two repositories

| | What it contains |
|---|---|
| **happy_release** (this one) | The files to install on Windows, Mac and Linux. Installed copies of HAPPY also check here for updates. |
| **[Happy_framework](https://github.com/flomuet2006/Happy_framework)** | The source code, features, known limits and tests. |

Each version published here is built from the code carrying the same tag in Happy_framework (for example `v10.2.1`). Between two versions, the source can be ahead. The [releases page](../../releases) shows what you can install today.

## Install

### Windows 10 or 11

1. Download `Happy-Setup.exe` from the [latest release](../../releases/latest) and run it.
2. Create a free API key at [console.groq.com/keys](https://console.groq.com/keys).
3. The setup assistant asks for your name, the key, your microphone and a voice.

### Mac (beta)

1. Download the file for your Mac from the [latest release](../../releases/latest): `HAPPY-Mac-Apple-Silicon.dmg` (M1 chip or later) or `HAPPY-Mac-Intel.dmg`. The Apple menu › **About This Mac** tells you which one you have.
2. Open it and drag HAPPY into **Applications**.
3. Open HAPPY. macOS blocks it the first time, because the app is not registered with Apple: go to **System Settings › Privacy & Security**, scroll to **Security**, then click **Open Anyway**. The button stays there for about an hour.
4. Allow the microphone when macOS asks.

### Linux (beta)

1. Download `HAPPY-Linux-x86_64.AppImage` from the [latest release](../../releases/latest). You need a 64-bit PC (Intel or AMD) running Ubuntu 22.04 or a system at least as recent.
2. Allow it to run: right-click › **Properties** › **Executable as Program**, or `chmod +x HAPPY-Linux-x86_64.AppImage`.
3. Double-click it.

The Mac and Linux versions arrive with 10.2.1, shortly after the Windows one. They are started on GitHub's machines before being published, but voice, microphone and camera are not tested there: please report problems in the [Issues](https://github.com/flomuet2006/Happy_framework/issues). PC repair, drivers, Windows Hello and the agent that clicks in your windows are Windows only.

### Then

If HAPPY is already installed, it offers the update by itself. On Windows it installs it; on Mac and Linux it opens the download, and you replace the old file.

To check your download, compare this result with the SHA-256 checksum of the release:

```
Windows   Get-FileHash .\Happy-Setup.exe -Algorithm SHA256
Mac       shasum -a 256 HAPPY-Mac-Apple-Silicon.dmg
Linux     sha256sum HAPPY-Linux-x86_64.AppImage
```

`fichiers-pour-la-fabrication.zip` is not something to install: it is used to build the Mac and Linux versions.

## Good to know

- **Your data:** settings, memory and API keys are stored on your PC. Your requests, and the content needed to answer them, are sent to the online AI service you connected (Groq by default).
- **License:** the code published in Happy_framework is under [GNU AGPL v3](https://github.com/flomuet2006/Happy_framework/blob/main/LICENSE). The downloads also contain three private modules whose code is not published: the phone app, the web-browsing agent and the autonomous research missions.
- **Former names:** HAPPY had other names before version 6.4, and some old files may still use them.
