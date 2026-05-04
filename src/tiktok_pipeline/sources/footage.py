"""Footage selector — picks a random clip from the local footage pool."""

from __future__ import annotations

import random
import subprocess
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


class NoFootageError(RuntimeError):
    pass


def list_footage(footage_dir: Path) -> list[Path]:
    if not footage_dir.exists():
        return []
    return sorted(p for p in footage_dir.iterdir() if p.suffix.lower() in VIDEO_EXTS)


def probe_duration_seconds(path: Path) -> float:
    """Returns the duration of a media file in seconds via ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


def pick_segment(footage_dir: Path, target_duration: float) -> tuple[Path, float, float]:
    """Returns (path, start_seconds, segment_duration)."""
    clips = list_footage(footage_dir)
    if not clips:
        raise NoFootageError(
            f"No footage found in {footage_dir}. "
            "Drop some long gameplay clips (mp4/mov/webm) there first."
        )
    # Shuffle and find the first clip long enough; otherwise loop the longest one.
    random.shuffle(clips)
    for clip in clips:
        try:
            dur = probe_duration_seconds(clip)
        except (subprocess.CalledProcessError, ValueError):
            continue
        if dur >= target_duration + 1.0:
            max_start = dur - target_duration - 0.5
            start = random.uniform(0.0, max_start)
            return clip, start, target_duration
    # Fallback — use the longest clip from the start; the renderer can loop with -stream_loop.
    longest = max(clips, key=lambda p: probe_duration_seconds(p))
    return longest, 0.0, target_duration
