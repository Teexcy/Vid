"""edge-tts synthesis — Microsoft neural voices, free."""

from __future__ import annotations

import asyncio
from pathlib import Path

import edge_tts

from tiktok_pipeline.config import EdgeTTSConfig


async def _run(text: str, output_path: Path, cfg: EdgeTTSConfig) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=cfg.voice,
        rate=cfg.rate,
        pitch=cfg.pitch,
    )
    await communicate.save(str(output_path))


def synthesize_edge(text: str, output_path: Path, cfg: EdgeTTSConfig) -> Path:
    asyncio.run(_run(text, output_path, cfg))
    return output_path
