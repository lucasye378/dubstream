---
title: DubStream
emoji: 🎬
colorFrom: purple
colorTo: blue
sdk: streamlit
sdk_version: 1.32.0
app_file: streamlit_app.py
pinned: false
---

# DubStream

**One command to dub any video into a foreign language.**

```bash
python main.py --input video.mp4 --lang es
```

Input: MP4/MOV with English speech → Output: MP4 with Spanish voiceover.

---

## Features

- **AI Voice Dubbing** — Whisper transcription + Google Translate + Edge-TTS (Microsoft)
- **Multi-language** — 19 languages: es, en, fr, de, it, pt, ja, ko, zh, ar, hi, ru, nl, pl, tr, vi, th, id, ms
- **Subtitle Fallback** — If TTS voice unavailable, burns translated subtitles into the MP4 (mov_text codec)
- **Pure CLI** — No server, no account, no API key required
- **Local-only** — All processing on your machine (macOS/Linux)

---

## Installation

### Prerequisites

- Python 3.9+
- FFmpeg (`brew install ffmpeg`)
- Internet connection (for Google Translate + Edge-TTS)

### Dependencies

```bash
pip install faster-whisper edge-tts httpx
```

Or install all at once:
```bash
pip install -r requirements.txt
```

### Optional dependencies

| Package | Purpose | Install |
|---------|---------|---------|
| `faster-whisper` | Accurate transcription (default) | `pip install faster-whisper` |
| `edge-tts` | High-quality AI voice (default) | `pip install edge-tts` |
| `gTTS` | Fallback TTS if edge-tts fails | `pip install gtts` |

Without `faster-whisper`, transcription falls back to template mode (5-second intervals).

---

## Quick Start

```bash
# Spanish dubbing
python main.py --input video.mp4 --lang es

# Japanese dubbing
python main.py --input video.mp4 --lang ja

# Chinese subtitles only (no TTS voice available)
python main.py --input video.mp4 --lang zh --subtitle-only

# Keep temp files for debugging
python main.py --input video.mp4 --lang fr --keep-temp
```

---

## CLI Options

| Flag | Description |
|------|-------------|
| `--input`, `-i` | Input video file (required) |
| `--lang`, `-l` | Target language code (required) |
| `--subtitle-only` | Skip TTS, only burn translated subtitles |
| `--keep-temp` | Keep intermediate files after completion |
| `--force` | Overwrite output without asking |

---

## Supported Languages

| Code | Language | Voice |
|------|----------|-------|
| `es` | Spanish | es-ES-AlvaroNeural |
| `en` | English | en-US-JennyNeural |
| `fr` | French | fr-FR-DeniseNeural |
| `de` | German | de-DE-KatjaNeural |
| `it` | Italian | it-IT-ElsaNeural |
| `pt` | Portuguese | pt-BR-FranciscaNeural |
| `ja` | Japanese | ja-JP-NanamiNeural |
| `ko` | Korean | ko-KR-SunHiNeural |
| `zh` | Chinese | zh-CN-XiaoxiaoNeural |
| `ar` | Arabic | ar-SA-ZariydaNeural |
| `hi` | Hindi | hi-IN-MadhurNeural |
| `ru` | Russian | ru-RU-DariyaNeural |
| `nl` | Dutch | nl-NL-ColetteNeural |
| `pl` | Polish | pl-PL-AgnieszkaNeural |
| `tr` | Turkish | tr-TR-AhmetNeural |
| `vi` | Vietnamese | vi-VN-HoaiMyNeural |
| `th` | Thai | th-TH-PremwadeeNeural |
| `id` | Indonesian | id-ID-GadisNeural |
| `ms` | Malay | ms-MY-YasminNeural |

---

## How It Works

```
video.mp4
    │
    ▼ Stage 1: Audio Extract
audio.wav  (FFmpeg, 16kHz mono)
    │
    ▼ Stage 2: Transcribe
[{"start": 0.0, "end": 5.5, "text": "Hello world"}]
    │
    ▼ Stage 3: Translate
[{"start": 0.0, "end": 5.5, "text": "Hola mundo"}]
    │
    ▼ Stage 4: TTS
chunk_001.mp3  (Edge-TTS)
    │
    ▼ Stage 5: Merge
output_dubbed_es.mp4  (FFmpeg, replaces original audio)
```

If Edge-TTS voice is unavailable → automatic fallback to subtitle mode:
```
video.mp4 + SRT → output_subtitled_xx.mp4  (mov_text embedded in MP4)
```

---

## Output

- **TTS mode**: `output/{stem}_dubbed_{lang}.mp4` — original video with dubbed audio replacing original
- **Subtitle mode**: `output/{stem}_subtitled_{lang}.mp4` — original video with translated subtitles embedded as `mov_text` track

---

## E2E Test

```bash
# Create a test video (macOS)
say -v Alex -o /tmp/speech.aiff "Welcome to my channel. Today we're going to explore AI."
ffmpeg -y \
  -f lavfi -i "color=c=#1a1a2e:s=1280x720:d=10" \
  -i /tmp/speech.aiff \
  -c:v libx264 -pix_fmt yuv420p -r 30 \
  -c:a aac \
  /tmp/test_video.mp4

# Run dubbing
python main.py --input /tmp/test_video.mp4 --lang zh
# → output/test_video_dubbed_zh.mp4
```

---

## Architecture

```
dubstream/
├── main.py                    # CLI entry point
├── pipeline.py                # 5-stage orchestrator
├── config.py                 # Language codes, API settings
├── agents/
│   ├── audio_extractor.py   # FFmpeg audio extraction
│   ├── transcriber.py        # faster-whisper transcription
│   ├── translator.py         # Google Translate / MyMemory
│   ├── tts_generator.py     # Edge-TTS + gTTS fallback
│   ├── subtitle_writer.py    # SRT file generation
│   └── video_merger.py      # FFmpeg audio merge + mov_text embed
├── data/temp/               # Intermediate files (cleaned after run)
└── output/                  # Final dubbed videos
```

---

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `No speech detected` | Silent video | Use a video with clear speech |
| `TTS error` | No internet | Check connection; subtitles used as fallback |
| `No TTS voice for 'xx'` | Unsupported language | Use `--subtitle-only` |
| `FFmpeg not found` | FFmpeg not installed | `brew install ffmpeg` |
| `subtitles filter not found` | (Legacy FFmpeg) | Use `--subtitle-only` (mov_text is used by default) |
# Test change
