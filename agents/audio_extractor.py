"""
Audio Extractor — DubStream
Extracts audio from video files using FFmpeg
"""
import subprocess
from pathlib import Path
from typing import Optional

import config


def get_duration(video_path: Path) -> float:
    """Get video duration in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return float(result.stdout.strip())
    except (ValueError, subprocess.CalledProcessError):
        return 0.0


def extract_audio(video_path: Path, output_path: Optional[Path] = None,
                  sample_rate: int = 16000, channels: int = 1) -> Path:
    """
    Extract audio from video to WAV file.
    
    Args:
        video_path: Input video file
        output_path: Output WAV file (auto-generated if None)
        sample_rate: Target sample rate (Hz)
        channels: Number of audio channels (1=mono)
    
    Returns:
        Path to the extracted WAV file
    """
    if output_path is None:
        output_path = config.TEMP_DIR / f"{video_path.stem}_audio.wav"
    
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-vn",                       # No video
        "-acodec", "pcm_s16le",      # WAV codec
        "-ar", str(sample_rate),     # Sample rate
        "-ac", str(channels),        # Mono
        str(output_path)
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Audio extraction failed: {result.stderr}")
    
    duration = get_duration(output_path)
    print(f"[Audio Extract] Extracted {duration:.1f}s audio → {output_path.name}")
    return output_path


def extract_audio_info(video_path: Path) -> dict:
    """Get audio metadata from video without extracting."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels,duration",
        "-of", "json",
        str(video_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        import json
        try:
            data = json.loads(result.stdout)
            stream = data.get("streams", [{}])[0]
            return {
                "codec": stream.get("codec_name", "unknown"),
                "sample_rate": int(stream.get("sample_rate", 0)),
                "channels": int(stream.get("channels", 0)),
                "duration": float(stream.get("duration", 0)),
            }
        except (json.JSONDecodeError, IndexError):
            pass
    return {}


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python audio_extractor.py <video.mp4>")
        sys.exit(1)
    video = Path(sys.argv[1])
    wav = extract_audio(video)
    print(f"Output: {wav}")
