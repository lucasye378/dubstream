"""
TTS Generator Agent — DubStream
Generates spoken audio for translated text using Edge-TTS (Microsoft, free, high quality).
"""
import asyncio
import re
from pathlib import Path
from typing import Optional

import config

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False


def get_voice_for_lang(lang: str) -> str:
    """Get Edge-TTS voice for a language code."""
    voices = config.EDGE_TTS_VOICES
    voice = voices.get(lang)
    if not voice:
        # Try to match first 2 chars
        for code, v in voices.items():
            if code.startswith(lang[:2]):
                return v
        # Fallback to English
        return voices.get("en", "en-US-JennyNeural")
    return voice


async def generate_tts_edge(text: str, voice: str, output_path: Path) -> Path:
    """Generate TTS audio using Edge-TTS (async)."""
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(output_path))
    return output_path


def generate_tts(text: str, lang: str, output_path: Path,
                  provider: str = "edge") -> Path:
    """
    Generate TTS audio for given text.

    Args:
        text: Text to speak
        lang: Target language code (e.g., "es")
        output_path: Output MP3 file path
        provider: "edge" (default, high quality) or "gtts" (fallback)

    Returns:
        Path to generated audio file
    """
    if not text.strip():
        raise ValueError("Cannot generate TTS for empty text")

    voice = get_voice_for_lang(lang)
    print(f"[TTS] Generating {lang} audio with voice {voice}...")

    if provider == "edge" and EDGE_TTS_AVAILABLE:
        try:
            asyncio.run(generate_tts_edge(text, voice, output_path))
            print(f"[TTS] Edge-TTS saved → {output_path.name}")
            return output_path
        except Exception as e:
            print(f"[TTS] Edge-TTS failed: {e}, falling back to gTTS")

    if GTTS_AVAILABLE:
        tts = gTTS(text=text, lang=lang[:2])
        tts.save(str(output_path))
        print(f"[TTS] gTTS saved → {output_path.name}")
        return output_path

    raise RuntimeError("No TTS provider available (edge-tts and gTTS both failed)")


def generate_tts_batch(chunks: list[dict], lang: str,
                       output_dir: Path, provider: str = "edge",
                       speed: float = 1.0) -> list[Path]:
    """
    Generate TTS audio for each translated chunk.

    Args:
        chunks: List of {"text": "...", "start": 0.0, "end": 5.5, "translation": "..."}
        lang: Target language code
        output_dir: Directory to save MP3 files
        provider: TTS provider
        speed: Playback speed multiplier (1.0 = normal)

    Returns:
        List of Paths to generated MP3 files (one per chunk)
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    files = []

    total = len(chunks)
    for i, chunk in enumerate(chunks, 1):
        text = chunk.get("translation", "") or chunk.get("text", "")
        if not text.strip():
            continue

        out_path = output_dir / f"chunk_{i:03d}.mp3"
        try:
            generate_tts(text, lang, out_path, provider)
            files.append(out_path)
            print(f"[TTS] [{i}/{total}] ✓ {text[:40]}{'...' if len(text) > 40 else ''}")
        except Exception as e:
            print(f"[TTS] [{i}/{total}] ✗ Failed: {e}")

    print(f"[TTS] Generated {len(files)}/{total} audio chunks")
    return files


if __name__ == "__main__":
    import sys, tempfile
    if len(sys.argv) < 3:
        print("Usage: python tts_generator.py <text> <lang> [output.mp3]")
        sys.exit(1)
    text, lang = sys.argv[1], sys.argv[2]
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(tempfile.gettempdir()) / "tts_test.mp3"
    result = generate_tts(text, lang, out)
    print(f"Output: {result}")
