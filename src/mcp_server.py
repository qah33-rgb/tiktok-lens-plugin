"""Minimal zero-dependency stdio MCP server (JSON-RPC 2.0) for TikTok Lens."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "tiktok-lens" / "scripts"))
import tiktok_core as tt  # noqa: E402

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "tiktok-lens", "version": "0.1.0"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "tiktok_inspect_video",
        "description": (
            "Inspect a TikTok video or photo post without login or API keys. "
            "Returns caption, stats, creator, music, hashtags, WebVTT speech transcript, "
            "and optionally downloads cover/video/slides locally so the agent can view media directly."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url_or_id": {"type": "string", "description": "TikTok video URL (incl. vt/vm short links), @user/video/id, or numeric ID."},
                "download_media": {"type": "boolean", "default": False, "description": "Download cover, slides, and mp4 locally for visual inspection."},
                "output_dir": {"type": "string", "default": "/tmp/tiktok-lens"},
                "include_transcript": {"type": "boolean", "default": True},
            },
            "required": ["url_or_id"],
        },
    },
    {
        "name": "tiktok_search_videos",
        "description": (
            "Search TikTok videos by keyword without login or paid APIs. "
            "Uses direct search when unblocked, plus live search suggestions, hashtag feeds, and explore matching."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords."},
                "limit": {"type": "integer", "default": 10, "minimum": 1, "maximum": 30},
            },
            "required": ["query"],
        },
    },
    {
        "name": "tiktok_hashtag_videos",
        "description": "Fetch public TikTok videos for a hashtag/challenge without login or API keys.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "hashtag": {"type": "string", "description": "Hashtag name with or without #."},
                "limit": {"type": "integer", "default": 15, "minimum": 1, "maximum": 30},
            },
            "required": ["hashtag"],
        },
    },
    {
        "name": "tiktok_trending",
        "description": "Fetch trending/explore TikTok videos by category without login or API keys.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 15, "minimum": 1, "maximum": 30},
                "category": {
                    "type": "string",
                    "default": "all",
                    "enum": ["all", "comedy", "gaming", "food", "sports", "beauty", "animals", "tech"],
                },
            },
        },
    },
    {
        "name": "tiktok_profile",
        "description": "Fetch public TikTok creator profile info and follower/like/video counts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "username": {"type": "string", "description": "TikTok username with or without @."},
            },
            "required": ["username"],
        },
    },
    {
        "name": "tiktok_get_comments",
        "description": "Best-effort public top comments for a TikTok video without login.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url_or_id": {"type": "string"},
                "limit": {"type": "integer", "default": 20, "minimum": 1, "maximum": 50},
            },
            "required": ["url_or_id"],
        },
    },
]

DISPATCH = {
    "tiktok_inspect_video": lambda a: tt.inspect_video(
        a["url_or_id"],
        download_media=bool(a.get("download_media", False)),
        output_dir=a.get("output_dir", "/tmp/tiktok-lens"),
        include_transcript=bool(a.get("include_transcript", True)),
    ),
    "tiktok_search_videos": lambda a: tt.search_videos(a["query"], limit=int(a.get("limit", 10))),
    "tiktok_hashtag_videos": lambda a: tt.get_hashtag_videos(a["hashtag"], limit=int(a.get("limit", 15))),
    "tiktok_trending": lambda a: tt.get_trending(limit=int(a.get("limit", 15)), category=a.get("category", "all")),
    "tiktok_profile": lambda a: tt.get_profile(a["username"]),
    "tiktok_get_comments": lambda a: tt.get_comments(a["url_or_id"], limit=int(a.get("limit", 20))),
}


def _send(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle_message(msg: dict[str, Any]) -> None:
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "initialize":
        _send(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": SERVER_INFO,
                },
            }
        )
    elif method == "notifications/initialized":
        return
    elif method == "ping" and req_id is not None:
        _send({"jsonrpc": "2.0", "id": req_id, "result": {}})
    elif method == "tools/list":
        _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        fn = DISPATCH.get(name)
        if fn is None:
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True},
                }
            )
            return
        try:
            res = fn(args)
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]},
                }
            )
        except Exception as exc:
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}], "isError": True},
                }
            )
    elif req_id is not None:
        _send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        handle_message(msg)


if __name__ == "__main__":
    main()
