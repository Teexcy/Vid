"""ElevenLabs TTS (optional)."""

from __future__ import annotations

import os
from pathlib import Path

from tiktok_pipeline.config import ElevenLabsConfig


def synthesize_elevenlabs(text: str, output_path: Path, cfg: ElevenLabsConfig) -> Path:
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY is not set in environment.")
    try:
        from elevenlabs.client import ElevenLabs
    except ImportError as exc:
        raise RuntimeError(
            "elevenlabs not installed. Run: pip install -e '.[elevenlabs]'"
        ) from exc

    client = ElevenLabs(api_key=api_key)
    audio_iter = client.text_to_speech.convert(
        voice_id=cfg.voice_id,
        model_id=cfg.model_id,
        text=text,
        output_format="mp3_44100_128",
    )
    with output_path.open("wb") as f:
        for chunk in audio_iter:
            if chunk:
                f.write(chunk)
    return output_path
