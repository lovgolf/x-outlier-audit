"""Median baseline per author, outlier multiple, ratios and format tags."""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

from .loader import Post

METRIC_CHOICES = ["engagement", "likes", "replies", "reposts", "bookmarks", "impressions"]
TAGS = ["thread", "image", "link", "question", "list"]

_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_PIC_RE = re.compile(r"pic\.(?:x|twitter)\.com/\S+", re.IGNORECASE)
_THREAD_RE = re.compile(r"(?:^|\n)\s*\(?1\s*[/)]\s*(?:\d+\)?)?(?:\s|$)|\n\s*2\s*/\s*\d*", re.IGNORECASE)
_LIST_LINE_RE = re.compile(r"^\s*(?:[-*\u2022\u25aa\u2192\u2705]|\d+[.)])\s+\S")


def format_tags(post: Post) -> list[str]:
    text = post.text
    tags = []
    head = text[:80].lower()
    if "\U0001F9F5" in text or _THREAD_RE.search(text) or re.search(r"\bthread\b", head):
        tags.append("thread")
    if (post.media or 0) > 0 or _PIC_RE.search(text):
        tags.append("image")
    no_pic = _PIC_RE.sub(" ", text)
    if _URL_RE.search(no_pic):
        tags.append("link")
    if "?" in _URL_RE.sub(" ", text):
        tags.append("question")
    if sum(1 for line in text.splitlines() if _LIST_LINE_RE.match(line)) >= 3:
        tags.append("list")
    return tags


def metric_value(post: Post, metric: str) -> int | None:
    if metric == "engagement":
        return post.engagement
    return getattr(post, metric)


def ratio(num: int | None, den: int | None) -> float | None:
    if num is None or not den:
        return None
    return num / den


@dataclass
class Scored:
    post: Post
    value: int
    baseline: float
    multiple: float
    tags: list[str]
    bookmark_like: float | None
    reply_like: float | None


@dataclass
class AuthorStats:
    author: str
    posts: int
    median: float | None  # None when there are too few posts for a baseline
    best: int
    outliers: int = 0


@dataclass
class Analysis:
    metric: str
    min_multiple: float
    min_posts: int
    min_value: int
    posts_used: int
    skipped_no_value: int
    authors: list[AuthorStats]
    scored: list[Scored]       # every post that has a baseline
    outliers: list[Scored]
    tag_counts_all: dict[str, int] = field(default_factory=dict)
    tag_counts_outliers: dict[str, int] = field(default_factory=dict)


def analyze(
    posts: list[Post],
    metric: str = "engagement",
    min_multiple: float = 3.0,
    min_posts: int = 5,
    min_value: int = 10,
) -> Analysis:
    if metric not in METRIC_CHOICES:
        raise ValueError(f"metric must be one of {METRIC_CHOICES}")
    by_author: dict[str, list[tuple[Post, int]]] = {}
    skipped = 0
    for p in posts:
        v = metric_value(p, metric)
        if v is None:
            skipped += 1
            continue
        by_author.setdefault(p.author, []).append((p, v))

    authors: list[AuthorStats] = []
    scored: list[Scored] = []
    for name in sorted(by_author):
        items = by_author[name]
        values = [v for _, v in items]
        if len(items) < min_posts:
            authors.append(AuthorStats(name, len(items), None, max(values)))
            continue
        med = statistics.median(values)
        base = max(med, 1.0)  # a median of 0 would divide by zero; count it as 1
        stats = AuthorStats(name, len(items), med, max(values))
        for p, v in items:
            scored.append(
                Scored(p, v, med, v / base, format_tags(p), ratio(p.bookmarks, p.likes), ratio(p.replies, p.likes))
            )
        authors.append(stats)

    outliers = [s for s in scored if s.multiple >= min_multiple and s.value >= min_value]
    outliers.sort(key=lambda s: (-s.multiple, -s.value, s.post.id))
    counts = {a.author: a for a in authors}
    for o in outliers:
        counts[o.post.author].outliers += 1
    all_tags = {t: 0 for t in TAGS}
    out_tags = {t: 0 for t in TAGS}
    for s in scored:
        for t in s.tags:
            all_tags[t] += 1
    for s in outliers:
        for t in s.tags:
            out_tags[t] += 1
    return Analysis(metric, min_multiple, min_posts, min_value, len(scored) + sum(a.posts for a in authors if a.median is None), skipped, authors, scored, outliers, all_tags, out_tags)
