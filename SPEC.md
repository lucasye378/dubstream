# SPEC.md — DubStream

## 1. Concept & Vision

**DubStream** converts any video into a foreign-language version with AI dubbing — one command, fully autonomous.

Input: video file (MP4/MOV)
Output: dubbed video in target language, with translated voiceover synced to the original speech rhythm.

Target users: Content creators who want to reach global audiences without hiring translators or voice actors.

**Core differentiator:** Most dubbing tools require manual timeline editing. DubStream is fully autonomous — upload, select language, get result.

---

## 2. Product Definition

### What it does (MVP)
1. User uploads a video file
2. Selects target language (EN, ZH, ES, FR, DE, JA, KO, AR, PT, HI, etc.)
3. System runs: audio extract → Whisper transcription → translation → Edge-TTS voice generation → audio mix → output video
4. User downloads the dubbed MP4

### What it does NOT do (v1)
- Lip sync correction (future)
- Multiple speaker separation (future)
-字幕烧录 (subtitle-only mode exists as fallback)

### MVP Language Support
Priority languages: EN, ZH, ES, FR, DE, JA, KO
All others: subtitle-only mode (burn translated subtitles into video, original audio preserved)

---

## 3. Technical Architecture

```
Input Video (MP4/MOV, ≤500MB)
        │
        ▼
┌─────────────────┐
│  Audio Extract  │  FFmpeg → WAV 16kHz mono
└────────┬────────┘
         ▼
┌─────────────────┐
│  Transcription  │  Whisper (faster-whisper or openai-whisper)
└────────┬────────┘
         ▼
┌─────────────────┐
│  Translation    │  Google Translate API (free tier) or DeepL
└────────┬────────┘
         ▼
┌─────────────────┐
│  TTS Generation │  Edge-TTS (Microsoft, free, high quality)
└────────┬────────┘
         ▼
┌─────────────────┐
│  Audio Mix      │  FFmpeg → mix TTS audio with original video
└────────┬────────┘
         ▼
   Output MP4
```

### Fallback Chain
- Whisper unavailable → return error with clear message
- Edge-TTS unavailable → gTTS fallback (lower quality, free)
- Translation API unavailable → return error
- All AI APIs down → subtitle-only mode (burn SRT subtitles, original audio kept)

### File Storage
- Input/output files stored locally in `data/` directory
- Auto-cleanup of temp files after 24h
- Max file size: 500MB (enforced at upload)

---

