"""Command line for x-outlier-audit."""

from __future__ import annotations

import argparse
import json
import sys

from .analyze import METRIC_CHOICES, analyze
from .loader import DEFAULT_AUTHOR, load_posts
from .report import render


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="x-outlier-audit",
        description="Find posts that beat their author's median. Reads a local CSV or JSON file. No network.",
    )
    p.add_argument("file", help="CSV, JSON or JSONL file of posts, or an X analytics export")
    p.add_argument("--author", default=DEFAULT_AUTHOR, help="author name to use when the file has no author column (analytics exports)")
    p.add_argument("--metric", choices=METRIC_CHOICES, default="engagement", help="what to compare (default: %(default)s = likes+replies+reposts+quotes+bookmarks)")
    p.add_argument("--min-multiple", type=float, default=3.0, help="outlier = at least this many times the author's median (default %(default)s)")
    p.add_argument("--min-posts", type=int, default=5, help="posts an author needs before a baseline is used (default %(default)s)")
    p.add_argument("--min-value", type=int, default=10, help="ignore outliers below this raw value (default %(default)s)")
    p.add_argument("--top", type=int, default=0, help="show only the top N outliers (default: all)")
    p.add_argument("-o", "--output", help="write the report to this file instead of printing it")
    p.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        load = load_posts(args.file, default_author=args.author)
    except (OSError, ValueError) as exc:  # json.JSONDecodeError is a ValueError
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not load.posts:
        print(f"error: no usable posts found ({load.rows_read} rows read, {len(load.skipped)} skipped)", file=sys.stderr)
        return 2
    an = analyze(load.posts, args.metric, args.min_multiple, args.min_posts, args.min_value)
    if args.top > 0:
        an.outliers = an.outliers[: args.top]
    if args.json:
        out = json.dumps(
            {
                "rows_read": load.rows_read,
                "skipped": len(load.skipped),
                "posts_checked": len(an.scored),
                "outliers": [
                    {
                        "author": s.post.author, "id": s.post.id, "multiple": round(s.multiple, 2),
                        "value": s.value, "baseline": s.baseline, "tags": s.tags,
                        "bookmark_like": s.bookmark_like, "reply_like": s.reply_like, "url": s.post.url,
                    }
                    for s in an.outliers
                ],
            },
            indent=2,
        )
    else:
        out = render(load, an, source=args.file)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
        print(f"wrote {args.output} ({len(an.outliers)} outliers from {len(an.scored)} checked posts)")
    else:
        print(out)
    return 0
