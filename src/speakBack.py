import wave
from pathlib import Path
from piper import PiperVoice
import soundfile as sf
import sounddevice as sd
import io

TTS_MODEL = "en_US-lessac-medium.onnx"
print(f"Loading Piper TTS ({TTS_MODEL})...")
tts = PiperVoice.load(TTS_MODEL)

# Pre-render "listening" once so earbud tap feedback is instant
LISTENING_WAV = Path("listening.wav")
if not LISTENING_WAV.exists():
    with wave.open(str(LISTENING_WAV), "wb") as wf:
        tts.synthesize_wav("listening", wf)

def speak(text: str):
    """Synthesize and play text immediately over the default audio output (A2DP)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        tts.synthesize_wav(text, wf)
    buf.seek(0)
    data, sr = sf.read(buf, dtype="float32")
    sd.play(data, sr)
    sd.wait()


def speak_listening():
    """Zero-latency cached playback of 'listening'."""
    data, sr = sf.read(str(LISTENING_WAV), dtype="float32")
    sd.play(data, sr)
    sd.wait()