"""Paper, thesis or book: the guess, the override, and what a thesis or book is checked for."""

import json
from pathlib import Path

import pytest
from conftest import FILLER

from blindlint import api, mcp_server
from blindlint.cli import main
from blindlint.config import ConfigError, load_config
from blindlint.doctype import detect, resolve
from blindlint.engine import check_document, skipped_modules
from blindlint.model import Document
from blindlint.registry import Context
from blindlint.text_report import render_markdown

BODY = "\n".join(FILLER[:20])


def pdf_doc(front: list[str], n_pages: int = 80, chapters: int = 0) -> Document:
    pages = list(front) + [BODY] * (n_pages - len(front))
    for i in range(chapters):
        pages[len(front) + i * 5] = f"Chapter {i + 1}\nIntroduction to part {i + 1}\n" + BODY
    return Document(Path("x.pdf"), "pdf", pages=pages)


def test_vietnamese_master_thesis():
    dt = detect(pdf_doc(["ĐẠI HỌC QUỐC GIA\nTRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN\nLUẬN VĂN THẠC SĨ\nKHOA HỌC MÁY TÍNH"]))
    assert dt.kind == "thesis" and dt.references_only and dt.auto
    assert "page 1" in dt.reason


def test_vietnamese_decomposed_accents_still_match():
    import unicodedata

    title = unicodedata.normalize("NFD", "Luận văn thạc sĩ")
    assert detect(pdf_doc(["Trường Đại học", title], n_pages=90)).kind == "thesis"


def test_english_phd_thesis():
    front = ["A thesis submitted in partial fulfilment of the requirements for the degree of Doctor of Philosophy"]
    assert detect(pdf_doc(front)).kind == "thesis"


def test_german_dissertation():
    assert detect(pdf_doc(["Dissertation zur Erlangung des Doktorgrades"])).kind == "thesis"


def test_thesis_without_title_phrase_but_with_front_matter():
    front = [
        "Deep models for retrieval",
        "Declaration of Authorship\nI hereby declare that this work is my own.",
        "Supervisor: Prof. Jane Doe",
        "Contents\n1 Introduction .......... 1\n2 Background .......... 9",
    ]
    assert detect(pdf_doc(front, chapters=4)).kind == "thesis"


def test_short_paper_mentioning_a_thesis_is_a_paper():
    # a paper that cites "this thesis" deep inside, or a 10-page paper with "master's thesis" in a reference
    doc = pdf_doc(["Attention for retrieval\nAnonymous authors\nAbstract"], n_pages=10)
    doc.pages[8] = "References\n[1] J. Doe. Retrieval models. Master's thesis, Example University, 2020."
    assert detect(doc).kind == "paper"


def test_long_technical_report_with_contents_is_a_paper():
    front = ["A large language model\nExample AI\nAbstract", "Contents\n1 Introduction .......... 3\n2 Data .......... 9"]
    dt = detect(pdf_doc(front, n_pages=100, chapters=0))
    assert dt.kind == "paper"


def test_book_with_isbn_and_chapters():
    front = ["Principles of Learning", "Copyright 2024. ISBN 978-3-16-148410-0", "Preface\nThis book grew out of..."]
    dt = detect(pdf_doc(front, n_pages=200, chapters=6))
    assert dt.kind == "book" and dt.references_only


def test_latex_thesis_class(tex):
    root = tex({"main.tex": "\\documentclass[12pt]{uitthesis}\n\\begin{document}\nHello\n\\end{document}\n"})
    from blindlint.loaders import load

    assert detect(load(root)).kind == "thesis"


def test_latex_article_is_a_paper(tex):
    root = tex({"main.tex": "\\documentclass{article}\n\\begin{document}\nHello\n\\end{document}\n"})
    from blindlint.loaders import load

    assert detect(load(root)).kind == "paper"


def test_choice_wins_over_the_guess():
    doc = pdf_doc(["LUẬN VĂN THẠC SĨ"])
    assert resolve(doc, "paper").kind == "paper" and not resolve(doc, "paper").auto
    assert resolve(doc, "auto").kind == "thesis"
    with pytest.raises(ValueError):
        resolve(doc, "poster")


def thesis_pdf(pdf):
    front = [
        [
            "A thesis submitted in partial fulfilment of the requirements",
            "for the degree of Master of Science",
            "Jane Doe, jane@example.edu",
        ],
        ["Acknowledgements", "I thank my supervisor, Prof. John Roe, and Example Grant 123."],
    ]
    return pdf(front + [list(FILLER)] * 40 + [["References", "[1] A. Author. A paper. 2020."]])


def test_thesis_skips_submission_checks(pdf):
    p = thesis_pdf(pdf)
    ctx = Context()
    findings = check_document(p, ctx)
    assert ctx.detected.kind == "thesis"
    assert skipped_modules(ctx) >= {"anonymity", "pages", "numbers", "notation", "self-citation"}
    assert "citations" not in skipped_modules(Context(online=True, detected=ctx.detected))
    assert not [f for f in findings if f.rule_id.startswith("ANON")]
    ctx = Context(doc_type="paper")
    assert [f for f in check_document(p, ctx) if f.rule_id == "ANON002"]


def test_cli_note_override_and_json(pdf, capsys):
    p = thesis_pdf(pdf)
    assert main(["check", str(p)]) == 0
    out = capsys.readouterr().out
    assert "looks like a thesis" in out and "--as paper" in out and "--online" in out
    assert "/100" not in out and "--venue" not in out
    assert main(["check", str(p), "--as", "paper"]) == 0
    assert "ANON002" in capsys.readouterr().out
    main(["check", str(p), "--format", "json"])
    data = json.loads(capsys.readouterr().out)
    assert data["document_types"][str(p)]["kind"] == "thesis"
    assert str(p) not in data.get("readiness", {})


def test_config_document_key(tmp_path):
    (tmp_path / "blindlint.toml").write_text('document = "paper"\n')
    assert load_config(tmp_path / "blindlint.toml").document == "paper"
    (tmp_path / "blindlint.toml").write_text('document = "poster"\n')
    with pytest.raises(ConfigError):
        load_config(tmp_path / "blindlint.toml")


def test_web_api_reports_doc_type_and_override(pdf):
    data = thesis_pdf(pdf).read_bytes()
    out = api.run_check(data, "thesis.pdf", {})
    assert out["doc_type"]["kind"] == "thesis" and out["doc_type"]["references_only"]
    assert not [f for f in out["findings"] if f["rule"].startswith("ANON")]
    out = api.run_check(data, "thesis.pdf", {"doc_type": "paper"})
    assert out["doc_type"]["kind"] == "paper" and not out["doc_type"]["auto"]
    assert [f for f in out["findings"] if f["rule"] == "ANON002"]


def test_markdown_report_for_a_thesis(pdf):
    p = thesis_pdf(pdf)
    ctx = Context()
    from blindlint.score import report_entry

    findings = check_document(p, ctx)
    md = render_markdown([report_entry(str(p), findings, ctx, "pdf", set(), skipped_modules(ctx))])
    assert md.startswith("# Reference check report")
    assert "looks like a thesis" in md and "/100" not in md


def test_mcp_document_option(pdf):
    p = thesis_pdf(pdf)
    props = next(t for t in mcp_server.TOOLS if t["name"] == "check_paper")["inputSchema"]["properties"]
    assert props["document"]["enum"] == ["auto", "paper", "thesis", "book"]
    reply = mcp_server.handle(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "check_paper", "arguments": {"path": str(p)}}}
    )
    text = reply["result"]["content"][0]["text"]
    assert "only its references" in text and "document=paper" in text
