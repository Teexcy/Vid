"""High-level pipeline: story -> tts -> subtitles -> render -> (optional) upload."""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console

from tiktok_pipeline.config import AppConfig
from tiktok_pipeline.editor.render import render_video
from tiktok_pipeline.editor.subtitles import transcribe_words
from tiktok_pipeline.sources import reddit
from tiktok_pipeline.sources.reddit import Story
from tiktok_pipeline.tts.base import synthesize

console = Console()


@dataclass
class RenderResult:
    story: Story
    video_path: Path
    voice_path: Path


def _slugify(text: str, max_len: int = 50) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s[:max_len] or "video"


def _maybe_paraphrase(text: str) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        console.print("[yellow]paraphrase: OPENAI_API_KEY not set, using original text.[/]")
        return text
    try:
        from openai import OpenAI
    except ImportError:
        console.print("[yellow]paraphrase: openai not installed, using original text.[/]")
        return text

    client = OpenAI(api_key=api_key)
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0.7,
        messages=[
            {
                "role": "system",
                "content": (
                    "You rewrite Reddit stories to sound natural when read aloud on TikTok. "
                    "Keep it first person, keep all key facts and the ending, but reword "
                    "every sentence. Do not add commentary, hashtags, or links. "
                    "Length: keep it close to the original."
                ),
            },
            {"role": "user", "content": text},
        ],
    )
    return resp.choices[0].message.content.strip()


def make_one(cfg: AppConfig, repo_root: Path) -> RenderResult | None:
    cache_dir = repo_root / cfg.paths.cache_dir
    output_dir = repo_root / cfg.paths.output_dir
    cache_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    used_ids_path = cache_dir / "used_story_ids.json"

    console.print("[cyan]picking story...[/]")
    story = reddit.pick_unused_story(cfg.reddit, used_ids_path)
    if story is None:
        console.print("[red]no fresh stories matching filters; relax min_upvotes/min_chars.[/]")
        return None
    console.print(f"  → r/{story.subreddit}: {story.title} (↑{story.upvotes})")

    text = story.full_text()
    if cfg.reddit.paraphrase:
        console.print("[cyan]paraphrasing via GPT...[/]")
        text = _maybe_paraphrase(text)

    stamp = int(time.time())
    slug = _slugify(story.title)
    voice_path = cache_dir / f"{stamp}-{slug}.mp3"

    console.print(f"[cyan]synthesizing TTS ({cfg.tts.engine})...[/]")
    synthesize(text, voice_path, cfg.tts)

    console.print("[cyan]transcribing word timings (whisper)...[/]")
    words = transcribe_words(voice_path)

    video_path = output_dir / f"{stamp}-{slug}.mp4"
    console.print("[cyan]rendering video (ffmpeg)...[/]")
    render_video(
        voice_path=voice_path,
        words=words,
        output_path=video_path,
        cfg=cfg.video,
        repo_root=repo_root,
    )

    reddit.mark_used(used_ids_path, story.id)
    console.print(f"[green]done → {video_path}[/]")
    return RenderResult(story=story, video_path=video_path, voice_path=voice_path)


def upload_one(cfg: AppConfig, repo_root: Path, result: RenderResult) -> None:
    from tiktok_pipeline.uploader.tiktok import upload

    state_path = Path(
        os.environ.get("TIKTOK_STORAGE_STATE", "storage/tiktok_state.json")
    )
    if not state_path.is_absolute():
        state_path = repo_root / state_path

    caption = cfg.upload.caption_template.format(
        title=result.story.title,
        subreddit=result.story.subreddit,
    )
    console.print(f"[cyan]uploading to TikTok: {result.video_path.name}[/]")
    upload(
        state_path=state_path,
        video_path=result.video_path,
        caption=caption,
        privacy=cfg.upload.privacy,
        headless=True,
    )
    console.print("[green]uploaded.[/]")
