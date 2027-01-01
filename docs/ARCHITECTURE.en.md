**English** · [Français](ARCHITECTURE.md)

# Architecture and technical choices

HAPPY is a Python program that runs on the PC. Its interface is a web page shown in a window, and each feature lives in its own module. Names and comments in the code are in French.

## The path of a request

```mermaid
flowchart TD
    U["You speak or type"] --> I["Web interface<br/>web/ folder"]
    I --> S["Local server<br/>happy_serveur.py"]
    S --> C["Conversation<br/>happy_conversation.py"]
    C <--> P["AI services<br/>happy_ia.py, happy_passerelle.py"]
    C -->|"the AI asks for a tool"| G["Guardian<br/>happy_guardian.py"]
    G -->|refused| C
    G -->|allowed| R["Tool registry<br/>happy_registre.py"]
    R -->|"risky action"| O{"Your “yes”?"}
    R -->|"no risk"| M["The feature's module"]
    O -->|yes| M
    O -->|no| C
    M -->|result| C
    C --> U
```

The AI proposes an action, but ordinary code decides whether it happens. Some modules, such as the agent's plans, handle their own request for a “yes”.

## Where to find what

All modules are at the top level of the repository, with a name that states their role.

| I am looking for | Files |
|---|---|
| The starting point and the settings | `happy.py` |
| The conversation and the calls to the AI | `happy_conversation.py`, `happy_ia.py`, `happy_passerelle.py` |
| Permissions | `happy_guardian.py`, `happy_permissions.py`, `happy_registre.py` |
| The agent and its plans | `happy_agent.py`, `happy_copilote.py` (mouse and keyboard) |
| Voice | `happy_voix.py`, `happy_ecoute.py` |
| Memory | `happy_memoire.py`, `happy_semantique.py` |
| 3D models | `happy_modeles3d.py`, `happy_forge.py`, `web/holo-*.js` |
| Secrets | `happy_coffre.py`, `happy_secrets.py` |
| The interface | `web/` |
| Tests | `tests/lancer.py`, `tests/suites/` |

## The choices, and why

### The code decides, not the AI

**Problem.** An AI can be wrong, or follow an order hidden in a web page or an email.

**Choice.** Each tool has a risk level declared in `happy_registre.py`. A risky action is put on hold with its exact description, and only a message from the user releases it. An approved plan keeps a fingerprint: if it has changed in the meantime, `happy_agent.py` refuses it.

**Limit.** The user has to read before saying “yes”.

### Isolating the code written by the AI

**Problem.** HAPPY can write a small program to do a calculation or a chart. That program is not safe by nature.

**Choice.** `happy_python_isole.py` runs it in a separate process, stopped after 30 seconds. Python audit hooks refuse forbidden access. On Windows, a Job object also limits memory and prevents other programs from being launched.

**Limit.** It is not a virtual machine, and the isolation is weaker outside Windows.

### Several AI services

**Problem.** Free plans have quotas, and a service can go down.

**Choice.** `happy_passerelle.py` classifies the error (quota, rejected key, network), pauses the service and sends the same request to the next one. The idea comes from the 9router project, rewritten in Python.

**Limit.** Two services do not answer in the same way: quality can change along the way.

### A web interface in a desktop application

**Problem.** It needed 3D and animations, on the PC and on the phone.

**Choice.** The interface is in HTML, CSS and JavaScript, with no framework, in a pywebview window. The server only listens on the PC (`127.0.0.1`), on a random port. It asks for a token and checks the `Host` header. Access from the phone goes through a separate module, which is not in this repository.

**Limit.** There are two languages to maintain, and the interface has many JavaScript files.

### One module per feature

**Problem.** `happy.py` had grown past 6,000 lines.

**Choice.** It was split up, and is now about 1,900 lines. A module that fails to load is written to the log, and the others keep working.

**Limit.** The top level of the repository holds many files. Sorting them into folders is a possible improvement.

### Secrets encrypted by Windows

**Problem.** API keys and passwords were in plain text in the settings file.

**Choice.** `happy_coffre.py` encrypts them with the Windows account (DPAPI). Copied to another PC, the file is unreadable.

**Limit.** On macOS and Linux, the file is only restricted to the user, without encryption.

## Tests

`python tests/lancer.py` runs the suites with simulated AI services and compares each result with the expected one. GitHub Actions runs them on Windows, Linux and macOS at every push.

HAPPY also runs them before sending (`happy_essais.py`), on a copy of what GitHub will receive and only on the PC's own system. If one fails, an AI can propose a fix to the code, kept only if every test passes. If it can't, the strongest of the free AIs already connected tries in turn. It is not allowed to change the tests.

## Publishing a version

**Problem.** The code lives in one repository and the files to install in another, so they can drift apart.

**Choice.** `publier_github.py` refuses to publish the Windows installer unless the code online is exactly the code it was built from, then puts the same tag (`v10.2.1`) on both sides. GitHub then builds the Mac and Linux versions from that code (`construire_app.py`), starts each one, and publishes it only if it responds. The happy_release instructions live here, in `.github/happy_release/`, and are copied over at every release.

“Publie l'installateur” (publish the installer) runs the whole chain from the creator's PC (`happy_publication.py`): version number, code sent after the tests and the “yes”, merge if every GitHub test passes, then a separate window (`publier_tout.bat`) to build, sign and release. GitHub builds the Windows installer (`publier_windows.py`) and hands it over through a draft release; if that fails, the PC builds it itself. Signing always happens on the PC. Every step is recorded, so an interrupted release resumes where it stopped. The AI has no access to it, and the passphrase is typed only in that window.

**Limit.** That start does not check voice, microphone or camera.

Code taken from other projects is credited in [`LICENCES_TIERCES.md`](../LICENCES_TIERCES.md).
