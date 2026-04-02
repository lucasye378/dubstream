# config.py — DubStream
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"
TEMP_DIR = PROJECT_ROOT / "data" / "temp"

TEMP_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Translation API
# Options: "google" (free, no key), "mymemory" (free, rate-limited), "deepl" (paid)
TRANSLATION_PROVIDER = os.environ.get("DUBSTREAM_TRANSLATION_PROVIDER", "google")

# DeepL API (if using deepl)
DEEPL_API_KEY = os.environ.get("DEEPL_API_KEY", "")

# TTS — prefer edge-tts (high quality, no API key)
TTS_PROVIDER = "edge"  # "edge" | "gtts"

# Supported languages for TTS (edge-tts)
EDGE_TTS_VOICES = {
    "en": "en-US-JennyNeural",
    "es": "es-ES-AlvaroNeural",
    "fr": "fr-FR-DeniseNeural",
    "de": "de-DE-KatjaNeural",
    "it": "it-IT-ElsaNeural",
    "pt": "pt-BR-FranciscaNeural",
    "ja": "ja-JP-NanamiNeural",
    "ko": "ko-KR-SunHiNeural",
    "zh": "zh-CN-XiaoxiaoNeural",
    "ar": "ar-SA-ZariydaNeural",
    "hi": "hi-IN-MadhurNeural",
    "ru": "ru-RU-DariyaNeural",
    "nl": "nl-NL-ColetteNeural",
    "pl": "pl-PL-AgnieszkaNeural",
    "tr": "tr-TR-AhmetNeural",
    "vi": "vi-VN-HoaiMyNeural",
    "th": "th-TH-PremwadeeNeural",
    "id": "id-ID-GadisNeural",
    "ms": "ms-MY-YasminNeural",
}

# Google Translate target languages (for subtitle template mode)
GOOGLE_LANG_CODES = {
    "es": "es", "fr": "fr", "de": "de", "it": "it", "pt": "pt",
    "ja": "ja", "ko": "ko", "zh": "zh-CN", "ar": "ar", "hi": "hi",
    "ru": "ru", "nl": "nl", "pl": "pl", "tr": "tr", "vi": "vi",
    "th": "th", "id": "id", "ms": "ms", "en": "en"
}
