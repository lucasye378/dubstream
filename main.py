#!/usr/bin/env python3
"""
DubStream CLI
Usage:
  python main.py --input video.mp4 --lang es
  python main.py --input video.mp4 --lang zh --subtitle-only
  python main.py --input video.mp4 --lang fr --keep-temp
"""
import argparse
import sys
from pathlib import Path

# Ensure the dubstream package is importable
sys.path.insert(0, str(Path(__file__).parent))

from pipeline import run_full_pipeline, run_subtitle_pipeline, DubStreamError, StageError


SUPPORTED_LANGS = [
    "es", "en", "fr", "de", "it", "pt", "ja", "ko", "zh",
    "ar", "hi", "ru", "nl", "pl", "tr", "vi", "th", "id", "ms"
]


def main():
    parser = argparse.ArgumentParser(
        description="DubStream — One command to dub any video",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --input video.mp4 --lang es
  python main.py --input video.mp4 --lang ja --subtitle-only
  python main.py --input video.mp4 --lang fr --keep-temp

Supported languages: """ + ", ".join(SUPPORTED_LANGS) + """
"""
    )
    parser.add_argument("--input", "-i", required=True,
                       help="Input video file (MP4, MOV, MKV, AVI)")
    parser.add_argument("--lang", "-l", required=True,
                       help="Target language code (e.g., es, zh, fr)")
    parser.add_argument("--subtitle-only", action="store_true",
                       help="Skip TTS dubbing — only burn translated subtitles")
    parser.add_argument("--keep-temp", action="store_true",
                       help="Keep intermediate files in data/temp/ after completion")
    parser.add_argument("--force", action="store_true",
                       help="Overwrite output file without asking")

    args = parser.parse_args()

    # Validate input
    video_path = Path(args.input)
    if not video_path.exists():
        print(f"❌ Error: File not found: {video_path}")
        sys.exit(1)

    if video_path.suffix.lower() not in [".mp4", ".mov", ".mkv", ".avi"]:
        print(f"❌ Error: Unsupported format '{video_path.suffix}'. Use MP4, MOV, MKV, or AVI.")
        sys.exit(1)

    lang = args.lang.lower()
    if lang not in SUPPORTED_LANGS:
        print(f"❌ Error: Unsupported language '{lang}'.")
        print(f"   Supported: {', '.join(SUPPORTED_LANGS)}")
        sys.exit(1)

    print(f"\n🎬 DubStream — {video_path.name} → {lang}")

    try:
        if args.subtitle_only:
            print(f"\nℹ️  Subtitle-only mode requested (no TTS)")
            output_path = run_subtitle_pipeline(video_path, lang)
        else:
            output_path = run_full_pipeline(video_path, lang, keep_temp=args.keep_temp)

        print(f"\n📦 Output: {output_path}")
        print(f"   Size: {output_path.stat().st_size / 1024 / 1024:.1f} MB")

    except StageError as e:
        print(f"\n❌ Pipeline error: {e}")
        print(f"\n   Hint: {get_hint(e)}")
        sys.exit(1)
    except DubStreamError as e:
        print(f"\n❌ Pipeline error: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Cancelled by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def get_hint(e: StageError) -> str:
    """Return actionable hint based on failed stage."""
    hints = {
        1: "Make sure FFmpeg is installed: brew install ffmpeg",
        2: "Install faster-whisper: pip install faster-whisper",
        3: "Check internet connection (Google Translate / MyMemory requires network)",
        4: "TTS unavailable for this language — will use subtitle mode automatically",
        5: "Check FFmpeg version: ffmpeg -version",
    }
    return hints.get(e.stage, "Check the error message above for details.")


if __name__ == "__main__":
    main()
