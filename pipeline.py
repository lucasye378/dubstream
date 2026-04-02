"""
DubStream Pipeline — Orchestrates all stages
"""
import shutil
import sys
from pathlib import Path

import config
from agents.audio_extractor import extract_audio, get_duration
from agents.transcriber import transcribe_segments
from agents.translator import translate_batch
from agents.tts_generator import generate_tts_batch
from agents.subtitle_writer import create_srt_from_segments
from agents.video_merger import merge_audio_with_video


class DubStreamError(Exception):
    """Base exception for DubStream pipeline errors."""
    pass


class StageError(DubStreamError):
    """Raised when a pipeline stage fails."""
    def __init__(self, stage: int, name: str, message: str):
        self.stage = stage
        self.name = name
        super().__init__(f"[Stage {stage}/5] {name} failed: {message}")


def _tts_available(lang: str) -> bool:
    """Check if Edge-TTS voice is available for language."""
    try:
        import edge_tts
        voice = config.EDGE_TTS_VOICES.get(lang)
        if not voice:
            # Try to match first 2 chars
            for code, v in config.EDGE_TTS_VOICES.items():
                if code.startswith(lang[:2]):
                    voice = v
                    break
        return voice is not None
    except Exception:
        return False


def run_full_pipeline(video_path: Path, target_lang: str = "es",
                     keep_temp: bool = False) -> Path:
    """
    Run the full dubbing pipeline with automatic fallback to subtitle mode.

    Pipeline stages:
      1. Extract audio (FFmpeg)
      2. Transcribe (Whisper)
      3. Translate (Google Translate / MyMemory)
      4. Generate TTS (Edge-TTS → gTTS → subtitle fallback)
      5. Merge with video (FFmpeg)

    Args:
        video_path: Input video (MP4/MOV)
        target_lang: Target language code (e.g., "es", "zh", "fr")
        keep_temp: If True, keep intermediate files after completion

    Returns:
        Path to the final dubbed video
    """
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    stem = video_path.stem
    temp_dir = config.TEMP_DIR / stem
    temp_dir.mkdir(parents=True, exist_ok=True)
    output_dir = config.OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    subtitle_mode = False

    print(f"\n{'='*50}")
    print(f"DUBSTREAM — {stem} → {target_lang}")
    print(f"{'='*50}\n")

    # ── Stage 1: Extract Audio ─────────────────────────────────
    print(f"[Stage 1/5] Extracting audio...")
    try:
        audio_path = extract_audio(video_path, temp_dir / f"{stem}_audio.wav")
    except Exception as e:
        raise StageError(1, "Audio Extraction", str(e))

    # ── Stage 2: Transcribe ───────────────────────────────────
    print(f"[Stage 2/5] Transcribing (Whisper)...")
    try:
        chunks = transcribe_segments(audio_path, language="en")
    except Exception as e:
        raise StageError(2, "Transcription", (
            f"Whisper failed: {e}\n"
            "  → Install: pip install faster-whisper"
        ))

    if not chunks or all(not c.get("text", "").strip() for c in chunks):
        raise StageError(2, "Transcription", "No speech detected in video")

    print(f"[Stage 2/5] ✓ {len(chunks)} segments transcribed")

    # ── Stage 3: Translate ─────────────────────────────────────
    print(f"[Stage 3/5] Translating to {target_lang}...")
    original_texts = [c.get("text", "") or "" for c in chunks]
    try:
        translated_texts = translate_batch(
            original_texts,
            target_lang=target_lang,
            source_lang="en",
            delay=0.3,
        )
    except Exception as e:
        raise StageError(3, "Translation", str(e))

    if not any(translated_texts):
        raise StageError(3, "Translation", "All translation API calls returned empty")

    for chunk, translated in zip(chunks, translated_texts):
        chunk["translation"] = translated

    print(f"[Stage 3/5] ✓ All segments translated")

    # ── Stage 4: Generate TTS ─────────────────────────────────
    print(f"[Stage 4/5] Generating TTS audio...")

    if not _tts_available(target_lang):
        print(f"[Stage 4/5] ⚠️  No TTS voice for '{target_lang}', switching to subtitle mode")
        subtitle_mode = True
    else:
        try:
            tts_dir = temp_dir / "tts_chunks"
            tts_files = generate_tts_batch(chunks, target_lang, tts_dir, provider="edge")
            if not tts_files:
                print(f"[Stage 4/5] ⚠️  TTS returned no files, switching to subtitle mode")
                subtitle_mode = True
        except Exception as e:
            print(f"[Stage 4/5] ⚠️  TTS error: {e}")
            print(f"[Stage 4/5] ⚡ Falling back to subtitle mode")
            subtitle_mode = True

    # ── Stage 5: Merge with Video ─────────────────────────────
    print(f"[Stage 5/5] Merging audio with video...")

    if subtitle_mode:
        # Subtitle fallback: burn translated subtitles, keep original audio
        print(f"[Stage 5/5] 🎬 Subtitle mode: burning subtitles into video...")
        srt_path = temp_dir / f"{stem}_{target_lang}.srt"
        create_srt_from_segments(chunks, srt_path)

        output_path = output_dir / f"{stem}_subtitled_{target_lang}.mp4"
        from agents.video_merger import burn_subtitles
        try:
            burn_subtitles(video_path, srt_path, output_path, lang_code=target_lang)
        except Exception as e:
            raise StageError(5, "Subtitle Burning", str(e))

        print(f"[Stage 5/5] ✓ Subtitles burned → {output_path.name}")
    else:
        # Normal: replace original audio with TTS
        print(f"[Stage 5/5] 🎤 TTS mode: replacing original audio with dubbed voiceover...")
        from agents.video_merger import merge_audio_with_video
        from agents.tts_generator import generate_tts
        import asyncio

        # Concatenate TTS chunks into one audio
        concat_list = temp_dir / "tts_concat_list.txt"
        with open(concat_list, "w") as f:
            for seg in tts_files:
                f.write(f"file '{seg.resolve()}'\n")

        import subprocess
        concat_audio = temp_dir / f"{stem}_tts_concat.mp3"
        result = subprocess.run([
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            str(concat_audio),
        ], capture_output=True, text=True)
        if result.returncode != 0:
            raise StageError(5, "Audio Concatenation", result.stderr[-300:])

        output_path = output_dir / f"{stem}_dubbed_{target_lang}.mp4"
        try:
            merge_audio_with_video(video_path, concat_audio, output_path,
                                 original_audio_volume=0.0)
        except Exception as e:
            raise StageError(5, "Video Merge", str(e))

        print(f"[Stage 5/5] ✓ TTS audio merged → {output_path.name}")

    # ── Cleanup ───────────────────────────────────────────────
    if keep_temp:
        print(f"\n[Cleanup] Keeping temp files in {temp_dir}")
    else:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print(f"\n[Cleanup] Removed temp files")

    print(f"\n{'='*50}")
    mode_str = "subtitles" if subtitle_mode else "TTS dubbing"
    print(f"✅ DONE ({mode_str}) → {output_path.name}")
    print(f"{'='*50}")
    return output_path


