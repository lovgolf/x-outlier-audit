import json
from pathlib import Path

import pytest

from x_outlier_audit.loader import load_posts, parse_count

DATA = Path(__file__).resolve().parent.parent / "data"


def test_parse_count():
    assert parse_count("1,234") == 1234
    assert parse_count("1.2K") == 1200
    assert parse_count("2m") == 2_000_000
    assert parse_count("") is None
    assert parse_count(None) is None
    assert parse_count("n/a") is None
    assert parse_count(7) == 7
    assert parse_count("abc") is None


def test_sample_csv_loads_all_rows():
    res = load_posts(DATA / "sample_posts.csv")
    assert res.rows_read == 26 and len(res.posts) == 26 and res.skipped == []
    assert {p.author for p in res.posts} == {"fake_author_one", "fake_author_two", "fake_author_three"}
    first = res.posts[0]
    assert first.id == "fake001" and first.likes is not None


def test_csv_multiline_text_is_kept(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text('author,text,likes\na,"line one\nline two",5\n', encoding="utf-8")
    res = load_posts(f)
    assert res.posts[0].text == "line one\nline two"


def test_analytics_export_columns_and_default_author():
    res = load_posts(DATA / "sample_analytics_export.csv", default_author="me")
    assert len(res.posts) == 10
    p = res.posts[0]
    assert p.author == "me" and p.url.startswith("https://example.com/fake-export/")
    assert p.impressions is not None and p.bookmarks is not None


def test_api_v2_json_resolves_author_and_metrics():
    res = load_posts(DATA / "sample_api_v2.json")
    assert len(res.posts) == 8
    p = res.posts[0]
    assert p.author == "fake_api_author"
    assert p.likes is not None and p.bookmarks is not None and p.impressions is not None


def test_skips_rows_without_text_or_metrics(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps([
        {"author": "a", "text": "ok", "likes": 3},
        {"author": "a", "text": "", "likes": 3},
        {"author": "a", "text": "no numbers"},
        "not an object",
    ]), encoding="utf-8")
    res = load_posts(f)
    assert res.rows_read == 4 and len(res.posts) == 1
    assert sorted(why for _, why in res.skipped) == ["no metrics", "no text", "not an object"]


def test_jsonl(tmp_path):
    f = tmp_path / "p.jsonl"
    f.write_text('{"author":"a","text":"x","likes":1}\n{"author":"a","text":"y","likes":2}\n', encoding="utf-8")
    assert len(load_posts(f).posts) == 2


def test_unsupported_extension(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("x")
    with pytest.raises(ValueError):
        load_posts(f)


def test_at_sign_stripped_from_author(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("username,text,likes\n@someone,hi,1\n", encoding="utf-8")
    assert load_posts(f).posts[0].author == "someone"
