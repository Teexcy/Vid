"""Typer CLI entrypoint."""

from __future__ import annotations

import os
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console

from tiktok_pipeline.config import load_config
from tiktok_pipeline.pipeline import make_one, upload_one

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Faceless TikTok pipeline.")
console = Console()


def _load_env(repo_root: Path) -> None:
    env_file = repo_root / ".env"
    if env_file.exists():
        load_dotenv(env_file)


def _repo_root() -> Path:
    return Path.cwd()


@app.command()
def make(
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Path to config.yaml"),
) -> None:
    """Make one video without uploading."""
    repo_root = _repo_root()
    _load_env(repo_root)
    cfg = load_config(config)
    result = make_one(cfg, repo_root)
    if result is None:
        raise typer.Exit(code=1)


@app.command()
def upload(
    video: Path = typer.Argument(..., exists=True, dir_okay=False, help="Video file to upload"),
    caption: str = typer.Option(..., "--caption", help="Caption for the post"),
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c"),
) -> None:
    """Upload a specific video file (manual override)."""
    from tiktok_pipeline.uploader.tiktok import upload as tt_upload

    repo_root = _repo_root()
    _load_env(repo_root)
    cfg = load_config(config)

    state_path = Path(os.environ.get("TIKTOK_STORAGE_STATE", "storage/tiktok_state.json"))
    if not state_path.is_absolute():
        state_path = repo_root / state_path
    tt_upload(
        state_path=state_path,
        video_path=video,
        caption=caption,
        privacy=cfg.upload.privacy,
        headless=True,
    )


@app.command()
def run_once(
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c"),
) -> None:
    """Make + upload one video, then exit."""
    repo_root = _repo_root()
    _load_env(repo_root)
    cfg = load_config(config)
    result = make_one(cfg, repo_root)
    if result is None:
        raise typer.Exit(code=1)
    if cfg.upload.enabled:
        upload_one(cfg, repo_root, result)
    else:
        console.print("[yellow]upload.enabled is false in config — video saved but not posted.[/]")


@app.command()
def schedule(
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c"),
) -> None:
    """Run the cron scheduler in the foreground."""
    from tiktok_pipeline.scheduler import run_scheduler

    repo_root = _repo_root()
    _load_env(repo_root)
    cfg = load_config(config)
    run_scheduler(cfg, repo_root)


@app.command()
def login(
    headed: bool = typer.Option(True, help="Run headed browser (recommended)"),
) -> None:
    """One-time TikTok login — saves cookies for future uploads."""
    from tiktok_pipeline.uploader.tiktok import login as tt_login

    repo_root = _repo_root()
    _load_env(repo_root)
    state_path = Path(os.environ.get("TIKTOK_STORAGE_STATE", "storage/tiktok_state.json"))
    if not state_path.is_absolute():
        state_path = repo_root / state_path
    tt_login(state_path, headless=not headed)


@app.command()
def init(
    force: bool = typer.Option(False, "--force", help="Overwrite existing config.yaml"),
) -> None:
    """Copy config.example.yaml to config.yaml."""
    repo_root = _repo_root()
    src = repo_root / "config.example.yaml"
    dst = repo_root / "config.yaml"
    if dst.exists() and not force:
        console.print("[yellow]config.yaml already exists — pass --force to overwrite.[/]")
        raise typer.Exit(code=1)
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    console.print(f"[green]wrote {dst}[/]")


if __name__ == "__main__":
    app()
