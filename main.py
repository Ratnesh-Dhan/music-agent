import io
import json
import threading
import time
import numpy as np
import httpx
import sounddevice as sd
import soundfile as sf
from faster_whisper import WhisperModel
from pynput import keyboard
import subprocess
import evdev
from evdev import ecodes
from src.speakBack import speak, speak_listening, speak_current_song

# ---------------- CONFIG ----------------
MEDIA_KEYS = {ecodes.KEY_PLAYPAUSE, ecodes.KEY_PAUSECD, ecodes.KEY_PLAYCD, ecodes.KEY_STOPCD}
BT_CARD = "bluez_card.30_18_CA_BC_7F_64"
BT_HFP_PROFILE = "handsfree_head_unit"
BT_A2DP_PROFILE = "a2dp_sink"
BT_SOURCE = f"bluez_source.30_18_CA_BC_7F_64.{BT_HFP_PROFILE}"

# ---------------- CONFIG 2 ----------------
YT_PLAYER_URL = "http://127.0.0.1:5454"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = "qwen2.5:1.5b"

WHISPER_SIZE = "base.en"   # use "base.en" if you want better song-name accuracy
SAMPLE_RATE = 16000
MAX_RECORD_SEC = 5.0       # how long to record after tapping the earbud
SILENCE_THRESHOLD = 0.015  # adjust if your room is noisy
SILENCE_SECONDS = 1.2      # stop recording early when you stop talking
repeat_one = False

# ----------------------------------------

print(f"Loading Whisper ({WHISPER_SIZE}) on CPU...")
stt = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")
http = httpx.Client(timeout=20.0)
is_busy = threading.Lock()


# ---------- yt-player controls ----------
def yt_post(path: str, payload: dict | None = None):
    try:
        r = http.post(f"{YT_PLAYER_URL}{path}", json=payload)
        r.raise_for_status()
        print(f"[yt-player] POST {path} -> OK")
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 409:
            return
        print(f"[yt-player] Error on {path}: {e}")
    except Exception as e:
        print(f"[yt-player] Error on {path}: {e}")


def play_music(query: str):
    if repeat_one:
        set_repeat("off")
    print(f"[action] Playing: {query}")
    speak(f"playing {query} song")
    yt_post("/player/play", {"query": query, "queue_more": True, "mode": "song"})


def pause_music():
    yt_post("/player/pause")


def resume_music():
    yt_post("/player/resume")


def stop_music():
    yt_post("/player/stop")

def set_repeat(mode: str):
    """mode: 'one', 'off', or 'all'"""
    global repeat_one
    repeat_one = (mode == "one")
    yt_post("/player/repeat", {"repeat_mode": mode})
    print(f"[action] Repeat mode -> {mode} (repeat_one={repeat_one})")

# ---------- Audio recording (stops on silence) ----------
def record_command() -> np.ndarray:
    print("[mic] Listening... speak now.")
    chunk_size = int(SAMPLE_RATE * 0.1)  # 100 ms chunks
    max_chunks = int(MAX_RECORD_SEC / 0.1)
    silence_limit = int(SILENCE_SECONDS / 0.1)

    frames = []
    silent_chunks = 0
    heard_speech = False

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32") as stream:
        for _ in range(max_chunks):
            data, _ = stream.read(chunk_size)
            frames.append(data.copy())
            rms = float(np.sqrt(np.mean(data ** 2)))

            if rms > SILENCE_THRESHOLD:
                heard_speech = True
                silent_chunks = 0
            elif heard_speech:
                silent_chunks += 1
                if silent_chunks >= silence_limit:
                    break

    return np.concatenate(frames, axis=0) if frames else np.zeros((0, 1), dtype="float32")


def transcribe(audio: np.ndarray) -> str:
    if audio.size == 0:
        return ""
    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLE_RATE, format="WAV")
    buf.seek(0)
    # segments, _ = stt.transcribe(buf, beam_size=1, language="en")
    segments, _ = stt.transcribe(
        buf,
        beam_size=2,
        language="en",
        initial_prompt="play music, play song, pause, stop, resume, continue, lo-fi focus music",
        vad_filter=True,
    )
    return " ".join(seg.text.strip() for seg in segments).strip()


# ---------- Fast keyword router + Ollama fallback ----------
SYSTEM_PROMPT = """You are a music command router. Convert the user's spoken request into a JSON object ONLY.
Allowed actions:
- {"action": "play", "query": "<clean YouTube search query>"}
- {"action": "pause"}
- {"action": "resume"}
- {"action": "stop"}
- {"action": "ignore"}
- {"action": "repeat_on"}
- {"action": "repeat_off"}
- {"action": "song_name"}

Examples:
User: "play something to focus on work" -> {"action": "play", "query": "deep focus instrumental study music"}
User: "put on blinding lights" -> {"action": "play", "query": "The Weeknd Blinding Lights"}
User: "pause the song" -> {"action": "pause"}
User: "continue" -> {"action": "resume"}
User: "uh never mind" -> {"action": "ignore"}
"""


