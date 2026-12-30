"""Unit + MCP protocol self-checks for TikTok Lens."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "tiktok-lens" / "scripts"))

import tiktok_core as tt  # noqa: E402


def test_parse_webvtt() -> None:
    sample = """WEBVTT

1
00:00:00.000 --> 00:00:02.000
<c>Halo</c> semua

2
00:00:02.000 --> 00:00:04.000
Halo semua
selamat datang
"""
    assert tt._parse_webvtt(sample) == "Halo semua selamat datang"


def test_resolve_video_url() -> None:
    assert tt.resolve_video_url("7106594312292453675") == "https://www.tiktok.com/video/7106594312292453675"
    assert tt.resolve_video_url("@tiktok/video/7106594312292453675") == "https://www.tiktok.com/@tiktok/video/7106594312292453675"


def test_normalize_video_item() -> None:
    raw = {
        "id": "123",
        "desc": "test #ai",
        "author": {"uniqueId": "tester", "nickname": "Tester", "verified": True},
        "stats": {"playCount": 100, "diggCount": 10, "commentCount": 2, "shareCount": 1, "collectCount": 3},
        "video": {"duration": 15, "subtitleInfos": [{"LanguageCodeName": "eng-US", "Url": "https://example.com/sub.vtt"}]},
        "challenges": [{"title": "ai"}],
    }
    norm = tt._normalize_video_item(raw)
    assert norm["url"] == "https://www.tiktok.com/@tester/video/123"
    assert norm["stats"]["views"] == 100
    assert norm["hashtags"] == ["ai"]
    assert norm["video"]["subtitles"][0]["language"] == "eng-US"


def test_mcp_stdio_roundtrip() -> None:
    payload = "\n".join(
        [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        ]
    ) + "\n"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "src" / "mcp_server.py")],
        input=payload,
        text=True,
        capture_output=True,
        check=True,
    )
    lines = [json.loads(line) for line in proc.stdout.strip().splitlines()]
    assert lines[0]["id"] == 1
    assert lines[0]["result"]["serverInfo"]["name"] == "tiktok-lens"
    tool_names = {t["name"] for t in lines[1]["result"]["tools"]}
    assert {"tiktok_inspect_video", "tiktok_search_videos", "tiktok_trending", "tiktok_profile"}.issubset(tool_names)


if __name__ == "__main__":
    test_parse_webvtt()
    test_resolve_video_url()
    test_normalize_video_item()
    test_mcp_stdio_roundtrip()
    print("All unit & MCP protocol checks passed.")
