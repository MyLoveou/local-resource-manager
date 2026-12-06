"""MOBI/AZW3 parsing through the mobi extraction helper."""

from __future__ import annotations

from pathlib import Path

import mobi
import pytest

from app.library.application.novels import parse_novel


def test_parse_azw3_splits_mobi7_html(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    extracted = tmp_path / "extract"
    (extracted / "mobi7").mkdir(parents=True)
    book_html = extracted / "mobi7" / "book.html"
    book_html.write_text(
        "<html><head><title>Example Book</title></head><body>"
        "<h1>Chapter One</h1><p>Hello world.</p>"
        "<h1>Chapter Two</h1><p>Second chapter.</p>"
        "</body></html>",
        encoding="utf-8",
    )
    monkeypatch.setattr(mobi, "extract", lambda _path: (str(extracted), str(book_html)))
    source = tmp_path / "example.azw3"
    source.write_bytes(b"not a real azw3")
    book = parse_novel(source)
    assert book.format == "azw3"
    assert book.title == "Example Book"
    assert [chapter.title for chapter in book.chapters] == ["Chapter One", "Chapter Two"]
    assert "Hello world." in book.chapters[0].content
    assert not extracted.exists()


def test_parse_mobi_without_body_reports_readable_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    extracted = tmp_path / "extract"
    (extracted / "mobi7").mkdir(parents=True)
    book_html = extracted / "mobi7" / "book.html"
    book_html.write_text("<html><body><script>x()</script></body></html>", encoding="utf-8")
    monkeypatch.setattr(mobi, "extract", lambda _path: (str(extracted), str(book_html)))
    source = tmp_path / "example.mobi"
    source.write_bytes(b"not a real mobi")
    with pytest.raises(ValueError, match="没有可读取的正文"):
        parse_novel(source)
