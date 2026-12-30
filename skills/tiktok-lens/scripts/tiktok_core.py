"""Zero-API TikTok viewer, transcript extractor, and search engine."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

EXPLORE_CATEGORIES = {
    "all": 120,
    "comedy": 104,
    "gaming": 103,
    "food": 105,
    "sports": 112,
    "beauty": 102,
    "animals": 113,
    "tech": 118,
}


def _http_session():
    try:
        from curl_cffi import requests

        return requests.Session(impersonate="chrome131")
    except Exception:
        return None


def _fetch_text(url: str, timeout: int = 15, headers: dict[str, str] | None = None) -> tuple[int, str, str]:
    import time

    hdrs = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9,id;q=0.8"}
    if headers:
        hdrs.update(headers)
    last_err: Exception | None = None
    for attempt in range(2):
        try:
            sess = _http_session()
            if sess is not None:
                r = sess.get(url, headers=hdrs, timeout=timeout, allow_redirects=True)
                return r.status_code, str(r.url), r.text
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.geturl(), resp.read().decode("utf-8", "ignore")
        except Exception as exc:
            last_err = exc
            if attempt == 0:
                time.sleep(1)
    assert last_err is not None
    raise last_err


def _fetch_bytes(url: str, timeout: int = 25, headers: dict[str, str] | None = None) -> bytes:
    hdrs = {"User-Agent": UA, "Referer": "https://www.tiktok.com/"}
    if headers:
        hdrs.update(headers)
    sess = _http_session()
    if sess is not None:
        r = sess.get(url, headers=hdrs, timeout=timeout, allow_redirects=True)
        r.raise_for_status()
        return r.content
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _extract_universal_data(html: str) -> dict[str, Any]:
    m = re.search(
        r'<script[^>]+id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
        html,
        re.S,
    )
    if not m:
        return {}
    try:
        return json.loads(m.group(1)).get("__DEFAULT_SCOPE__", {})
    except Exception:
        return {}


def _parse_webvtt(vtt: str) -> str:
    lines: list[str] = []
    for raw in vtt.splitlines():
        line = raw.strip()
        if (
            not line
            or line.startswith("WEBVTT")
            or line.startswith("NOTE")
            or "-->" in line
            or line.isdigit()
        ):
            continue
        clean = re.sub(r"<[^>]+>", "", line).strip()
        if clean and (not lines or lines[-1] != clean):
            lines.append(clean)
    return " ".join(lines)


def _normalize_video_item(item: dict[str, Any]) -> dict[str, Any]:
    author = item.get("author") or {}
    if isinstance(author, str):
        author = {"uniqueId": author}
    username = author.get("uniqueId") or item.get("authorId") or ""
    vid = str(item.get("id") or "")
    stats = item.get("stats") or item.get("statsV2") or {}
    video = item.get("video") or {}
    music = item.get("music") or {}
    challenges = [c.get("title") for c in (item.get("challenges") or []) if c.get("title")]
    subtitles = []
    for sub in video.get("subtitleInfos") or []:
        url = sub.get("Url") or sub.get("url")
        if url:
            subtitles.append(
                {
                    "language": sub.get("LanguageCodeName") or sub.get("language") or "unknown",
                    "source": sub.get("Source") or "ASR",
                    "url": url,
                }
            )
    images = []
    img_post = item.get("imagePost") or {}
    for img in img_post.get("images") or []:
        urls = (img.get("imageURL") or {}).get("urlList") or []
        if urls:
            images.append(urls[0])

    url = (
        f"https://www.tiktok.com/@{username}/video/{vid}"
        if username and vid
        else f"https://www.tiktok.com/video/{vid}"
        if vid
        else ""
    )
    return {
        "id": vid,
        "url": url,
        "desc": item.get("desc") or "",
        "created_at": item.get("createTime"),
        "author": {
            "username": username,
            "nickname": author.get("nickname") or "",
            "verified": bool(author.get("verified")),
            "bio": author.get("signature") or "",
        },
        "stats": {
            "views": int(stats.get("playCount") or 0),
            "likes": int(stats.get("diggCount") or 0),
            "comments": int(stats.get("commentCount") or 0),
            "shares": int(stats.get("shareCount") or 0),
            "saves": int(stats.get("collectCount") or 0),
        },
        "music": {
            "title": music.get("title") or "",
            "author": music.get("authorName") or "",
            "duration_s": music.get("duration") or 0,
        },
        "hashtags": challenges,
        "video": {
            "duration_s": video.get("duration") or 0,
            "width": video.get("width") or 0,
            "height": video.get("height") or 0,
            "cover_url": video.get("originCover") or video.get("cover") or "",
            "play_url": video.get("playAddr") or video.get("downloadAddr") or "",
            "is_photo_post": bool(images),
            "image_urls": images,
            "subtitles": subtitles,
        },
    }


def resolve_video_url(url_or_id: str) -> str:
    s = url_or_id.strip()
    if s.isdigit():
        return f"https://www.tiktok.com/video/{s}"
    if re.match(r"^@[^/]+/video/\d+$", s):
        return f"https://www.tiktok.com/{s}"
    if not s.startswith("http"):
        return f"https://www.tiktok.com/{s.lstrip('/')}"
    if "vm.tiktok.com" in s or "vt.tiktok.com" in s or "/t/" in s:
        try:
            _, final_url, _ = _fetch_text(s, timeout=10)
            return final_url.split("?")[0]
        except Exception:
            return s
    return s


def inspect_video(
    url_or_id: str,
    download_media: bool = False,
    output_dir: str = "/tmp/tiktok-lens",
    include_transcript: bool = True,
) -> dict[str, Any]:
    """Fetch complete metadata, stats, WebVTT transcript, and optional media files."""
    target = resolve_video_url(url_or_id)
    sess = _http_session()
    hdrs = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}

    html = ""
    final_url = target
    if sess is not None:
        r = sess.get(target, headers=hdrs, timeout=15, allow_redirects=True)
        final_url = str(r.url).split("?")[0]
        html = r.text
    else:
        _, final_url, html = _fetch_text(target, timeout=15)

    scope = _extract_universal_data(html)
    item = (scope.get("webapp.video-detail") or {}).get("itemInfo", {}).get("itemStruct")

    if not item:
        # Fallback to public oEmbed (always works without auth)
        oembed_url = f"https://www.tiktok.com/oembed?url={urllib.parse.quote(final_url, safe='')}"
        _, _, raw = _fetch_text(oembed_url, timeout=10)
        oe = json.loads(raw)
        return {
            "source": "oembed_fallback",
            "url": final_url,
            "title": oe.get("title", ""),
            "author": {
                "username": oe.get("author_unique_id", ""),
                "nickname": oe.get("author_name", ""),
                "profile_url": oe.get("author_url", ""),
            },
            "thumbnail_url": oe.get("thumbnail_url", ""),
            "note": "Full itemStruct unavailable; returned oEmbed metadata.",
        }

    info = _normalize_video_item(item)
    info["source"] = "universal_data"
    if not info["url"]:
        info["url"] = final_url

    # Fetch and parse WebVTT subtitles if present
    transcripts: list[dict[str, str]] = []
    if include_transcript:
        for sub in info["video"]["subtitles"][:3]:
            try:
                _, _, vtt = _fetch_text(sub["url"], timeout=10)
                text = _parse_webvtt(vtt)
                if text:
                    transcripts.append({"language": sub["language"], "source": sub["source"], "text": text})
            except Exception:
                continue
    info["transcripts"] = transcripts

    if download_media:
        out = Path(output_dir) / (info["id"] or "video")
        out.mkdir(parents=True, exist_ok=True)
        saved: dict[str, Any] = {"dir": str(out), "images": []}
        cover = info["video"]["cover_url"]
        if cover:
            try:
                p = out / "cover.jpg"
                p.write_bytes(_fetch_bytes(cover))
                saved["cover_path"] = str(p)
            except Exception as e:
                saved["cover_error"] = str(e)
        for idx, img_url in enumerate(info["video"]["image_urls"][:10]):
            try:
                p = out / f"slide_{idx + 1}.jpg"
                p.write_bytes(_fetch_bytes(img_url))
                saved["images"].append(str(p))
            except Exception:
                pass
        play_url = info["video"]["play_url"]
        if play_url and not info["video"]["is_photo_post"]:
            try:
                data = (
                    sess.get(play_url, headers={"User-Agent": UA, "Referer": "https://www.tiktok.com/"}, timeout=30).content
                    if sess is not None
                    else _fetch_bytes(play_url)
                )
                if len(data) > 4096:
                    vp = out / "video.mp4"
                    vp.write_bytes(data)
                    saved["video_path"] = str(vp)
            except Exception as e:
                saved["video_error"] = str(e)
        info["downloaded_media"] = saved

    return info


def get_suggestions(query: str) -> list[str]:
    url = (
        "https://www.tiktok.com/api/search/general/preview/?"
        + urllib.parse.urlencode({"aid": 1988, "app_name": "tiktok_web", "keyword": query})
    )
    try:
        _, _, raw = _fetch_text(url, timeout=10)
        data = json.loads(raw)
        return [s["content"] for s in (data.get("sug_list") or []) if s.get("content")]
    except Exception:
        return []


def get_trending(limit: int = 15, category: str = "all") -> dict[str, Any]:
    cat_id = EXPLORE_CATEGORIES.get(category.lower(), 120)
    url = (
        "https://www.tiktok.com/api/explore/item_list/?"
        + urllib.parse.urlencode(
            {"aid": 1988, "app_name": "tiktok_web", "count": min(max(limit, 1), 30), "categoryType": cat_id}
        )
    )
    items: list[dict[str, Any]] = []
    sess = _http_session()
    if sess is not None:
        try:
            sess.get("https://www.tiktok.com/@tiktok", headers={"User-Agent": UA}, timeout=10)
            r = sess.get(url, headers={"User-Agent": UA, "Referer": "https://www.tiktok.com/explore"}, timeout=15)
            if r.text.strip():
                items = (json.loads(r.text).get("itemList") or [])[:limit]
        except Exception:
            pass
    if not items:
        try:
            for pl in _playwright_collect("https://www.tiktok.com/explore", "/api/explore/item_list/", wait_ms=3500):
                items.extend(pl.get("itemList") or [])
                if len(items) >= limit:
                    break
        except Exception:
            pass
    videos = [_normalize_video_item(it) for it in items[:limit]]
    return {"source": "explore_api", "category": category, "count": len(videos), "videos": videos}


def get_profile(username: str) -> dict[str, Any]:
    handle = username.strip().lstrip("@")
    url = f"https://www.tiktok.com/@{handle}"
    _, _, html = _fetch_text(url, timeout=15)
    scope = _extract_universal_data(html)
    ud = (scope.get("webapp.user-detail") or {}).get("userInfo") or {}
    user = ud.get("user") or {}
    stats = ud.get("stats") or ud.get("statsV2") or {}
    if not user:
        return {"error": f"Profile @{handle} not found or blocked", "url": url}
    return {
        "source": "universal_data",
        "username": user.get("uniqueId") or handle,
        "nickname": user.get("nickname") or "",
        "verified": bool(user.get("verified")),
        "bio": user.get("signature") or "",
        "avatar_url": user.get("avatarLarger") or user.get("avatarMedium") or "",
        "url": url,
        "stats": {
            "followers": int(stats.get("followerCount") or 0),
            "following": int(stats.get("followingCount") or 0),
            "likes": int(stats.get("heartCount") or stats.get("heart") or 0),
            "videos": int(stats.get("videoCount") or 0),
        },
    }


def _find_chrome_executable() -> str | None:
    for candidate in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if os.path.exists(candidate):
            return candidate
    return None


def _playwright_collect(page_url: str, api_substr: str, wait_ms: int = 3500) -> list[dict[str, Any]]:
    from playwright.sync_api import sync_playwright

    captured: list[dict[str, Any]] = []
    exe = _find_chrome_executable()
    launch_kw: dict[str, Any] = {
        "headless": True,
        "args": ["--no-sandbox", "--disable-blink-features=AutomationControlled"],
    }
    if exe:
        launch_kw["executable_path"] = exe

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kw)
        ctx = browser.new_context(user_agent=UA, viewport={"width": 1280, "height": 800})
        page = ctx.new_page()

        def on_resp(r):
            if api_substr in r.url and r.status == 200:
                try:
                    body = r.text()
                    if body:
                        captured.append(json.loads(body))
                except Exception:
                    pass

        page.on("response", on_resp)
        page.goto(page_url, wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(wait_ms)
        browser.close()
    return captured


def get_hashtag_videos(hashtag: str, limit: int = 15) -> dict[str, Any]:
    tag = re.sub(r"[^a-zA-Z0-9_\u00C0-\u024F]", "", hashtag.lstrip("#"))
    if not tag:
        return {"error": "Empty hashtag", "videos": []}
    url = f"https://www.tiktok.com/tag/{urllib.parse.quote(tag)}"
    try:
        payloads = _playwright_collect(url, "/api/challenge/item_list/")
    except Exception as e:
        return {"source": "hashtag_playwright", "hashtag": tag, "error": str(e), "videos": []}

    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for pl in payloads:
        for it in pl.get("itemList") or []:
            vid = str(it.get("id") or "")
            if vid and vid not in seen:
                seen.add(vid)
                items.append(_normalize_video_item(it))
                if len(items) >= limit:
                    break
        if len(items) >= limit:
            break
    return {"source": "hashtag_playwright", "hashtag": tag, "url": url, "count": len(items), "videos": items}


def search_videos(query: str, limit: int = 10) -> dict[str, Any]:
    """Search TikTok videos with zero paid API keys.

    Tries direct TikTok search via Playwright/API first (works on residential IPs),
    then automatically falls back to live search suggestions + hashtag feeds + explore matching.
    """
    q = query.strip()
    suggestions = get_suggestions(q)
    videos: list[dict[str, Any]] = []
    seen: set[str] = set()
    sources_used: list[str] = []

    def add_items(raw_items: list[dict[str, Any]]) -> None:
        for it in raw_items:
            vid = str(it.get("id") or "")
            if vid and vid not in seen:
                seen.add(vid)
                videos.append(it)

    # 1. Try Playwright TikTok search interception (succeeds on residential IPs)
    try:
        search_url = f"https://www.tiktok.com/search/video?q={urllib.parse.quote(q)}"
        payloads = _playwright_collect(search_url, "/api/search/", wait_ms=3500)
        for pl in payloads:
            raw_list = pl.get("item_list") or []
            for entry in pl.get("data") or []:
                if isinstance(entry, dict) and entry.get("item"):
                    raw_list.append(entry["item"])
            if raw_list:
                add_items([_normalize_video_item(x) for x in raw_list])
        if videos:
            sources_used.append("tiktok_search")
    except Exception:
        pass

    # 2. Fallback: Hashtag feeds built from query & top suggestion
    if len(videos) < limit:
        candidates = [re.sub(r"\s+", "", q)]
        for s in suggestions[:2]:
            slug = re.sub(r"\s+", "", s)
            if slug and slug not in candidates:
                candidates.append(slug)
        for tok in q.split():
            if len(tok) >= 3 and tok not in candidates:
                candidates.append(tok)
        for tag in candidates[:2]:
            if len(videos) >= limit:
                break
            res = get_hashtag_videos(tag, limit=limit - len(videos))
            if res.get("videos"):
                add_items(res["videos"])
                if f"tag:{tag}" not in sources_used:
                    sources_used.append(f"tag:{tag}")

    # 3. Fallback: Match keywords against live Explore feed
    if len(videos) < limit:
        try:
            exp = get_trending(limit=30)
            tokens = [t.lower() for t in re.findall(r"\w+", q) if len(t) >= 2]
            scored = []
            for v in exp.get("videos") or []:
                hay = f"{v.get('desc', '')} {' '.join(v.get('hashtags', []))}".lower()
                score = sum(1 for t in tokens if t in hay)
                if score > 0:
                    scored.append((score, v))
            scored.sort(key=lambda x: x[0], reverse=True)
            if scored:
                add_items([v for _, v in scored])
                sources_used.append("explore_match")
        except Exception:
            pass

    return {
        "query": q,
        "sources": sources_used,
        "suggestions": suggestions,
        "count": len(videos[:limit]),
        "videos": videos[:limit],
    }


def get_comments(url_or_id: str, limit: int = 20) -> dict[str, Any]:
    target = resolve_video_url(url_or_id)
    try:
        payloads = _playwright_collect(target, "/api/comment/list/", wait_ms=4000)
    except Exception as e:
        return {"url": target, "error": str(e), "comments": []}
    comments: list[dict[str, Any]] = []
    for pl in payloads:
        for c in pl.get("comments") or []:
            u = c.get("user") or {}
            comments.append(
                {
                    "user": u.get("unique_id") or u.get("nickname") or "",
                    "text": c.get("text") or "",
                    "likes": int(c.get("digg_count") or 0),
                    "replies": int(c.get("reply_comment_total") or 0),
                }
            )
            if len(comments) >= limit:
                break
    return {"url": target, "count": len(comments), "comments": comments}
