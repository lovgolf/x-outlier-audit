"""Read posts from CSV, JSON or JSON lines into one simple shape.

Understands:
  * a plain CSV or JSON list with columns like author, text, likes, replies
  * an X analytics export (CSV with columns such as "Post text", "Likes")
  * X API v2 style JSON: {"data": [...], "includes": {"users": [...]}}
No network is used. Column names are matched loosely.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ALIASES = {
    "author": ["author", "username", "user_name", "handle", "screen_name", "author_username", "account", "user"],
    "text": ["text", "full_text", "post_text", "tweet", "content", "post"],
    "id": ["id", "post_id", "tweet_id"],
    "url": ["url", "link", "post_link", "permalink", "post_url"],
    "created_at": ["created_at", "date", "time", "timestamp", "posted_at"],
    "likes": ["likes", "like_count", "favorite_count", "favorites"],
    "replies": ["replies", "reply_count"],
    "reposts": ["reposts", "retweets", "retweet_count", "repost_count"],
    "quotes": ["quotes", "quote_count"],
    "bookmarks": ["bookmarks", "bookmark_count"],
    "impressions": ["impressions", "impression_count", "views", "view_count"],
    "media": ["media_count", "media", "has_media", "has_image", "images"],
}
METRICS = ["likes", "replies", "reposts", "quotes", "bookmarks", "impressions"]
DEFAULT_AUTHOR = "(unknown author)"


@dataclass
class Post:
    id: str
    author: str
    text: str
    created_at: str = ""
    url: str = ""
    likes: int | None = None
    replies: int | None = None
    reposts: int | None = None
    quotes: int | None = None
    bookmarks: int | None = None
    impressions: int | None = None
    media: int | None = None
    row: int = 0

    @property
    def engagement(self) -> int:
        """likes + replies + reposts + quotes + bookmarks (missing counts as 0)."""
        return sum(v or 0 for v in (self.likes, self.replies, self.reposts, self.quotes, self.bookmarks))

    def has_any_metric(self) -> bool:
        return any(getattr(self, m) is not None for m in METRICS)


@dataclass
class LoadResult:
    posts: list[Post] = field(default_factory=list)
    rows_read: int = 0
    skipped: list[tuple[int, str]] = field(default_factory=list)


def _key(k: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(k).lower()).strip("_")


def parse_count(value) -> int | None:
    """'1,234' -> 1234, '1.2K' -> 1200, '' -> None, True -> 1."""
    if value is None or isinstance(value, bool):
        return None if value is None else int(value)
    if isinstance(value, (int, float)):
        return int(value)
    s = str(value).strip().replace(",", "").replace(" ", "")
    if not s or s in ("-", "--", "null", "None", "N/A", "n/a"):
        return None
    mult = 1
    if s[-1] in "kKmM":
        mult = 1000 if s[-1] in "kK" else 1_000_000
        s = s[:-1]
    try:
        return int(round(float(s) * mult))
    except ValueError:
        return None


def _flatten(obj: dict, users: dict) -> dict:
    flat = {}
    for k, v in obj.items():
        if k in ("public_metrics", "metrics", "non_public_metrics", "organic_metrics") and isinstance(v, dict):
            for mk, mv in v.items():
                flat.setdefault(_key(mk), mv)
        elif isinstance(v, (dict, list)):
            if k == "attachments" and isinstance(v, dict) and v.get("media_keys"):
                flat.setdefault("media_count", len(v["media_keys"]))
            elif k == "media" and isinstance(v, list):
                flat.setdefault("media_count", len(v))
        else:
            flat.setdefault(_key(k), v)
    if "author" not in flat and flat.get("author_id") in users:
        flat["author"] = users[flat["author_id"]]
    return flat


def _pick(flat: dict, name: str):
    for alias in ALIASES[name]:
        if alias in flat and flat[alias] not in (None, ""):
            return flat[alias]
    return None


def _to_post(flat: dict, row: int, default_author: str) -> tuple[Post | None, str]:
    text = _pick(flat, "text")
    if text is None or not str(text).strip():
        return None, "no text"
    post = Post(
        id=str(_pick(flat, "id") or f"row{row}"),
        author=str(_pick(flat, "author") or default_author).lstrip("@"),
        text=str(text),
        created_at=str(_pick(flat, "created_at") or ""),
        url=str(_pick(flat, "url") or ""),
        row=row,
    )
    for m in METRICS:
        setattr(post, m, parse_count(_pick(flat, m)))
    media = _pick(flat, "media")
    if media is not None:
        if isinstance(media, str) and media.strip().lower() in ("true", "yes"):
            post.media = 1
        elif isinstance(media, str) and media.strip().lower() in ("false", "no"):
            post.media = 0
        else:
            post.media = parse_count(media)
    if not post.has_any_metric():
        return None, "no metrics"
    return post, ""


def load_posts(path: str | Path, default_author: str = DEFAULT_AUTHOR) -> LoadResult:
    p = Path(path)
    raw = p.read_text(encoding="utf-8-sig")
    suffix = p.suffix.lower()
    users: dict = {}
    records: list[dict] = []
    if suffix == ".csv":
        records = list(csv.DictReader(io.StringIO(raw, newline="")))
    elif suffix == ".jsonl":
        records = [json.loads(line) for line in raw.splitlines() if line.strip()]
    elif suffix == ".json":
        data = json.loads(raw)
        if isinstance(data, dict):
            for u in (data.get("includes") or {}).get("users", []):
                if isinstance(u, dict) and "id" in u and "username" in u:
                    users[u["id"]] = u["username"]
            data = data.get("data", data.get("posts", data.get("tweets", [])))
        if not isinstance(data, list):
            raise ValueError("JSON must be a list of posts, or an object with a 'data' list")
        records = data
    else:
        raise ValueError(f"unsupported file type '{suffix}': use .csv, .json or .jsonl")

    result = LoadResult(rows_read=len(records))
    for i, rec in enumerate(records, start=1):
        if not isinstance(rec, dict):
            result.skipped.append((i, "not an object"))
            continue
        flat = _flatten(rec, users) if suffix != ".csv" else {_key(k): v for k, v in rec.items() if k is not None}
        post, why = _to_post(flat, i, default_author)
        if post is None:
            result.skipped.append((i, why))
        else:
            result.posts.append(post)
    return result
