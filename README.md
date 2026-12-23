&lt;div align=&quot;center&quot;&gt;

# 🎧 Panda DJ

### Tap. Speak. Vibe. — A Zero-Cloud Voice Music Agent for LattePanda 8GB

[Python](https://www.google.com/search?q=https%3A%2F%2Fwww.python.org%2F)
[Ollama](https://www.google.com/search?q=https%3A%2F%2Follama.com%2F)
[Whisper](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2FSYSTRAN%2Ffaster-whisper)
[](https://github.com/karunstha/yt-player)
[Hardware](https://www.google.com/search?q=https%3A%2F%2Fwww.lattepanda.com%2F)
[License](https://www.google.com/search?q=LICENSE)

*No TTS bloat. No browser tab hogging RAM. No paid APIs. Just tap your Bluetooth earbuds, say what you want to hear, and let local AI handle the rest.*

&lt;/div&gt;

---

## ✨ Why This Stack Slaps on 8GB RAM

Building a real-time voice agent on a **CPU-only LattePanda (8GB shared RAM)** means every megabyte counts. Instead of forcing a heavy end-to-end audio LLM or keeping Chrome open for YouTube Music, Panda DJ stays razor-thin:

- **Zero TTS Overhead** — Your music *is* the feedback. If you say nothing (or it doesn't understand), it seamlessly resumes playback.
- **Earbud Tap Trigger** — Single-tap your Bluetooth earbuds (`media_play_pause`) to pause music, switch to mic capture, and issue a command. No always-on hotword killing stereo A2DP audio quality.
- **Instant Keyword Bypass** — Commands like *"pause"*, *"stop"*, *"resume"*, and *"continue"* skip the LLM entirely for near-zero latency.
- **Local Natural Intent Routing** — Say *"play something to focus on work"* and `qwen2.5:1.5b` via Ollama turns it into a clean YouTube search query JSON.
- **Headless Audio Streaming** — Streams directly over Bluetooth via `karunstha/yt-player` (`yt-dlp` + `ffplay`) with a lightweight FastAPI REST API + MCP server.

---

## 🧠 Architecture

```mermaid
flowchart LR
    A["🎧 Earbud Tap\n(media_play_pause / ENTER)"] --> B["⏸️ Pause yt-player\n& wait 250ms for HFP"]
    B --> C["🎙️ Record Mic\n(silence auto-stop)"]
    C --> D["⚡ faster-whisper\n(tiny.en, int8 CPU)"]
    D --> E{"Instant\nKeyword?"}
    E -- "pause / stop / resume" --> G["🔊 yt-player\nREST API :5454"]
    E -- "mood / song request" --> F["🦙 Ollama\nqwen2.5:1.5b JSON"]
    F --> G
    G --> H["🎵 Bluetooth Stereo\n(A2DP Playback)"]
```

---

## 📦 Prerequisites

| Requirement | Notes |
| :--- | :--- |
| **Hardware** | LattePanda 8GB (or any x86/ARM machine with 8GB+ RAM) |
| **Audio** | Bluetooth earbuds paired as both default output **and** input device |
| **System Tools** | `ffmpeg` (required by `yt-player` / `ffplay` for audio playback) |
| **Python** | Python `3.10+` |
| **LLM Runtime** | [Ollama](https://www.google.com/search?q=https%3A%2F%2Follama.com%2F) installed and running locally (`:11434`) |

---

## 🚀 Quick Start (Copy-Paste Setup)

### 1. Clone Your Repo

```bash
git clone https://github.com/Ratnesh-Dhan/music-agent.git
cd music-agent
```

### 2. Install System Audio Tools

On **Ubuntu / Debian**:
```bash
sudo apt update && sudo apt install -y ffmpeg portaudio19-dev
```

On **Windows (via Winget)**:
```powershell
winget install Gyan.FFmpeg
```

### 3. Start the Music Server (`yt-player`) — Terminal 1

```bash
uv pip install "yt-player[server] @ git+https://github.com/karunstha/yt-player"
yt-player serve
```
### 3.1. If Music Server not working (`yt-player`) — Terminal 1

```bash
#if installed as tool
uv tool upgrade yt-player --upgrade-package yt-dlp

#if installed in separate folder
uv pip install upgrade yt-player --upgrade-package yt-dlp

yt-player serve
```

> `yt-player` binds to `http://127.0.0.1:5454` by default and plays directly to your system's default audio output (your Bluetooth earbuds). It also includes an MCP interface (`yt-player mcp`) if you ever want to plug it into Claude Desktop, Cursor, or a TypeScript LangGraph agent.

### 3.2. Downloading Text to Voice model — After syncing music agent
uv run python -m piper.download_voices en_US-lessac-medium

### 4. Pull the Local LLM & Install Agent Dependencies — Terminal 2

```bash
ollama pull qwen2.5:1.5b
pip install faster-whisper sounddevice soundfile numpy httpx pynput
```

### 5. Launch Panda DJ

```bash
python agent.py
```

Wait until you see:
```text
Ready! Tap your earbud (media play/pause) or press ENTER in terminal to speak.
```

---

## 🗣️ Example Voice Commands

| You Say | What Happens | Route |
| :--- | :--- | :--- |
| *"Pause"* / *"Hold on"* / *"Wait"* | Pauses playback instantly | Keyword Bypass (no LLM) |
| *"Stop"* / *"Quiet"* | Stops playback instantly | Keyword Bypass (no LLM) |
| *"Resume"* / *"Continue"* / *"Unpause"* | Resumes playback instantly | Keyword Bypass (no LLM) |
| *"Play something to focus on work"* | Searches & queues deep focus instrumental music | Ollama → `/player/play` |
| *"Put on Blinding Lights"* | Searches & plays *The Weeknd Blinding Lights* | Ollama → `/player/play` |
| *(silence / gibberish)* | Safely resumes what was already playing | Fallback |

---

## 🔌 `yt-player` REST Endpoints Used

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/player/play` | `POST` | Plays a track/search query (`{"query": "...", "queue_more": true, "mode": "auto"}`) |
| `/player/pause` | `POST` | Pauses current playback |
| `/player/resume` | `POST` | Resumes paused playback |
| `/player/stop` | `POST` | Stops playback completely |
| `/player/seek` | `POST` | Seeks within the current track (available for extensions) |

---

## ⚙️ Configuration (`agent.py`)

Tweak the top block of `agent.py` to match your room, accent, and earbuds:

| Variable | Default | What It Controls |
| :--- | :--- | :--- |
| `YT_PLAYER_URL` | `http://127.0.0.1:5454` | Local `yt-player` REST endpoint |
| `OLLAMA_URL` | `http://127.0.0.1:11434/api/chat` | Local Ollama chat endpoint |
| `OLLAMA_MODEL` | `qwen2.5:1.5b` | Small fast model for JSON intent routing |
| `WHISPER_SIZE` | `tiny.en` | Switch to `base.en` for better obscure song-name accuracy |
| `SAMPLE_RATE` | `16000` | Mic capture sample rate (Hz) |
| `MAX_RECORD_SEC` | `5.0` | Maximum listen window after tapping your earbud |
| `SILENCE_THRESHOLD` | `0.015` | RMS mic loudness threshold for speech detection |
| `SILENCE_SECONDS` | `1.2` | Stops recording early after this much silence |

---

## 🩺 Troubleshooting & Bluetooth Shenanigans

### 1. Audio sounds muffled during commands (A2DP vs HFP)
Standard Bluetooth earbuds cannot do high-quality stereo music (**A2DP**) and mic input (**HFP/HSP**) simultaneously. That's why `agent.py` **pauses music first**, sleeps `0.25s` so the profile switch settles cleanly, records your voice, then returns to stereo playback once finished.

### 2. Wrong microphone selected
List available audio devices:
```bash
python -c "import sounddevice as sd; print(sd.query_devices())"
```
Then pass `device=<index>` into `sd.InputStream(...)` in `agent.py`.

### 3. Earbud tap doesn't trigger `pynput`
- First test using **`ENTER`** in the terminal—it runs the exact same `on_trigger()` pipeline.
- On **Linux Wayland**, global key listeners like `pynput` may miss `media_play_pause`. Switch to an X11 session or listen directly to `/dev/input/event*` via `evdev`.

### 4. YouTube starts blocking requests as a bot
Export your YouTube cookies in Netscape format (`cookies.txt`) and save them under `data/cookies.txt` for `yt-player`. It works without cookies out of the box, though cookies help avoid rate limits.

### 5. Recording cuts off too fast (or hangs for 5 seconds)
Print the `rms` value inside `record_command()` while speaking normally vs. sitting quietly, then set `SILENCE_THRESHOLD` slightly above your room's ambient noise floor.

---

## 🗺️ Roadmap Ideas

- [ ] Ubuntu `evdev` listener fallback for Wayland media keys
- [ ] Optional TypeScript **LangGraph** brain calling `yt-player`'s MCP server (`:5455`)
- [ ] Subtle chime/beep cue on mic open & close (still zero TTS)
- [ ] Volume control & skip-track voice commands

---

## 🙏 Credits & Open-Source Stack

- [`karunstha/yt-player`](https://github.com/karunstha/yt-player) — Headless YouTube playback service & MCP server
- [faster-whisper](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2FSYSTRAN%2Ffaster-whisper) — Fast int8 CTranslate2 Whisper inference on CPU
- [Ollama](https://www.google.com/search?q=https%3A%2F%2Follama.com%2F) — Local LLM serving (`qwen2.5:1.5b`)
- [pynput](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Fmoses-palmer%2Fpynput) & [sounddevice](https://www.google.com/search?q=https%3A%2F%2Fpython-sounddevice.readthedocs.io%2F) — Trigger listener & audio capture

&lt;div align=&quot;center&quot;&gt;

Built in a 2–3 hour sprint on a LattePanda 8GB 🐼⚡

&lt;/div&gt;