def route_with_ollama(text: str) -> dict:
    print(f"[ollama] Routing: {text}")
    try:
        r = http.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text},
                ],
                "format": "json",
                "stream": False,
            },
        )
        r.raise_for_status()
        content = r.json()["message"]["content"]
        return json.loads(content)
    except Exception as e:
        print(f"[ollama] Error: {e}")
        return {"action": "ignore"}


def handle_text(raw_text: str):
    text = raw_text.lower().strip(" .,!?")
    if not text:
        print("[agent] Heard nothing — resuming music.")
        resume_music()
        return

    print(f'[stt] Heard: "{raw_text}"')

    # 1. Instant keyword bypass (zero LLM wait)
    if text in {"pause", "pause music", "hold on", "wait"}:
        pause_music()
        return
    if text in {"stop", "stop music", "shut up", "quiet"}:
        stop_music()
        return
    if text in {"resume", "continue", "play", "unpause", "keep playing"}:
        resume_music()
        return
    if any(p in text for p in ["repeat this song", "repeat only this song", "loop this song", "repeat on", "turn on repeat"]):
        set_repeat("one")
        speak("repeating this song")
        resume_music()
        return
    if any(p in text for p in ["stop repeating", "repeat off", "turn off repeat", "don't repeat"]):
        set_repeat("off")
        speak("repeat off")
        resume_music()
        return
    if any(p in text for p in ["song name", "what song", "which song", "what's playing", "what is playing", "current song"]):
        speak_current_song(YT_PLAYER_URL)
        resume_music()
        return

    # 2. Let Ollama handle natural/song/mood requests
    cmd = route_with_ollama(raw_text)
    print(f"[ollama] Routed: {cmd}")
    action = cmd.get("action")

    if action == "play":
        query = cmd.get("query") or raw_text
        play_music(query)
    elif action == "pause":
        speak("Pausing song")
        pause_music()
    elif action == "resume":
        speak("Resuming song")
        resume_music()
    elif action == "stop":
        speak("Stopping current song")
        stop_music()
    elif action == "repeat_on":
        set_repeat("one")
        speak("repeating this song")
        resume_music()
    elif action == "repeat_off":
        set_repeat("off")
        speak("repeat off")
        resume_music()
    elif action == "song_name":
        speak_current_song(YT_PLAYER_URL)
        resume_music()   
    else:
        speak_current_song(YT_PLAYER_URL)
        resume_music()


# ---------- Earbud tap handler ----------

def listen_earbud_tap():
    devices = [evdev.InputDevice(p) for p in evdev.list_devices()]
    earbud = next((d for d in devices if "AVRCP" in d.name or "Earbud" in d.name), None)
    if not earbud:
        print("[tap] No Bluetooth AVRCP device found.")
        return

    print(f"[tap] Listening directly on {earbud.path} ({earbud.name})")
    for event in earbud.read_loop():
        if event.type == ecodes.EV_KEY and event.value == 1 and event.code in MEDIA_KEYS:
            print("[tap] Earbud tapped!")
            threading.Thread(target=on_trigger, daemon=True).start()


def set_bt_profile(profile: str):
    subprocess.run(["pactl", "set-card-profile", BT_CARD, profile], check=False)

def on_trigger():
    print("Clicked.")
    if not is_busy.acquire(blocking=False):
        return
    try:
        pause_music()
        speak_listening()
        set_bt_profile(BT_HFP_PROFILE)
        time.sleep(0.6)
        subprocess.run(["pactl", "set-default-source", BT_SOURCE], check=False)
        audio = record_command()
        set_bt_profile(BT_A2DP_PROFILE)
        time.sleep(0.4)
        text = transcribe(audio)
        handle_text(text)
    finally:
        set_bt_profile(BT_A2DP_PROFILE)
        is_busy.release()


def on_key_press(key):
    # Earbud single-tap typically sends media_play_pause
    if key == keyboard.Key.media_play_pause:
        threading.Thread(target=on_trigger, daemon=True).start()


if __name__ == "__main__":
    print("Ready! Tap your earbud (Airdopes 311 Pro) or press ENTER in terminal to speak.")
    threading.Thread(target=listen_earbud_tap, daemon=True).start()

    try:
        while True:
            input()  # Easy manual fallback while testing
            threading.Thread(target=on_trigger, daemon=True).start()
    except KeyboardInterrupt:
        print("\nExiting.")
