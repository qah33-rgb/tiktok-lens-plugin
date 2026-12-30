# TikTok Lens Plugin (Antigravity)

**100% free, zero paid API keys, no personal TikTok account login required.**

Built for Antigravity to:
- **See TikTok videos better**: full metadata, stats, music, hashtags, parsed **WebVTT speech transcripts**, and optional cover/carousel/MP4 download for direct visual inspection.
- **Search TikTok videos better**: keyword search (with automatic fallback to live suggestions + hashtag feeds + explore matching when datacenter IPs block `/api/search/`), hashtag feeds, trending/explore categories, creator profiles, and best-effort comments.

## Install into Antigravity

```bash
curl -fsSL https://raw.githubusercontent.com/qah33-rgb/tiktok-lens-plugin/main/install.sh | sh
```

Or manually:

```bash
git clone https://github.com/qah33-rgb/tiktok-lens-plugin.git ~/.gemini/config/plugins/tiktok-lens
mkdir -p ~/.gemini/skills
cp -r ~/.gemini/config/plugins/tiktok-lens/skills/tiktok-lens ~/.gemini/skills/tiktok-lens
```

## Tools (MCP & CLI)

| Tool / CLI | Purpose |
|---|---|
| `tiktok_inspect_video` / `inspect` | Metadata, stats, WebVTT speech transcript, optional media download |
| `tiktok_search_videos` / `search` | Keyword search + suggestions/hashtag/explore fallback |
| `tiktok_hashtag_videos` / `tag` | Public videos for a hashtag |
| `tiktok_trending` / `trending` | Explore feed (`all`, `comedy`, `gaming`, `food`, `sports`, `beauty`, `animals`, `tech`) |
| `tiktok_profile` / `profile` | Public creator profile stats & bio |
| `tiktok_get_comments` / `comments` | Best-effort public top comments |

## Requirements

- Python 3.10+ and [`uv`](https://docs.astral.sh/uv/) (auto-provisions `curl_cffi` & `playwright` without polluting global Python).
- Chrome or Chromium installed on the machine for hashtag/search browser fallback.
