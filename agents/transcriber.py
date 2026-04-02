"""
Transcriber Agent — DubStream
Converts speech in video to text with timestamps using faster-whisper.
"""
import json
from pathlib import Path
from typing import Optional

import config

# Optional: try faster-whisper first, fall back to openai-whisper
try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    try:
        import openai
        WHISPER_AVAILABLE = True  # openai Whisper also available
    except ImportError:
        pass

_model = None


def get_whisper_model():
    """Singleton model loader — downloads on first call."""
    global _model
    if _model is None:
        print("[Transcriber] Loading Whisper model (small)... (first run downloads ~140MB)")
        # Use small model — good balance of speed and accuracy
        _model = WhisperModel("small", device="cpu", compute_type="int8")
    return _model


def transcribe_audio(audio_path: Path, language: Optional[str] = None) -> dict:
    """
    Transcribe audio file to text with word-level timestamps.

    Args:
        audio_path: Path to WAV/MP3 audio file
        language: Source language code (auto-detect if None)

    Returns:
        {"text": "...", "segments": [{"start": 0.0, "end": 5.5, "text": "..."}]}
    """
    if not WHISPER_AVAILABLE:
        raise RuntimeError("Neither faster-whisper nor openai is installed")

    model = get_whisper_model()
    sample_rate = 16000

    print(f"[Transcriber] Transcribing {audio_path.name}...")
    kwargs = {"language": language} if language else {}
    segments, info = model.transcribe(str(audio_path), **kwargs)

    if not language:
        print(f"[Transcriber] Detected language: {info.language} ({info.language_probability:.0%})")

    result = {
        "text": "",
        "segments": [],
    }

    for seg in segments:
        result["segments"].append({
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
        })

    result["text"] = " ".join(s["text"] for s in result["segments"])
    print(f"[Transcriber] Done — {len(result['segments'])} segments, {len(result['text'])} chars")

    return result


def transcribe_segments(audio_path: Path, language: Optional[str] = None,
                       max_chars: int = 500) -> list[dict]:
    """
    Transcribe and group into segments of ~max_chars for translation.

    Returns:
        [{"start": 0.0, "end": 5.5, "text": "...", "translation": ""}, ...]
    """
    result = transcribe_audio(audio_path, language)

    # Group small segments together for more natural TTS chunks
    chunks = []
    current_chunk = {"start": None, "end": None, "text": ""}

    for seg in result["segments"]:
        if current_chunk["start"] is None:
            current_chunk["start"] = seg["start"]

        candidate = current_chunk["text"] + " " + seg["text"]
        if len(candidate) <= max_chars:
            current_chunk["text"] = candidate.strip()
            current_chunk["end"] = seg["end"]
        else:
            if current_chunk["text"]:
                current_chunk["text"] = current_chunk["text"].strip()
                chunks.append(dict(current_chunk))
            current_chunk = {"start": seg["start"], "end": seg["end"], "text": seg["text"]}

    # Don't forget the last chunk
    if current_chunk["text"]:
        chunks.append(current_chunk)

    print(f"[Transcriber] Grouped into {len(chunks)} translation chunks")
    return chunks


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python transcriber.py <audio.wav>")
        sys.exit(1)
    audio = Path(sys.argv[1])
    result = transcribe_audio(audio)
    print(json.dumps(result, indent=2, ensure_ascii=False))
