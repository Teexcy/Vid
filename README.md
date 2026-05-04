# tiktok-faceless-pipeline

Automated faceless TikTok content pipeline:

- pulls top stories from configured subreddits (public Reddit JSON, no auth)
- (optional) paraphrases via GPT to dodge duplicate-content flags
- generates TTS narration with [edge-tts](https://github.com/rany2/edge-tts) (free) or ElevenLabs
- transcribes word-level timings with `faster-whisper` for karaoke-style burned-in subtitles
- composes a 9:16 video with random gameplay footage you supply + (optional) royalty-free music
- uploads to TikTok via Playwright, with cookie-based login that you do once
- runs on a cron schedule (3+ posts/day by default)

## Why this stack and what it does NOT do

- **No copyrighted footage downloading.** The pipeline never scrapes YouTube/Netflix/streaming services for source clips. You provide the gameplay clips yourself in `assets/footage/` (record your own or use clips with explicit reuse permission, e.g. Mojang's [Minecraft monetization terms](https://www.minecraft.net/en-us/usage-guidelines)).
- **No promotion of regulated/banned categories.** Captions are templated by you. Don't put gambling/casino affiliates in there — TikTok will ban the account.
- **No bypassing of TikTok protections.** Uploads use a real logged-in browser session. If TikTok rate-limits or flags your account, slow down — don't try to evade.

## Requirements

- Python 3.11+
- `ffmpeg` and `ffprobe` on PATH
- ~4 GB RAM for whisper transcription (CPU is fine for the `base` model)

## Install

```bash
git clone <this repo>
cd tiktok-faceless-pipeline
python -m venv .venv && source .venv/bin/activate
pip install -e .
playwright install chromium
```

Optional extras:

```bash
pip install -e '.[paraphrase]'    # GPT rewrite
pip install -e '.[elevenlabs]'    # premium TTS
pip install -e '.[dev]'           # ruff + pytest
```

## Configure

```bash
cp .env.example .env              # fill in keys you want to use
tiktok-pipeline init               # writes config.yaml from the example
```

Edit `config.yaml`:

- `reddit.subreddits` — pick 3–8 story subs
- `reddit.paraphrase: true` if you set `OPENAI_API_KEY`
- `tts.edge.voice` — try `en-US-GuyNeural`, `en-US-JennyNeural`, `en-GB-SoniaNeural`, etc.
- `upload.enabled: false` until you've logged in
- `upload.schedule.times_of_day_utc` — when cron should fire

## Drop in some footage

Put 3+ long gameplay clips into `assets/footage/`:

- 1080p+ resolution
- 5+ minutes each (longer = more variety per render)
- record your own (OBS), or download clips you have explicit rights to

Optionally drop CC0 music into `assets/music/` (Pixabay, Free Music Archive, etc.).

## One-time TikTok login

```bash
tiktok-pipeline login
```

A Chromium window opens. Log into TikTok, then return to the terminal and press Enter.
Cookies are saved under `storage/tiktok_state.json` and reused for every upload after that.

## Usage

```bash
# render one video, don't upload
tiktok-pipeline make

# render and upload one (requires upload.enabled: true)
tiktok-pipeline run-once

# upload an existing file with a custom caption
tiktok-pipeline upload output/videos/1717000000-aita-told-my-cousin.mp4 \
    --caption "AITA for telling my cousin she's wrong? #fyp #aita #storytime"

# run the cron scheduler in the foreground
tiktok-pipeline schedule
```

For production, run `schedule` under `systemd`, `tmux`, or `pm2`.

## How a render works

```
┌──────────────────────┐
│ reddit JSON (public) │──► story (title + body, filtered, deduped)
└──────────────────────┘
            │
            ▼  (optional) GPT paraphrase
┌──────────────────────┐
│ edge-tts             │──► voice.mp3
└──────────────────────┘
            │
            ▼
┌──────────────────────┐
│ faster-whisper       │──► word-level timings
└──────────────────────┘
            │
            ▼
┌──────────────────────┐
│ assets/footage/*     │──► random clip + random offset
└──────────────────────┘
            │
            ▼
┌──────────────────────────────────────────────────────┐
│ ffmpeg: scale+crop 9:16, voice + music, ASS subtitles│──► output/videos/<ts>-<slug>.mp4
└──────────────────────────────────────────────────────┘
            │
            ▼  (if upload.enabled)
┌──────────────────────┐
│ Playwright + cookies │──► tiktok.com/tiktokstudio/upload
└──────────────────────┘
```

## Tuning what works on TikTok

- Keep videos under 60s for max FYP exposure (the pipeline trims to voice length).
- Rotate at least 3 different gameplay clips so the algorithm doesn't see identical pixels.
- Vary captions and hashtags. The default template is intentionally generic — write 5–10 caption styles in your head and rotate them.
- If you want to scale to multiple accounts, run separate working directories with separate `storage/tiktok_state.json` files, each tied to a different residential IP / device fingerprint. **Do not run multiple sessions from the same machine without per-account proxies — TikTok will link them.**

## Scaling beyond one account (notes, not code)

This repo intentionally targets one account. If you scale:

- One Linux VM (or container) per account, separate Chromium profiles.
- Residential proxies (Smartproxy/IPRoyal/etc.) bound per-VM.
- Don't share email/SIM numbers between accounts.
- Stagger upload times across the day per account (the scheduler already gives you 3+ slots).

## Layout

```
src/tiktok_pipeline/
  config.py             # pydantic config models + YAML loader
  pipeline.py           # high-level make/upload orchestration
  scheduler.py          # APScheduler cron driver
  cli.py                # `tiktok-pipeline` Typer CLI
  sources/
    reddit.py           # public JSON top.json fetcher + dedupe
    footage.py          # local clip pool + ffprobe helper
  tts/
    base.py             # engine dispatch
    edge.py             # edge-tts (free)
    elevenlabs.py       # premium (optional)
  editor/
    subtitles.py        # whisper word-level + ASS karaoke renderer
    render.py           # ffmpeg compose 9:16
  uploader/
    tiktok.py           # Playwright login + upload flow
```

## Tests

```bash
pip install -e '.[dev]'
pytest
ruff check .
```

The smoke tests don't hit the network and don't run ffmpeg/whisper/playwright.

## License

MIT. Use responsibly. The author isn't your lawyer; you are responsible for what you publish.
