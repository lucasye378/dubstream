"""
Subtitle Writer Agent — DubStream
Generates SRT subtitle files from transcript segments.
"""
from pathlib import Path
from typing import Optional


def format_timestamp(seconds: float) -> str:
    """Convert float seconds to SRT timestamp format: HH:MM:SS,mmm"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def create_srt_from_segments(segments: list[dict],
                              output_path: Optional[Path] = None) -> Path:
    """
    Write segments to SRT subtitle file.

    Args:
        segments: [{"start": 0.0, "end": 5.5, "text": "..."}] or
                  [{"start": 0.0, "end": 5.5, "text": "...", "translation": "..."}]
        output_path: Path for .srt file

    Returns:
        Path to the written SRT file
    """
    if output_path is None:
        output_path = Path("subtitles.srt")

    with open(output_path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, 1):
            text = seg.get("translation", "") or seg.get("text", "")
            if not text.strip():
                continue
            start_ts = format_timestamp(seg["start"])
            end_ts = format_timestamp(seg["end"])
            f.write(f"{i}\n{start_ts} --> {end_ts}\n{text}\n\n")

    print(f"[SubtitleWriter] Wrote {i} subtitles → {output_path.name}")
    return output_path


def create_subtitle_file(segments: list[dict], output_path: Path) -> Path:
    """Alias for create_srt_from_segments (matches __init__.py reference)."""
    return create_srt_from_segments(segments, output_path)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python subtitle_writer.py <output.srt>")
        sys.exit(1)
    test_segments = [
        {"start": 0.0, "end": 3.5, "text": "Welcome to my channel!"},
        {"start": 3.5, "end": 7.0, "text": "Today we talk about AI."},
        {"start": 7.0, "end": 10.0, "text": "Don't forget to subscribe."},
    ]
    out = Path(sys.argv[1])
    create_srt_from_segments(test_segments, out)
    print(out.read_text())
