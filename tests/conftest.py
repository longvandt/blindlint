"""Helpers that build small PDFs and LaTeX projects for tests."""

from __future__ import annotations

from pathlib import Path

import pytest


def make_pdf(path: Path, pages: list[list[str]], author: str = "", links: list[tuple[int, str]] = ()) -> Path:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=letter)
    c.setAuthor(author)
    c.setTitle("Test paper")
    for i, lines in enumerate(pages, start=1):
        y = 740
        for line in lines:
            c.drawString(72, y, line)
            y -= 14
        for page, uri in links:
            if page == i:
                c.linkURL(uri, (72, 100, 200, 112))
        c.showPage()
    c.save()
    return path


FILLER = [
    "The quick brown fox jumps over the lazy dog while we measure the effect of attention on accuracy.",
] * 40


@pytest.fixture
def pdf(tmp_path):
    counter = {"n": 0}

    def _make(pages, **kw):
        counter["n"] += 1
        return make_pdf(tmp_path / f"paper{counter['n']}.pdf", pages, **kw)

    return _make


@pytest.fixture
def tex(tmp_path):
    def _make(files: dict[str, str]) -> Path:
        root = tmp_path / "proj"
        root.mkdir(exist_ok=True)
        for name, content in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(content)
        return root

    return _make
