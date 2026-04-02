#!/usr/bin/env python3
"""
DubStream Web UI — Streamlit
Run: streamlit run streamlit_app.py
"""
import sys
import time
import threading
from pathlib import Path

import streamlit as st

# Ensure dubstream package is importable
sys.path.insert(0, str(Path(__file__).parent))

from pipeline import run_full_pipeline, run_subtitle_pipeline, DubStreamError, StageError
import config

# ── Page config ──────────────────────────────────────────────
st.set_page_config(
    page_title="DubStream",
    page_icon="🎬",
    layout="centered",
)

# ── Language options ─────────────────────────────────────────
LANG_OPTIONS = {
    "Spanish (es)": "es",
    "English (en)": "en",
    "French (fr)": "fr",
    "German (de)": "de",
    "Italian (it)": "it",
    "Portuguese (pt)": "pt",
    "Japanese (ja)": "ja",
    "Korean (ko)": "ko",
    "Chinese (zh)": "zh",
    "Arabic (ar)": "ar",
    "Hindi (hi)": "hi",
    "Russian (ru)": "ru",
    "Dutch (nl)": "nl",
    "Polish (pl)": "pl",
    "Turkish (tr)": "tr",
    "Vietnamese (vi)": "vi",
    "Thai (th)": "th",
    "Indonesian (id)": "id",
    "Malay (ms)": "ms",
}

MAX_UPLOAD_MB = 500


# ── Helpers ─────────────────────────────────────────────────

def get_hint(e: StageError) -> str:
    hints = {
        1: "Make sure FFmpeg is installed: brew install ffmpeg",
        2: "Install faster-whisper: pip install faster-whisper",
        3: "Check internet connection (Google Translate requires network)",
        4: "TTS unavailable for this language — will use subtitle mode automatically",
        5: "Check FFmpeg version: ffmpeg -version",
    }
    return hints.get(e.stage, "Check the error message above.")


def human_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / 1024 / 1024:.1f} MB"


