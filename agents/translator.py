"""
Translator Agent — DubStream
Translates text using free HTTP APIs (Google Translate / MyMemory)
No API keys required for basic usage.
"""
import json
import time
import urllib.parse
from typing import Optional

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

import config


def translate_with_google(text: str, target_lang: str = "es") -> Optional[str]:
    """Translate using Google Translate web endpoint (no API key)."""
    if not HTTPX_AVAILABLE or not text.strip():
        return None
    
    # Google Translate AJAX endpoint
    url = "https://translate.googleapis.com/translate_a/single"
    params = {
        "client": "gtx",
        "sl": "auto",
        "tl": target_lang,
        "dt": "t",
        "q": text,
    }
    
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 200:
                data = resp.json()
                # Response is [[translations], None, ...]
                if data and data[0]:
                    return "".join(item[0] for item in data[0])
    except Exception as e:
        print(f"[Translator] Google Translate error: {e}")
    
    return None


def translate_with_mymemory(text: str, target_lang: str = "es", 
                             source_lang: str = "en") -> Optional[str]:
    """Translate using MyMemory free API (rate: 500 chars/min)."""
    if not HTTPX_AVAILABLE or not text.strip():
        return None
    
    url = "https://api.mymemory.translated.net/get"
    params = {
        "q": text[:500],  # MyMemory limit per request
        "langpair": f"{source_lang}|{target_lang}",
    }
    
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("responseStatus") == 200:
                    return data["responseData"]["translatedText"]
    except Exception as e:
        print(f"[Translator] MyMemory error: {e}")
    
    return None


def translate_text(text: str, target_lang: str = "es", 
                   source_lang: str = "auto") -> str:
    """
    Translate text to target language.
    Tries Google Translate first, falls back to MyMemory.
    
    Args:
        text: Text to translate
        target_lang: Target language code (e.g., "es", "fr", "zh")
        source_lang: Source language code (auto-detect if "auto")
    
    Returns:
        Translated text (original if translation fails)
    """
    if not text.strip():
        return text
    
    # Normalize lang code
    lang_map = config.GOOGLE_LANG_CODES
    target = lang_map.get(target_lang, target_lang)
    
    print(f"[Translator] Translating to {target_lang} ({len(text)} chars)...")
    
    # Try Google Translate
    result = translate_with_google(text, target)
    if result:
        print(f"[Translator] Google Translate success")
        return result
    
    # Fall back to MyMemory
    source = "en" if source_lang == "auto" else source_lang
    result = translate_with_mymemory(text, target, source)
    if result:
        print(f"[Translator] MyMemory success")
        return result
    
    print(f"[Translator] ⚠️ All translation APIs failed, returning original text")
    return text


def translate_batch(texts: list, target_lang: str = "es",
                    source_lang: str = "auto", delay: float = 0.3) -> list:
    """
    Translate a batch of texts with rate limiting.
    
    Args:
        texts: List of text strings to translate
        target_lang: Target language code
        source_lang: Source language code
        delay: Seconds between requests (rate limit protection)
    
    Returns:
        List of translated texts (same order as input)
    """
    results = []
    total = len(texts)
    
    for i, text in enumerate(texts, 1):
        print(f"[Translator] [{i}/{total}] {text[:40]}{'...' if len(text) > 40 else ''}")
        translated = translate_text(text, target_lang, source_lang)
        results.append(translated)
        
        if i < total and delay > 0:
            time.sleep(delay)
    
    return results


if __name__ == "__main__":
    test_texts = [
        "Hello, welcome to my channel!",
        "Today we're going to talk about AI.",
        "Don't forget to like and subscribe!",
    ]
    results = translate_batch(test_texts, "es")
    for orig, trans in zip(test_texts, results):
        print(f"\nEN: {orig}\nES: {trans}")
