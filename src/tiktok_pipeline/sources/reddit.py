"""Reddit source — pulls top stories via the public JSON endpoint (no auth)."""

from __future__ import annotations

import html
import json
import random
import re
from dataclasses import dataclass
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from tiktok_pipeline.config import RedditConfig

USER_AGENT = "tiktok-faceless-pipeline/0.1 (by /u/anonymous)"


@dataclass
class Story:
    id: str
    subreddit: str
    title: str
    body: str
    url: str
    upvotes: int
    over_18: bool

    def full_text(self) -> str:
        return f"{self.title}. {self.body}".strip()


@retry(stop=stop_after_attempt(4), wait=wait_exponential(min=1, max=10))
def _fetch(subreddit: str, time_filter: str, limit: int = 50) -> list[dict]:
    url = f"https://www.reddit.com/r/{subreddit}/top.json"
    params = {"t": time_filter, "limit": limit}
    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(timeout=20.0, headers=headers) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
    return [child["data"] for child in data["data"]["children"]]


def _clean_text(text: str) -> str:
    text = html.unescape(text)
    # Strip markdown links: [label](url) -> label
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Strip standalone urls
    text = re.sub(r"https?://\S+", "", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _passes_filters(post: dict, cfg: RedditConfig) -> bool:
    if cfg.exclude_nsfw and post.get("over_18"):
        return False
    if post.get("ups", 0) < cfg.min_upvotes:
        return False
    body = _clean_text(post.get("selftext", ""))
    if not (cfg.min_chars <= len(body) <= cfg.max_chars):
        return False
    return not (post.get("stickied") or post.get("is_video"))


def _to_story(post: dict) -> Story:
    return Story(
        id=post["id"],
        subreddit=post["subreddit"],
        title=_clean_text(post["title"]),
        body=_clean_text(post.get("selftext", "")),
        url=f"https://reddit.com{post['permalink']}",
        upvotes=post.get("ups", 0),
        over_18=post.get("over_18", False),
    )


def fetch_candidates(cfg: RedditConfig) -> list[Story]:
    all_stories: list[Story] = []
    for sub in cfg.subreddits:
        try:
            posts = _fetch(sub, cfg.time_filter)
        except httpx.HTTPError as exc:
            print(f"[reddit] failed to fetch r/{sub}: {exc}")
            continue
        for post in posts:
            if _passes_filters(post, cfg):
                all_stories.append(_to_story(post))
    return all_stories


def pick_unused_story(cfg: RedditConfig, used_ids_path: Path) -> Story | None:
    used_ids = _load_used_ids(used_ids_path)
    candidates = [s for s in fetch_candidates(cfg) if s.id not in used_ids]
    if not candidates:
        return None
    # Weighted random by upvotes — slight bias toward more popular stories.
    candidates.sort(key=lambda s: s.upvotes, reverse=True)
    pool = candidates[: max(5, len(candidates) // 3)]
    return random.choice(pool)


def mark_used(used_ids_path: Path, story_id: str) -> None:
    used_ids = _load_used_ids(used_ids_path)
    used_ids.add(story_id)
    used_ids_path.parent.mkdir(parents=True, exist_ok=True)
    used_ids_path.write_text(json.dumps(sorted(used_ids)), encoding="utf-8")


def _load_used_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    try:
        return set(json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError:
        return set()
