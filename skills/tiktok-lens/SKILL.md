---
name: tiktok-lens
description: Read-only, 100% free, zero-API-key TikTok video inspection and search without logging into any user account. Use when the user shares a TikTok link, wants to understand/watch/summarize a TikTok video (caption, stats, WebVTT speech transcript, cover/video media), or wants to search TikTok videos, hashtags, trending feeds, or creator profiles.
---

# TikTok Lens (Free, Zero-API, No Login)

Inspect and search public TikTok videos without any TikTok account login or paid API keys.

## Tools

Prefer MCP tools (`tiktok_inspect_video`, `tiktok_search_videos`, `tiktok_hashtag_videos`, `tiktok_trending`, `tiktok_profile`, `tiktok_get_comments`) when mounted.

When MCP tools are not mounted, run the CLI via `uv` (or `python3` if `curl_cffi` and `playwright` are installed):

```bash
uv run --quiet --with curl_cffi --with playwright python <skill_dir>/scripts/tiktok_cli.py <command>
```

Commands:
- Inspect video + speech transcript: `inspect "<url_or_id>"`
- Inspect + download cover/slides/mp4 for visual viewing: `inspect "<url_or_id>" --download --out /tmp/tiktok-lens`
- Search videos by keyword: `search "<query>" --limit 10`
- Hashtag videos: `tag "<hashtag>" --limit 15`
- Trending/explore feed: `trending --category all --limit 15`
- Creator profile: `profile "<username>"`
- Top public comments (best-effort): `comments "<url_or_id>" --limit 20`
- Search keyword suggestions: `suggest "<query>"`

## Seeing a Video Better

1. Run `inspect "<url_or_id>"` first to get caption, stats, creator, music, and `transcripts` (parsed WebVTT spoken subtitles).
2. If the video has no subtitles or visual context matters (text on screen, slides, product, scene), run `inspect "<url_or_id>" --download --out /tmp/tiktok-lens`, then call `view_file` on the saved `cover_path`, `images` (for photo carousels), or `video_path` (`.mp4`) to inspect visuals directly.

## Searching Better

1. Run `search "<query>"` — uses direct TikTok search when unblocked, and automatically falls back to live search suggestions + hashtag feeds + explore matching.
2. Pair with `tag "<hashtag>"` and `trending --category <cat>` for broader discovery.
3. Never ask for or use the user's personal TikTok cookies/credentials.
