"""Markdown report with exact counts."""

from __future__ import annotations

from collections import Counter

from .analyze import TAGS, Analysis
from .loader import LoadResult


def _cell(text: str, width: int = 70) -> str:
    t = " ".join(text.split()).replace("|", "\\|")
    return t if len(t) <= width else t[: width - 1].rstrip() + "…"


def _fmt_ratio(r: float | None) -> str:
    return "n/a" if r is None else f"{r:.2f}"


def _fmt_num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def _n(v) -> str:
    return "n/a" if v is None else str(v)


def render(load: LoadResult, an: Analysis, source: str = "") -> str:
    L: list[str] = []
    L.append("# X outlier audit")
    L.append("")
    if source:
        L.append(f"Source file: `{source}`")
    L.append(
        f"Settings: metric `{an.metric}`, outlier = at least {an.min_multiple:g}x the author's median "
        f"and at least {an.min_value} on that metric, baseline needs {an.min_posts}+ posts per author."
    )
    L.append("")
    L.append("## Counts")
    L.append("")
    no_baseline = [a for a in an.authors if a.median is None]
    reasons = Counter(why for _, why in load.skipped)
    L.append(f"- Rows read: {load.rows_read}")
    detail = " (" + ", ".join(f"{n} {r}" for r, n in sorted(reasons.items())) + ")" if reasons else ""
    L.append(f"- Rows skipped: {len(load.skipped)}{detail}")
    L.append(f"- Posts with the chosen metric: {an.posts_used}")
    if an.skipped_no_value:
        L.append(f"- Posts missing the chosen metric: {an.skipped_no_value}")
    L.append(f"- Authors: {len(an.authors)} ({len(an.authors) - len(no_baseline)} with a baseline, {len(no_baseline)} with too few posts)")
    L.append(f"- Posts checked against a baseline: {len(an.scored)}")
    L.append(f"- Outliers: {len(an.outliers)}")
    L.append("")

    L.append("## Authors")
    L.append("")
    L.append("| Author | Posts | Median | Best | Outliers |")
    L.append("|---|---:|---:|---:|---:|")
    for a in an.authors:
        med = "too few posts" if a.median is None else _fmt_num(a.median)
        outs = "-" if a.median is None else str(a.outliers)
        L.append(f"| {a.author} | {a.posts} | {med} | {a.best} | {outs} |")
    L.append("")

    L.append("## Outliers")
    L.append("")
    if not an.outliers:
        L.append(f"Quiet: none of the {len(an.scored)} checked posts reached {an.min_multiple:g}x its author's median.")
        L.append("")
    else:
        L.append("| # | Author | Multiple | Value | Likes | Replies | Bookmarks | Bookmark/like | Reply/like | Tags | Post |")
        L.append("|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
        for i, s in enumerate(an.outliers, start=1):
            p = s.post
            ref = _cell(p.text)
            if p.url:
                ref = f"[{ref}]({p.url})"
            L.append(
                f"| {i} | {p.author} | {s.multiple:.1f}x | {s.value} | {_n(p.likes)} | {_n(p.replies)} | {_n(p.bookmarks)} | "
                f"{_fmt_ratio(s.bookmark_like)} | {_fmt_ratio(s.reply_like)} | {', '.join(s.tags) or '-'} | {ref} |"
            )
        L.append("")

    L.append("## Format tags")
    L.append("")
    L.append(f"Counts of tagged posts among all {len(an.scored)} checked posts and among the {len(an.outliers)} outliers.")
    L.append("")
    L.append("| Tag | All posts | Outliers |")
    L.append("|---|---:|---:|")
    for t in TAGS:
        L.append(f"| {t} | {an.tag_counts_all.get(t, 0)} | {an.tag_counts_outliers.get(t, 0)} |")
    L.append("")

    L.append("## Limits")
    L.append("")
    L.append("- These are counts from the file you gave it. It cannot tell why a post did well.")
    L.append("- A small number of posts gives a shaky median. Treat results with fewer than about 20 posts per author as hints only.")
    L.append("- A median of 0 is counted as 1 so the multiple can be worked out.")
    L.append("- Format tags are simple text rules and will sometimes be wrong.")
    L.append("- Not financial advice. No guarantee that copying a post format will repeat its result.")
    L.append("")
    return "\n".join(L)
