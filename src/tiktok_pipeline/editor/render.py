"""ffmpeg renderer — combines gameplay footage, voice, music, and subtitles."""

from __future__ import annotations

import random
import subprocess
from pathlib import Path

from tiktok_pipeline.config import VideoConfig
from tiktok_pipeline.editor.subtitles import Word, write_ass
from tiktok_pipeline.sources.footage import pick_segment, probe_duration_seconds


def _pick_music(music_dir: Path) -> Path | None:
    if not music_dir.exists():
        return None
    tracks = [
        p
        for p in music_dir.iterdir()
        if p.suffix.lower() in {".mp3", ".m4a", ".wav", ".ogg", ".flac"}
    ]
    if not tracks:
        return None
    return random.choice(tracks)


def _ass_path_for_ffmpeg(p: Path) -> str:
    """Escape a path for the subtitles= filter in ffmpeg."""
    s = str(p.resolve())
    # Escape backslashes, colons, single quotes for libass filter syntax.
    s = s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return s


def render_video(
    *,
    voice_path: Path,
    words: list[Word],
    output_path: Path,
    cfg: VideoConfig,
    repo_root: Path,
) -> Path:
    voice_duration = probe_duration_seconds(voice_path)
    target_duration = voice_duration + 0.4  # tiny tail

    footage_dir = repo_root / cfg.footage_dir
    music_dir = repo_root / cfg.music_dir

    clip_path, clip_start, clip_dur = pick_segment(footage_dir, target_duration)
    music_path = _pick_music(music_dir)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Subtitles ASS file (one per video, written next to output).
    subs_path = output_path.with_suffix(".ass")
    if cfg.subtitles.enabled and words:
        write_ass(words, subs_path, cfg.subtitles, cfg.width, cfg.height)

    # Build ffmpeg command.
    cmd: list[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]

    # Input 0: looping gameplay starting at random offset.
    cmd += [
        "-stream_loop",
        "-1",
        "-ss",
        f"{clip_start:.2f}",
        "-i",
        str(clip_path),
    ]

    # Input 1: voice.
    cmd += ["-i", str(voice_path)]

    # Input 2: music (optional).
    if music_path is not None:
        cmd += ["-stream_loop", "-1", "-i", str(music_path)]

    # Video filter graph: scale + crop to 9:16 + optional subtitles burn-in.
    vf_chain = [
        f"scale={cfg.width}:{cfg.height}:force_original_aspect_ratio=increase",
        f"crop={cfg.width}:{cfg.height}",
        f"fps={cfg.fps}",
    ]
    if cfg.subtitles.enabled and words and subs_path.exists():
        vf_chain.append(f"subtitles='{_ass_path_for_ffmpeg(subs_path)}'")
    vf = ",".join(vf_chain)

    # Audio mix.
    if music_path is not None:
        # voice + ducked music
        filter_complex = (
            f"[0:v]{vf}[v];"
            f"[1:a]volume={cfg.voice_volume}[a1];"
            f"[2:a]volume={cfg.music_volume}[a2];"
            f"[a1][a2]amix=inputs=2:duration=first:dropout_transition=0[a]"
        )
        cmd += ["-filter_complex", filter_complex, "-map", "[v]", "-map", "[a]"]
    else:
        filter_complex = f"[0:v]{vf}[v];[1:a]volume={cfg.voice_volume}[a]"
        cmd += ["-filter_complex", filter_complex, "-map", "[v]", "-map", "[a]"]

    cmd += [
        "-t",
        f"{voice_duration:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]

    subprocess.run(cmd, check=True)
    return output_path
