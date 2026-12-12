# x-outlier-audit

[![tests](https://github.com/lovgolf/x-outlier-audit/actions/workflows/tests.yml/badge.svg)](https://github.com/lovgolf/x-outlier-audit/actions/workflows/tests.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Give it a file of posts. It tells you which ones beat their author's usual numbers, by how much, and what they had in common. It works from files on your computer, so there is **no API key, no login and no network**.

Plain Python, standard library only.

## Install

~~~bash
git clone https://github.com/lovgolf/x-outlier-audit
cd x-outlier-audit
python -m pip install .
~~~

Python 3.10 or newer. You can also run it from the repo folder with `python -m x_outlier_audit ...`.

## Run

~~~bash
x-outlier-audit data/sample_posts.csv
x-outlier-audit data/sample_posts.csv -o report.md --top 10
x-outlier-audit data/sample_analytics_export.csv --author me      # X analytics export, no author column
x-outlier-audit data/sample_api_v2.json --metric likes --min-multiple 2
~~~

All sample files in `data/` are **made-up data** (every post is labelled FAKE). Replace them with your own export.

## What it reports

1. **Median baseline per author.** The middle value of that author's posts, so one viral post does not distort it.
2. **Outlier multiple.** A post's value divided by its author's median. Default: outlier at 3x or more, and at least 10 on the metric (so 3 likes vs a median of 1 is not an outlier).
3. **Ratios.** Bookmarks per like and replies per like, for every outlier. Shown as n/a when there are no likes.
4. **Format tags.** `thread`, `image`, `link`, `question`, `list`, from simple text rules. The report counts how many of all posts and how many outliers carry each tag.
5. **Exact counts.** Rows read, rows skipped (with reasons), authors, posts checked, outliers. If nothing clears the bar, the report says so plainly.

The default metric is `engagement` = likes + replies + reposts + quotes + bookmarks. Use `--metric` for likes, replies, reposts, bookmarks or impressions.

Example from the sample file:

~~~text
- Rows read: 26
- Rows skipped: 0
- Authors: 3 (2 with a baseline, 1 with too few posts)
- Posts checked against a baseline: 22
- Outliers: 2
~~~

## Input files

| Kind | What it looks like |
|---|---|
| CSV | Columns such as `author`, `text`, `likes`, `replies`, `reposts`, `quotes`, `bookmarks`, `impressions`, `url`, `media_count`. Names are matched loosely (`username`, `like_count`, `Post text` and so on). |
| X analytics export (CSV) | Has no author column, so pass `--author`. Columns like `Post text`, `Likes`, `Bookmarks`, `Replies` are picked up. |
| JSON / JSONL | A list of posts, or X API v2 style `{"data": [...], "includes": {"users": [...]}}` with `public_metrics`. |

Rows with no text or no numbers are skipped, and the report counts them.

## Limits

- It reads numbers you give it. It does not fetch anything, so it is only as good as the file.
- Few posts means a shaky median. With fewer than about 20 posts per author, treat results as hints. Authors with fewer than `--min-posts` (default 5) get no baseline.
- A median of 0 is counted as 1 so a multiple can be worked out.
- It shows what did well, not why. Many outliers come from timing, who shared a post, or news.
- Format tags are simple text rules and will sometimes be wrong. Image tags need a media column or a pic link in the text.
- Only count metrics are used. It does not read replies, sentiment or topics.
- Not financial advice, and no guarantee that copying a format will repeat a result.

## Develop

~~~bash
python -m pip install -e . pytest
python -m pytest -q
~~~

All tests run offline on the fake sample data.

## Credit

Method inspired by ScrapeCreators' outlier-post-finder and mehulkundu's x-audit (both MIT). Independent implementation.

## Not financial advice

This is a research aid. It is not financial advice, it promises nothing, and it comes with no guarantee of any kind (see the MIT [LICENSE](LICENSE)).
