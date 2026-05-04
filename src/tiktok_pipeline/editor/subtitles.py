"""Word-level transcription via faster-whisper, rendered to an ASS karaoke file."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tiktok_pipeline.config import SubtitleConfig


@dataclass
class Word:
    text: str
    start: float
    end: float


def transcribe_words(audio_path: Path, model_size: str = "base") -> list[Word]:
    """Returns word-level timings using faster-whisper."""
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(
        str(audio_path),
        word_timestamps=True,
        vad_filter=True,
    )
    words: list[Word] = []
    for seg in segments:
        if not seg.words:
            continue
        for w in seg.words:
            text = (w.word or "").strip()
            if not text:
                continue
            words.append(Word(text=text, start=float(w.start), end=float(w.end)))
    return words


def _format_ts(seconds: float) -> str:
    """Format seconds as H:MM:SS.cc for ASS."""
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def chunk_words(words: list[Word], max_per_chunk: int = 3) -> list[list[Word]]:
    """Group consecutive words into short on-screen chunks (typical TikTok pacing)."""
    chunks: list[list[Word]] = []
    cur: list[Word] = []
    for w in words:
        cur.append(w)
        # Break on punctuation or chunk size.
        ends_with_punct = w.text.endswith((".", "?", "!", ",", ";", ":"))
        if len(cur) >= max_per_chunk or ends_with_punct:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def write_ass(
    words: list[Word],
    out_path: Path,
    cfg: SubtitleConfig,
    play_res_x: int,
    play_res_y: int,
) -> Path:
    """Generate an ASS file with karaoke-style highlighting."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    chunks = chunk_words(words)

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{cfg.font},{cfg.font_size},{cfg.primary_color},{cfg.word_highlight_color},{cfg.outline_color},&H00000000,1,0,0,0,100,100,0,0,1,{cfg.outline},{cfg.shadow},2,80,80,{cfg.margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events: list[str] = []
    for chunk in chunks:
        if not chunk:
            continue
        start = chunk[0].start
        end = chunk[-1].end
        # Build per-word highlight using \k karaoke timing (centiseconds).
        parts: list[str] = []
        for w in chunk:
            cs = max(1, int(round((w.end - w.start) * 100)))
            safe = w.text.replace("{", "(").replace("}", ")")
            parts.append(f"{{\\kf{cs}}}{safe} ")
        text = "".join(parts).rstrip()
        events.append(
            f"Dialogue: 0,{_format_ts(start)},{_format_ts(end)},Default,,0,0,0,,{text}"
        )

    out_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_path
