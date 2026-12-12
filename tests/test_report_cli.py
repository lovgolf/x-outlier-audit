from pathlib import Path

from x_outlier_audit.analyze import analyze
from x_outlier_audit.cli import main
from x_outlier_audit.loader import load_posts
from x_outlier_audit.report import render

DATA = Path(__file__).resolve().parent.parent / "data"


def test_report_has_exact_counts():
    load = load_posts(DATA / "sample_posts.csv")
    md = render(load, analyze(load.posts), source="x.csv")
    assert "- Rows read: 26" in md
    assert "- Rows skipped: 0" in md
    assert "- Authors: 3 (2 with a baseline, 1 with too few posts)" in md
    assert "- Posts checked against a baseline: 22" in md
    assert "- Outliers: 2" in md
    assert "fake_author_three | 4 | too few posts" in md
    assert "Not financial advice" in md


def test_quiet_output_when_nothing_clears_the_bar():
    load = load_posts(DATA / "sample_posts.csv")
    md = render(load, analyze(load.posts, min_multiple=1000))
    assert "Quiet: none of the 22 checked posts" in md
    assert "- Outliers: 0" in md


def test_pipe_in_text_does_not_break_table(tmp_path):
    f = tmp_path / "p.csv"
    rows = ["author,text,likes"] + ["a,plain,10"] * 5 + ['a,"left | right",500']
    f.write_text("\n".join(rows) + "\n", encoding="utf-8")
    load = load_posts(f)
    md = render(load, analyze(load.posts))
    assert "left \\| right" in md


def test_cli_prints_report(capsys):
    assert main([str(DATA / "sample_posts.csv")]) == 0
    assert "# X outlier audit" in capsys.readouterr().out


def test_cli_writes_file(tmp_path, capsys):
    out = tmp_path / "r.md"
    assert main([str(DATA / "sample_posts.csv"), "-o", str(out), "--top", "1"]) == 0
    assert "wrote" in capsys.readouterr().out
    assert out.read_text().count("fake_author_") >= 1


def test_cli_analytics_export_with_author(capsys):
    assert main([str(DATA / "sample_analytics_export.csv"), "--author", "me", "--min-posts", "5"]) == 0
    out = capsys.readouterr().out
    assert "| me | 10 |" in out


def test_cli_json(capsys):
    import json

    assert main([str(DATA / "sample_posts.csv"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["posts_checked"] == 22 and len(data["outliers"]) == 2


def test_cli_errors(tmp_path, capsys):
    assert main([str(tmp_path / "missing.csv")]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert main([str(bad)]) == 2
    empty = tmp_path / "e.csv"
    empty.write_text("text,likes\n", encoding="utf-8")
    assert main([str(empty)]) == 2


def test_no_network_imports():
    import x_outlier_audit, pathlib

    src = "".join(p.read_text() for p in pathlib.Path(x_outlier_audit.__file__).parent.glob("*.py"))
    for banned in ("urllib", "requests", "socket", "http.client"):
        assert banned not in src
