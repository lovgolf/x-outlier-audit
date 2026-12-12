from pathlib import Path

import pytest

from x_outlier_audit.analyze import analyze, format_tags
from x_outlier_audit.loader import Post, load_posts

DATA = Path(__file__).resolve().parent.parent / "data"


def mk(i, likes, author="a", text="t", **kw):
    return Post(id=str(i), author=author, text=text, likes=likes, replies=kw.pop("replies", 0), bookmarks=kw.pop("bookmarks", 0), **kw)


def test_median_baseline_and_multiple():
    posts = [mk(i, v) for i, v in enumerate([10, 10, 10, 10, 100])]
    an = analyze(posts, metric="likes", min_posts=5)
    assert an.authors[0].median == 10
    assert [o.value for o in an.outliers] == [100]
    assert an.outliers[0].multiple == 10.0


def test_baseline_is_per_author():
    posts = [mk(i, 10, "a") for i in range(5)] + [mk(10 + i, 1000, "b") for i in range(5)] + [mk(99, 50, "a")]
    an = analyze(posts, metric="likes", min_posts=5)
    names = {o.post.author for o in an.outliers}
    assert names == {"a"}  # 50 is 5x a's median; b's own 1000s are normal for b


def test_too_few_posts_gets_no_baseline():
    an = analyze([mk(i, 10) for i in range(3)], min_posts=5)
    assert an.authors[0].median is None and an.scored == [] and an.outliers == []


def test_min_value_filters_tiny_numbers():
    posts = [mk(i, 1) for i in range(5)] + [mk(9, 6)]
    assert analyze(posts, metric="likes", min_value=10).outliers == []
    assert len(analyze(posts, metric="likes", min_value=5).outliers) == 1


def test_zero_median_is_counted_as_one():
    posts = [mk(i, 0) for i in range(5)] + [mk(9, 30)]
    an = analyze(posts, metric="likes")
    assert an.outliers[0].multiple == 30.0


def test_ratios():
    posts = [mk(i, 10, bookmarks=1, replies=1) for i in range(5)] + [mk(9, 100, bookmarks=40, replies=25)]
    s = analyze(posts, metric="likes").outliers[0]
    assert s.bookmark_like == 0.4 and s.reply_like == 0.25


def test_ratio_is_none_when_no_likes():
    posts = [mk(i, 10) for i in range(5)] + [Post(id="z", author="a", text="t", likes=0, replies=50, bookmarks=5)]
    an = analyze(posts, metric="replies", min_value=1)
    z = [s for s in an.scored if s.post.id == "z"][0]
    assert z.bookmark_like is None and z.reply_like is None


def test_bad_metric():
    with pytest.raises(ValueError):
        analyze([mk(1, 1)], metric="nonsense")


def test_missing_metric_is_skipped():
    posts = [mk(i, 10) for i in range(5)]
    an = analyze(posts, metric="impressions")
    assert an.skipped_no_value == 5 and an.scored == []


def test_sample_data_exact_counts():
    res = load_posts(DATA / "sample_posts.csv")
    an = analyze(res.posts)
    assert len(res.posts) == 26
    assert len(an.scored) == 22          # author three has 4 posts: no baseline
    assert len(an.outliers) == 2
    assert {o.post.author for o in an.outliers} == {"fake_author_one", "fake_author_two"}


def test_tags():
    assert "thread" in format_tags(Post("1", "a", "1/ Big idea\nmore", likes=1))
    assert "thread" in format_tags(Post("1", "a", "a \U0001F9F5", likes=1))
    assert "question" in format_tags(Post("1", "a", "Why do fees matter?", likes=1))
    assert "question" not in format_tags(Post("1", "a", "see https://example.com/?a=1", likes=1))
    assert "link" in format_tags(Post("1", "a", "read https://example.com/x", likes=1))
    assert "image" in format_tags(Post("1", "a", "look", likes=1, media=1))
    t = format_tags(Post("1", "a", "look pic.x.com/abc", likes=1))
    assert "image" in t and "link" not in t
    assert "list" in format_tags(Post("1", "a", "Tips:\n- one\n- two\n- three", likes=1))
    assert "list" not in format_tags(Post("1", "a", "Tips:\n- one\n- two", likes=1))
    assert "list" in format_tags(Post("1", "a", "1. a\n2. b\n3. c", likes=1))
    assert format_tags(Post("1", "a", "plain words", likes=1)) == []