## 4. API Design

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/dub/upload` | Upload video → returns `jobId` |
| GET | `/api/dub/status/:jobId` | Check processing status |
| GET | `/api/dub/download/:jobId` | Download dubbed video |
| GET | `/api/dub/languages` | List supported languages + mode (dub vs subtitle) |
| DELETE | `/api/dub/job/:jobId` | Cancel/delete job |

### Request/Response Shapes

**POST /api/dub/upload**
```json
// Request (multipart/form-data)
{
  "video": <file>,
  "targetLanguage": "es"
}
// Response
{
  "jobId": "uuid",
  "status": "queued",
  "estimatedSeconds": 120
}
```

**GET /api/dub/status/:jobId**
```json
{
  "jobId": "uuid",
  "status": "processing" | "completed" | "failed",
  "progress": 65,
  "stage": "transcribing" | "translating" | "tts" | "mixing",
  "resultUrl": "https://..." // when completed
}
```

### Error Handling
- File too large (>500MB): 413
- Unsupported format: 415
- Language not supported: 400
- Processing failed: 500 with stage info

---

## 5. Pipeline Stages

### Stage 1: Audio Extract
- FFmpeg extract audio track → WAV 16kHz mono
- Also extract video without audio for final merge
- Keep original audio for reference timing

### Stage 2: Transcription
- Whisper model: `base` (fast) or `medium` (accurate)
- Output: `{"segments": [{"start": 0.0, "end": 5.5, "text": "Hello world"}]}`
- Language detection from Whisper

### Stage 3: Translation
- Per-segment translation with timing preserved
- Google Translate free API (no key needed for limited use)
- DeepL as paid alternative

### Stage 4: TTS Generation
- Edge-TTS: `en-US-AriaNeural` or equivalent in target language
- Per-segment audio generation, matching original segment timing
- Output: list of audio segments with timestamps

### Stage 5: Audio Mix & Merge
- Replace original audio with TTS audio
- Basic timing alignment (TTS audio length may differ from original)
- Mix with original background audio if present
- FFmpeg final encode → MP4 H.264

---

## 6. Tech Stack

- **Runtime**: Node.js (single process, no native dependencies beyond FFmpeg)
- **API**: Fastify (轻量, streaming 支持)
- **Storage**: Local filesystem (`data/` directory)
- **FFmpeg**: Must be installed on system (`ffmpeg -version` check at startup)
- **Whisper**: `faster-whisper` Python subprocess (或 `openai-whisper` npm 包)
- **Translation**: Google Translate (axios call) 或 DeepL SDK
- **TTS**: Edge-TTS via Python script 或 `edge-tts` npm
- **File handling**: `multipart/form-data` via Fastify

### Environment Variables
```
FFMPEG_PATH=/usr/local/bin/ffmpeg  (auto-detected)
DEEPL_API_KEY=                    (optional, DeepL fallback)
GOOGLE_TRANSLATE_API_KEY=         (optional)
MAX_FILE_SIZE_MB=500
TEMP_DIR=./data/temp
OUTPUT_DIR=./data/output
```

---

## 7. Project Structure

```
ARTIFACTS/projects/dubstream/
├── SPEC.md
├── README.md
├── package.json
├── tsconfig.json
├── .env.example
├── src/
│   ├── index.ts              # Fastify entry, routes
│   ├── pipeline/
│   │   ├── extractor.ts       # Stage 1: FFmpeg audio extract
│   │   ├── transcriber.ts    # Stage 2: Whisper
│   │   ├── translator.ts     # Stage 3: Translation
│   │   ├── tts.ts            # Stage 4: Edge-TTS
│   │   └── merger.ts         # Stage 5: FFmpeg merge
│   ├── jobs/
│   │   ├── manager.ts        # Job queue + status tracking
│   │   └── store.ts          # In-memory job store (Map)
│   ├── utils/
│   │   ├── ffmpeg.ts         # FFmpeg wrapper
│   │   ├── env.ts            # Env var loading
│   │   └── cleanup.ts        # Temp file cleanup cron
│   └── types/
│       └── index.ts
├── scripts/
│   ├── whisper.sh            # Whisper transcription script
│   └── edge-tts.sh           # Edge-TTS script
└── data/
    ├── temp/                  # Intermediate files
    └── output/                # Final dubbed videos
```

---

## 8. Implementation Phases

### Phase 1: API Skeleton + Audio Extract
- Fastify setup with file upload
- FFmpeg audio extraction
- Language list endpoint
- E2E: upload video → verify WAV extracted

### Phase 2: Transcription
- Whisper integration
- `/api/dub/status/:jobId` updates
- E2E: verify transcript segments

### Phase 3: Translation + TTS
- Translation API integration
- Edge-TTS integration
- Segment-by-segment processing

### Phase 4: Final Merge + Download
- FFmpeg audio mix + video merge
- Download endpoint
- Result URL generation

### Phase 5: Polish + Error Handling
- Fallback modes (subtitle-only when TTS fails)
- Error recovery at each stage
- Cleanup cron job
- README + E2E test

---

## 9. Acceptance Criteria

### Phase 1 E2E
```
POST /api/dub/upload (video file, targetLanguage=es)
  → jobId returned, status=queued

GET /api/dub/status/:jobId
  → status transitions: queued → extracting → ...
  → stage field updates correctly
```

### Phase 4 E2E (full pipeline)
```
POST /api/dub/upload (≤500MB MP4, targetLanguage=es)
  → within estimated time, status=completed
  → GET /api/dub/download/:jobId returns valid MP4
  → dubbed audio plays in Spanish
  → original video length ≈ dubbed video length (±10%)
```

### Error Cases
```
Upload >500MB file → 413 error
Upload .txt file → 415 error
Unsupported language (e.g., "xyz") → 400 error
Whisper unavailable → graceful error message
```

---

## 10. Status

- [ ] Phase 1: API Skeleton + Audio Extract
- [ ] Phase 2: Transcription
- [ ] Phase 3: Translation + TTS
- [ ] Phase 4: Final Merge + Download
- [ ] Phase 5: Polish + Error Handling + README
