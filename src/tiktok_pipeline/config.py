"""Configuration loading."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class RedditConfig(BaseModel):
    subreddits: list[str]
    time_filter: Literal["hour", "day", "week", "month", "year", "all"] = "day"
    min_upvotes: int = 1000
    min_chars: int = 400
    max_chars: int = 1800
    exclude_nsfw: bool = True
    paraphrase: bool = False


class EdgeTTSConfig(BaseModel):
    voice: str = "en-US-AriaNeural"
    rate: str = "+0%"
    pitch: str = "+0Hz"


class ElevenLabsConfig(BaseModel):
    voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    model_id: str = "eleven_turbo_v2_5"


class TTSConfig(BaseModel):
    engine: Literal["edge", "elevenlabs"] = "edge"
    edge: EdgeTTSConfig = Field(default_factory=EdgeTTSConfig)
    elevenlabs: ElevenLabsConfig = Field(default_factory=ElevenLabsConfig)


class SubtitleConfig(BaseModel):
    enabled: bool = True
    font: str = "DejaVu Sans"
    font_size: int = 70
    primary_color: str = "&H00FFFFFF"
    outline_color: str = "&H00000000"
    outline: int = 4
    shadow: int = 0
    margin_v: int = 350
    word_highlight_color: str = "&H0000FFFF"


class VideoConfig(BaseModel):
    width: int = 1080
    height: int = 1920
    fps: int = 30
    footage_dir: str = "assets/footage"
    music_dir: str = "assets/music"
    music_volume: float = 0.08
    voice_volume: float = 1.0
    subtitles: SubtitleConfig = Field(default_factory=SubtitleConfig)


class ScheduleConfig(BaseModel):
    times_of_day_utc: list[str] = Field(default_factory=lambda: ["09:00", "15:00", "21:00"])
    posts_per_day: int = 3


class UploadConfig(BaseModel):
    enabled: bool = False
    caption_template: str = "{title} #fyp #foryou #storytime"
    privacy: Literal[
        "PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"
    ] = "PUBLIC_TO_EVERYONE"
    schedule: ScheduleConfig = Field(default_factory=ScheduleConfig)


class PathsConfig(BaseModel):
    output_dir: str = "output/videos"
    cache_dir: str = "output/cache"


class AppConfig(BaseModel):
    reddit: RedditConfig
    tts: TTSConfig = Field(default_factory=TTSConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    upload: UploadConfig = Field(default_factory=UploadConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)


def load_config(path: str | Path) -> AppConfig:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(
            f"Config not found at {p}. Copy config.example.yaml to config.yaml first."
        )
    with p.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return AppConfig(**data)