def run_subtitle_pipeline(video_path: Path, target_lang: str = "es") -> Path:
    """
    Subtitle-only pipeline: burn translated subtitles without TTS.
    Pure FFmpeg + translation API — no ML models needed.
    """
    video_path = Path(video_path)
    stem = video_path.stem
    temp_dir = config.TEMP_DIR / stem
    temp_dir.mkdir(parents=True, exist_ok=True)
    output_dir = config.OUTPUT_DIR

    print(f"\n[Subtitle Mode] {stem} → {target_lang} (subtitles only)")

    audio_path = extract_audio(video_path, temp_dir / f"{stem}_audio.wav")

    try:
        chunks = transcribe_segments(audio_path)
    except Exception as e:
        print(f"[Subtitle Mode] Whisper unavailable ({e}), using template mode")
        duration = get_duration(video_path)
        chunks = []
        t = 0.0
        while t < duration:
            chunks.append({"start": t, "end": min(t + 5.0, duration), "text": ""})
            t += 5.0

    original_texts = [c.get("text", "") or f"[segment {i}]" for i, c in enumerate(chunks)]
    translated = translate_batch(original_texts, target_lang=target_lang, delay=0.3)
    for chunk, text in zip(chunks, translated):
        chunk["translation"] = text

    srt_path = temp_dir / f"{stem}_{target_lang}.srt"
    create_srt_from_segments(chunks, srt_path)

    output_path = output_dir / f"{stem}_subtitled_{target_lang}.mp4"
    from agents.video_merger import burn_subtitles
    burn_subtitles(video_path, srt_path, output_path, lang_code=target_lang)

    shutil.rmtree(temp_dir, ignore_errors=True)
    print(f"✅ Subtitle mode done → {output_path.name}")
    return output_path


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python pipeline.py <video.mp4> <lang>")
        sys.exit(1)
    run_full_pipeline(Path(sys.argv[1]), sys.argv[2])
