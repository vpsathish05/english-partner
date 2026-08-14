"""faster-whisper with explicit VRAM sequencing.

8GB budget: qwen3.5:9b ~6.5GB + whisper small/int8 ~0.5GB fits fine.
Load, transcribe, release, then the LLM can respond.

No ffmpeg needed — faster-whisper uses PyAV (bundled) to read .oga/opus directly.
"""

import logging
import os
import site
import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.config import get_settings

log = logging.getLogger(__name__)

# Add NVIDIA CUDA DLLs to the DLL search path.
# pip installs them to site-packages/nvidia/*/bin but Windows won't find them
# unless we explicitly add the path before loading CTranslate2.
_nvidia_paths = []
for sp in site.getusersitepackages(), *site.getsitepackages():
    nvidia_dir = Path(sp) / "nvidia"
    if nvidia_dir.exists():
        for sub in nvidia_dir.iterdir():
            bin_dir = sub / "bin"
            if bin_dir.exists():
                _nvidia_paths.append(str(bin_dir))

if _nvidia_paths:
    os.environ["PATH"] = os.pathsep.join(_nvidia_paths) + os.pathsep + os.environ.get("PATH", "")
    # Also use os.add_dll_directory on Windows (Python 3.8+)
    for p in _nvidia_paths:
        try:
            os.add_dll_directory(p)
        except (OSError, AttributeError):
            pass

from faster_whisper import WhisperModel  # noqa: E402 — must come after PATH fix

log = logging.getLogger(__name__)

_model: WhisperModel | None = None


def _get_model() -> WhisperModel:
    """Lazy-load the whisper model. Stays in memory between calls."""
    global _model
    if _model is None:
        settings = get_settings()
        log.info(
            "loading whisper: model=%s device=%s compute=%s",
            settings.whisper_model, settings.whisper_device, settings.whisper_compute_type,
        )
        _model = WhisperModel(
            settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
        log.info("whisper loaded")
    return _model


@dataclass
class WordTimestamp:
    word: str
    start: float
    end: float


@dataclass
class Segment:
    text: str
    start: float
    end: float
    words: list[WordTimestamp]


@dataclass
class Transcript:
    text: str
    segments: list[Segment]
    word_timestamps: list[tuple[float, float]]
    duration_s: float
    language: str


async def transcribe(audio_path: Path) -> Transcript:
    """Transcribe an audio file. Returns transcript with word-level timestamps.

    Accepts any format PyAV/ffmpeg can decode — including Telegram's .oga (opus).
    Runs in a thread to avoid blocking the event loop (GPU-bound work).
    """
    import asyncio
    return await asyncio.to_thread(_transcribe_sync, audio_path)


def _transcribe_sync(audio_path: Path) -> Transcript:
    """Synchronous transcription — called via to_thread."""
    model = _get_model()

    segments_raw, info = model.transcribe(
        str(audio_path),
        word_timestamps=True,
        language="en",
    )

    segments: list[Segment] = []
    all_words: list[WordTimestamp] = []
    full_text_parts: list[str] = []

    for seg in segments_raw:
        words = []
        if seg.words:
            for w in seg.words:
                wt = WordTimestamp(word=w.word.strip(), start=w.start, end=w.end)
                words.append(wt)
                all_words.append(wt)

        segments.append(Segment(
            text=seg.text.strip(),
            start=seg.start,
            end=seg.end,
            words=words,
        ))
        full_text_parts.append(seg.text.strip())

    full_text = " ".join(full_text_parts)
    word_timestamps = [(w.start, w.end) for w in all_words]

    return Transcript(
        text=full_text,
        segments=segments,
        word_timestamps=word_timestamps,
        duration_s=info.duration,
        language=info.language,
    )
