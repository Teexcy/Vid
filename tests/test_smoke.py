"""Smoke tests — no network, no ffmpeg."""

from pathlib import Path

import pytest

from tiktok_pipeline.config import load_config
from tiktok_pipeline.editor.subtitles import Word, chunk_words, write_ass
from tiktok_pipeline.sources.reddit import _clean_text


def test_load_example_config(tmp_path: Path) -> None:
    repo = Path(__file__).resolve().parents[1]
    cfg = load_config(repo / "config.example.yaml")
    assert cfg.reddit.subreddits
    assert cfg.tts.engine in {"edge", "elevenlabs"}
    assert cfg.video.width == 1080
    assert cfg.video.height == 1920


def test_clean_text_strips_markdown_and_urls() -> None:
    assert _clean_text("Check [this](https://x.com) out https://y.com end") == "Check this out end"
    assert _clean_text("&amp; &#39;hi&#39;") == "& 'hi'"


def test_chunk_words_breaks_on_punctuation() -> None:
    words = [
        Word("Hello", 0.0, 0.3),
        Word("there.", 0.3, 0.6),
        Word("How", 0.7, 0.9),
        Word("are", 0.9, 1.0),
        Word("you?", 1.0, 1.2),
    ]
    chunks = chunk_words(words, max_per_chunk=5)
    assert chunks[0][-1].text == "there."
    assert chunks[-1][-1].text == "you?"


def test_write_ass(tmp_path: Path) -> None:
    from tiktok_pipeline.config import SubtitleConfig

    words = [Word("Hello", 0.0, 0.4), Word("world", 0.4, 0.9)]
    out = tmp_path / "subs.ass"
    write_ass(words, out, SubtitleConfig(), 1080, 1920)
    text = out.read_text(encoding="utf-8")
    assert "[Script Info]" in text
    assert "Dialogue:" in text
    assert "Hello" in text


@pytest.mark.parametrize(
    "input_text, expected",
    [
        ("hello world", "hello-world"),
        ("This is a TEST!!", "this-is-a-test"),
    ],
)
def test_slugify(input_text: str, expected: str) -> None:
    from tiktok_pipeline.pipeline import _slugify

    assert _slugify(input_text) == expected