def get_output_files(lang: str) -> list[Path]:
    """List all dubbed/subtitled output files for current lang."""
    out_dir = config.OUTPUT_DIR
    out_dir.mkdir(exist_ok=True)
    return sorted(
        out_dir.glob(f"*_{lang}.mp4"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )


def clear_old_outputs():
    """Remove old output files on page load."""
    out_dir = config.OUTPUT_DIR
    if out_dir.exists():
        for f in out_dir.glob("*.mp4"):
            if time.time() - f.stat().st_mtime > 3600:  # older than 1 hour
                try:
                    f.unlink()
                except Exception:
                    pass


# ── Main UI ─────────────────────────────────────────────────

st.title("🎬 DubStream")
st.markdown("**One command to dub any video into a foreign language.**")

# Initial cleanup
clear_old_outputs()

# ── Sidebar ─────────────────────────────────────────────────
st.sidebar.header("⚙️ Settings")
selected_lang_label = st.sidebar.selectbox(
    "Target language",
    options=list(LANG_OPTIONS.keys()),
    index=0,
)
target_lang = LANG_OPTIONS[selected_lang_label]

subtitle_only = st.sidebar.checkbox(
    "Subtitle-only mode",
    value=False,
    help="Skip TTS voice — just embed translated subtitles (works even without TTS voice)",
)

st.sidebar.markdown("---")
st.sidebar.caption(f"Output dir: `{config.OUTPUT_DIR}`")

# ── Upload ──────────────────────────────────────────────────
st.markdown("### 📁 Upload Video")
uploaded_file = st.file_uploader(
    "Drop an MP4 or MOV file here",
    type=["mp4", "mov", "mkv", "avi"],
    help=f"Max {MAX_UPLOAD_MB} MB",
)

if uploaded_file:
    col_info, col_dl = st.columns([1, 1])

    size_mb = uploaded_file.size / 1024 / 1024
    with col_info:
        st.success(f"✅ `{uploaded_file.name}` ({human_size(uploaded_file.size)})")

    if size_mb > MAX_UPLOAD_MB:
        st.error(f"File too large. Max {MAX_UPLOAD_MB} MB.")
        st.stop()

    # Save uploaded file to temp location
    temp_input = config.TEMP_DIR / f"upload_{uploaded_file.name}"
    temp_input.parent.mkdir(parents=True, exist_ok=True)
    with open(temp_input, "wb") as f:
        f.write(uploaded_file.getbuffer())

    st.markdown("---")

    # ── Dub! Button ────────────────────────────────────────
    st.markdown("### ▶️ Start Dubbing")
    col_dub, col_status = st.columns([1, 2])

    with col_dub:
        run_button = st.button("🎬 Dub it!", type="primary", use_container_width=True)

    if run_button:
        mode_str = "subtitles" if subtitle_only else "TTS voice"
        mode_str_full = "Subtitle-only (no voice)" if subtitle_only else "AI Voice Dubbing"
        st.info(f"**Mode:** {mode_str_full} | **Target:** `{selected_lang_label}`")

        # Progress tracking
        progress_bar = st.progress(0)
        status_text = st.empty()
        error_box = st.empty()

        def update_progress(stage: int, total: int, message: str):
            pct = int(stage / total * 100)
            progress_bar.progress(pct)
            status_text.info(message)

        try:
            # Stage 1
            update_progress(1, 5, "🎙️ Extracting audio...")
            audio_path = temp_input  # handled inside pipeline

            # Stage 2
            update_progress(2, 5, "🎤 Transcribing (Whisper)...")

            # Stage 3
            update_progress(3, 5, "🌐 Translating...")

            # Stage 4
            update_progress(4, 5, "🔊 Generating voice...")

            # Run pipeline in thread to avoid blocking
            result_holder = [None]
            error_holder = [None]

            def run_pipeline():
                try:
                    if subtitle_only:
                        output_path = run_subtitle_pipeline(temp_input, target_lang)
                    else:
                        output_path = run_full_pipeline(temp_input, target_lang, keep_temp=False)
                    result_holder[0] = output_path
                except Exception as e:
                    error_holder[0] = e

            thread = threading.Thread(target=run_pipeline)
            thread.start()

            # Poll progress (simulate while waiting)
            stages = [
                (1, "🎙️ Extracting audio..."),
                (2, "🎤 Transcribing (Whisper)..."),
                (3, "🌐 Translating..."),
                (4, "🔊 Generating voice..."),
                (5, "🎬 Merging with video..."),
            ]
            stage_idx = 0
            while thread.is_alive():
                if stage_idx < len(stages):
                    update_progress(stages[stage_idx][0], 5, stages[stage_idx][1])
                    stage_idx += 1
                time.sleep(0.5)

            thread.join()

            if error_holder[0]:
                raise error_holder[0]

            output_path = result_holder[0]

            # Final progress
            progress_bar.progress(100)
            status_text.success("✅ Done!")

            # Show output
            st.markdown("---")
            st.markdown("### 📦 Output")
            out_size = output_path.stat().st_size
            st.success(f"**`{output_path.name}`** — {human_size(out_size)}")

            # Download button
            with open(output_path, "rb") as f:
                st.download_button(
                    "⬇️ Download dubbed video",
                    f,
                    file_name=output_path.name,
                    mime="video/mp4",
                    use_container_width=True,
                )

            # Auto-cleanup temp input
            try:
                temp_input.unlink()
            except Exception:
                pass

        except StageError as e:
            progress_bar.progress(0)
            status_text.error("❌ Pipeline error")
            error_box.error(f"**{e.name}** failed\n\n{e}\n\n*Hint: {get_hint(e)}*")
        except DubStreamError as e:
            progress_bar.progress(0)
            status_text.error("❌ Pipeline error")
            error_box.error(str(e))
        except Exception as e:
            progress_bar.progress(0)
            status_text.error("❌ Unexpected error")
            import traceback
            error_box.code(traceback.format_exc())

    # Show recent outputs for this language
    st.markdown("---")
    st.markdown(f"### 📂 Recent `{target_lang}` outputs")
    recent = get_output_files(target_lang)
    if recent:
        for f in recent[:5]:
            age = int(time.time() - f.stat().st_mtime)
            age_str = f"{age // 60}m ago" if age < 3600 else f"{age // 3600}h ago"
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"`{f.name}` — {human_size(f.stat().st_size)} ({age_str})")
            with c2:
                with open(f, "rb") as rf:
                    st.download_button(
                        "⬇️",
                        rf,
                        file_name=f.name,
                        mime="video/mp4",
                    )
    else:
        st.caption("No output files yet for this language.")


# ── Info ────────────────────────────────────────────────────
st.markdown("---")
with st.expander("ℹ️ How it works"):
    st.markdown("""
**DubStream** runs a 5-stage pipeline:

1. **🎙️ Extract** — Pull audio from video (FFmpeg)
2. **🎤 Transcribe** — Convert speech to text with timestamps (faster-whisper)
3. **🌐 Translate** — Translate each segment to target language (Google Translate)
4. **🔊 TTS** — Generate spoken audio in target language (Edge-TTS)
5. **🎬 Merge** — Replace original audio with dubbed audio (FFmpeg)

If no TTS voice is available for a language, translated subtitles are embedded as text tracks instead.
""")

with st.expander("📋 Supported languages"):
    for label, code in LANG_OPTIONS.items():
        st.markdown(f"- **{label}** (`{code}`)")
