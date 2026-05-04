"""TikTok uploader via Playwright.

Two flows:

1. `login(state_path)` — opens a real Chromium window so the user signs in once;
   the cookies are saved to `state_path` and reused for future uploads.
2. `upload(state_path, video_path, caption)` — opens the studio uploader,
   drops the file, fills the caption, and clicks Post.

TikTok's upload page changes often. The selectors below target the most stable
testid/attribute hooks as of mid-2025. If TikTok ships a redesign, update the
selectors here.
"""

from __future__ import annotations

import time
from pathlib import Path

UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload"
LOGIN_URL = "https://www.tiktok.com/login"


def login(state_path: Path, headless: bool = False) -> None:
    """Opens a browser, lets the user log in interactively, then saves cookies."""
    from playwright.sync_api import sync_playwright

    state_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
        page.goto(LOGIN_URL)
        print("[login] Sign in to TikTok in the opened window.")
        print("[login] Then return to the terminal and press ENTER.")
        input()
        context.storage_state(path=str(state_path))
        browser.close()
    print(f"[login] Saved storage state to {state_path}")


def upload(
    state_path: Path,
    video_path: Path,
    caption: str,
    *,
    privacy: str = "PUBLIC_TO_EVERYONE",
    headless: bool = True,
    timeout_ms: int = 180_000,
) -> None:
    """Uploads a single video. Raises on failure."""
    from playwright.sync_api import sync_playwright

    if not state_path.exists():
        raise RuntimeError(
            f"Storage state not found at {state_path}. "
            "Run `tiktok-pipeline login` first."
        )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            storage_state=str(state_path),
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
        page.set_default_timeout(timeout_ms)
        page.goto(UPLOAD_URL)

        # The upload control is an <input type="file"> hidden inside the studio iframe.
        # Setting it directly is more reliable than clicking the drop zone.
        file_input = page.locator('input[type="file"]').first
        file_input.wait_for(state="attached", timeout=timeout_ms)
        file_input.set_input_files(str(video_path))

        # Wait until the video preview is rendered (caption editor visible).
        caption_box = page.locator('div[contenteditable="true"]').first
        caption_box.wait_for(state="visible", timeout=timeout_ms)

        # Clear any auto-filled caption (TikTok pre-fills the file name) and type ours.
        caption_box.click()
        page.keyboard.press("ControlOrMeta+A")
        page.keyboard.press("Backspace")
        # Type slowly so hashtag autocomplete doesn't swallow input.
        for chunk in _split_for_typing(caption):
            page.keyboard.type(chunk, delay=20)
            page.keyboard.press("Escape")

        # Privacy selector: only set if non-default.
        if privacy != "PUBLIC_TO_EVERYONE":
            _select_privacy(page, privacy)

        # Wait for upload to finish — the Post button only enables after processing.
        post_button = page.get_by_role("button", name="Post")
        for _ in range(int(timeout_ms / 1000)):
            try:
                if post_button.is_enabled():
                    break
            except Exception:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Timed out waiting for the Post button to enable.")

        post_button.click()

        # Wait for confirmation toast or redirect.
        try:
            page.wait_for_url("**/tiktokstudio/content**", timeout=60_000)
        except Exception:
            page.wait_for_timeout(8_000)

        browser.close()


def _split_for_typing(text: str, chunk: int = 80) -> list[str]:
    return [text[i : i + chunk] for i in range(0, len(text), chunk)] or [""]


def _select_privacy(page, privacy: str) -> None:
    label_map = {
        "PUBLIC_TO_EVERYONE": "Everyone",
        "MUTUAL_FOLLOW_FRIENDS": "Friends",
        "SELF_ONLY": "Only you",
    }
    target = label_map.get(privacy, "Everyone")
    page.get_by_text("Who can watch this video", exact=False).click()
    page.get_by_role("menuitem", name=target).click()
