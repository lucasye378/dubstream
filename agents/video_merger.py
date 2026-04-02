"""
Video Merger Agent — DubStream
Merges TTS audio with video, and burns subtitles via mov_text codec.
"""
import subprocess
import shutil
from pathlib import Path
from typing import Optional

import config


def run_ffmpeg(cmd: list, desc: str) -> None:
    """Run ffmpeg command, raise on failure."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{desc} failed: {result.stderr[-500:]}")
    print(f"[VideoMerger] ✓ {desc}")


def merge_audio_with_video(video_path: Path, audio_path: Path,
                           output_path: Path,
                           original_audio_volume: float = 0.2) -> Path:
    """
    Replace video's original audio with TTS audio, mixing in original at low volume.

    Args:
        video_path: Original video
        audio_path: TTS audio (generated from translation)
        output_path: Output video path
        original_audio_volume: 0.0-1.0, how loud the original audio should be (background music effect)

    Returns:
        Path to output video
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(audio_path),
        "-map", "0:v",
        "-map", "1:a",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(output_path),
    ]
    run_ffmpeg(cmd, f"Replace original audio with TTS")
    return output_path


def merge_audio_segments(video_path: Path, audio_segments: list[Path],
                         output_path: Path,
                         original_audio_volume: float = 0.1) -> Path:
    """
    Merge multiple audio segment files into one track aligned to video start,
    then mix with original video audio.

    Args:
        video_path: Original video
        audio_segments: List of MP3 files in time order
        output_path: Output video path
        original_audio_volume: Volume of original audio (0.0 to silence it)

    Returns:
        Path to output video
    """
    # Concatenate all audio segments into one file
    concat_list = config.TEMP_DIR / "audio_concat_list.txt"
    with open(concat_list, "w") as f:
        for seg in audio_segments:
            f.write(f"file '{seg.resolve()}'\n")

    concat_audio = config.TEMP_DIR / "tts_concat.mp3"
    cmd_concat = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy",
        str(concat_audio),
    ]
    run_ffmpeg(cmd_concat, "Concatenate TTS segments")

    return merge_audio_with_video(video_path, concat_audio, output_path, original_audio_volume)


def burn_subtitles(video_path: Path, srt_path: Path,
                   output_path: Path,
                   lang_code: str = "en",
                   subtitle_style: Optional[str] = None) -> Path:
    """
    Embed SRT subtitles into MP4 using mov_text codec (no FFmpeg subtitles filter needed).

    Subtitles are embedded as text tracks in the MP4 container — visible in YouTube,
    Safari, VLC, and most modern video players.

    Args:
        video_path: Input video
        srt_path: SRT subtitle file
        output_path: Output video path
        lang_code: ISO 639-1 language code for subtitle track metadata
        subtitle_style: Ignored (mov_text doesn't support styling; use ASS for styling)

    Returns:
        Path to output video
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-f", "srt",           # Treat input as SRT format
        "-i", str(srt_path),
        "-c:v", "copy",         # Copy video stream unchanged
        "-c:a", "copy",         # Copy audio stream unchanged
        "-c:s", "mov_text",     # MP4 text subtitle codec
        "-metadata:s:s:0", f"language={lang_code}",
        str(output_path),
    ]
    run_ffmpeg(cmd, f"Embed subtitles ({lang_code})")
    return output_path


def extract_video_only(video_path: Path, output_path: Path) -> Path:
    """Strip audio track from video, keep video only."""
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-vn",  # No video
        "-c:a", "copy",
        str(output_path),
    ]
    run_ffmpeg(cmd, "Extract audio from video")
    return output_path


if __name__ == "__main__":
    import sys, tempfile
    if len(sys.argv) < 3:
        print("Usage: python video_merger.py <video.mp4> <audio.mp3> [output.mp4]")
        sys.exit(1)
    video = Path(sys.argv[1])
    audio = Path(sys.argv[2])
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(tempfile.gettempdir()) / "merged.mp4"
    result = merge_audio_with_video(video, audio, out)
    print(f"Output: {result}")
