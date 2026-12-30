#!/usr/bin/env python3
"""CLI wrapper for TikTok Lens (works standalone or via uv --with curl_cffi)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Support running both from repo checkout and installed skill folder
for candidate in (
    Path(__file__).resolve().parents[3] / "src",
    Path(__file__).resolve().parent,
):
    if (candidate / "tiktok_core.py").exists():
        sys.path.insert(0, str(candidate))
        break

import tiktok_core as tt  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="TikTok Lens CLI (100% free, no API key, no login)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_vid = sub.add_parser("inspect", help="Inspect a TikTok video URL or ID")
    p_vid.add_argument("url_or_id")
    p_vid.add_argument("--download", action="store_true", help="Download cover/slides/video locally")
    p_vid.add_argument("--out", default="/tmp/tiktok-lens")
    p_vid.add_argument("--no-transcript", action="store_true")

    p_srch = sub.add_parser("search", help="Search TikTok videos by keyword")
    p_srch.add_argument("query")
    p_srch.add_argument("--limit", type=int, default=10)

    p_tag = sub.add_parser("tag", help="Get videos for a hashtag")
    p_tag.add_argument("hashtag")
    p_tag.add_argument("--limit", type=int, default=15)

    p_tr = sub.add_parser("trending", help="Get trending/explore videos")
    p_tr.add_argument("--category", default="all", choices=sorted(tt.EXPLORE_CATEGORIES))
    p_tr.add_argument("--limit", type=int, default=15)

    p_prof = sub.add_parser("profile", help="Get public creator profile")
    p_prof.add_argument("username")

    p_cmt = sub.add_parser("comments", help="Best-effort public top comments")
    p_cmt.add_argument("url_or_id")
    p_cmt.add_argument("--limit", type=int, default=20)

    p_sug = sub.add_parser("suggest", help="Get live TikTok search suggestions")
    p_sug.add_argument("query")

    args = ap.parse_args()
    if args.cmd == "inspect":
        out = tt.inspect_video(
            args.url_or_id,
            download_media=args.download,
            output_dir=args.out,
            include_transcript=not args.no_transcript,
        )
    elif args.cmd == "search":
        out = tt.search_videos(args.query, limit=args.limit)
    elif args.cmd == "tag":
        out = tt.get_hashtag_videos(args.hashtag, limit=args.limit)
    elif args.cmd == "trending":
        out = tt.get_trending(limit=args.limit, category=args.category)
    elif args.cmd == "profile":
        out = tt.get_profile(args.username)
    elif args.cmd == "comments":
        out = tt.get_comments(args.url_or_id, limit=args.limit)
    else:
        out = {"query": args.query, "suggestions": tt.get_suggestions(args.query)}

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
