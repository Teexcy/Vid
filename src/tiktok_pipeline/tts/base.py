"""TTS dispatcher."""

from __future__ import annotations

from pathlib import Path

from tiktok_pipeline.config import TTSConfig


def synthesize(text: str, output_path: Path, cfg: TTSConfig) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if cfg.engine == "edge":
        from tiktok_pipeline.tts.edge import synthesize_edge

        return synthesize_edge(text, output_path, cfg.edge)
    if cfg.engine == "elevenlabs":
        from tiktok_pipeline.tts.elevenlabs import synthesize_elevenlabs

        return synthesize_elevenlabs(text, output_path, cfg.elevenlabs)
    raise ValueError(f"Unknown TTS engine: {cfg.engine}")
