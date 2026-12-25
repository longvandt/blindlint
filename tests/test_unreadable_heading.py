"""PDFs whose reference heading cannot be read. LaTeX fonts for Vietnamese often carry no Unicode map, so the heading
"TÀI LIỆU THAM KHẢO" is extracted as "TÀI LI)U THAM KH+O". The names and papers below are made up."""

from __future__ import annotations

import json

import pytest
from test_citations import FakeWeb
from test_pdf_references import BODY, _doc

from blindlint import api
from blindlint.citations.match import Record, compare, given_names_differ, title_printed
from blindlint.citations.refs import _from_text, _join_lines, find_doi, guess_authors, pdf_references
from blindlint.citations.sources import Response, Settings
from blindlint.citations.verify import AUTHORS_PARTIAL, NOT_FOUND, SIMILAR, VERIFIED, lookup, run_lookup
from blindlint.engine import check_document
from blindlint.model import Location
from blindlint.registry import Context
from blindlint.rules.citations import findings_from_results

LIST = [
    [
        "TÀI LI)U THAM KH+O",
        "[1] Jane Doe và John Roe. “A first paper about things”. Trong: Journal of Stuff (2019).",
        "[2] Jane Doe. “A second paper about",
        "other things”. Trong: Journal of Stuff (2020). URL:",
        "82",
    ],
    [
        "TÀI LI&U THAM KHZO",
        "https://example.edu/second.",
        "[3] John Roe. “A third paper about things”. Trong: Journal of Stuff (2021).",
        "83",
    ],
    ["TÀI LI&U THAM KHZO", "[4] John Roe. “A fourth paper about things”. Trong: Journal of Stuff (2022).", "84"],
    ["TÀI LI&U THAM KHZO", "[5] Example. Example Documentation. URL: https://example.edu/docs/.", "85"],
]


def test_list_is_found_by_its_labels():
    pages = [[*BODY, str(n)] for n in range(1, 8)] + LIST + [["ĐỀ CƯƠNG", "A research plan bound after the list.", "86"]]
    refs = pdf_references(_doc(pages))
    assert [r.label for r in refs] == ["[1]", "[2]", "[3]", "[4]", "[5]"]
    assert refs[1].raw.endswith("URL: https://example.edu/second.")  # the running header is not glued in
    assert refs[-1].raw.endswith("https://example.edu/docs/.")  # nor the page after the list
    assert refs[2].location.page == 9


def test_list_before_a_paper_whose_heading_is_readable():
    paper = [
        "References",
        "[1] A. Poe. “An appended paper”. 2018.",
        "[2] B. Poe. “Another one”. 2018.",
        "[3] C. Poe. “Last”. 2018.",
    ]
    refs = pdf_references(_doc([BODY, *LIST, ["Phụ lục"], paper]))
    assert [r.location.where for r in refs] == [f"reference [{n}], list 1" for n in range(1, 6)] + [
        f"reference [{n}], list 2" for n in range(1, 4)
    ]


@pytest.mark.parametrize(
    "lines",
    [
        ["We contribute:", "[1] A new method.", "[2] A new dataset.", "[3] An analysis of both."],
        ["as shown in", "[1] and by later work in 2019,", "[2] which was extended in 2020 by", "[3] and others in 2021."],
    ],
)
def test_numbered_text_is_not_a_list(lines):
    assert pdf_references(_doc([[*BODY, *lines]])) == []


def test_nothing_read_is_a_warning_not_a_clean_result(pdf, tmp_path):
    path = pdf([["Just a page."]])
    found = check_document(path, Context(online=True, citations=Settings(), fetch=FakeWeb()))
    assert [f.severity.value for f in found if f.rule_id == "CITE014"] == ["warning"]
    assert not [f for f in check_document(path, Context()) if f.rule_id == "CITE014"]  # offline: nothing was promised

    # the web page: the browser runs the lookups and folds the findings in
    data = api.run_check(path.read_bytes(), "a.pdf", {})
    step = json.loads(api.citation_session(str(path), "a.pdf").take())
    assert step["done"] and [f["rule"] for f in step["findings"]] == ["CITE014"]
    merged = api.add_citation_findings(data, step["findings"])
    cites = next(c for c in merged["coverage"] if c["module"] == "citations")
    assert cites["status"] == "not-checked" and "No references" in cites["note"]


def test_latex_that_cites_without_a_bibliography(tmp_path):
    ctx = Context(online=True, citations=Settings(), fetch=FakeWeb())
    for body, expected in ((r"See \cite{doe}.", 1), ("No citations.", 0)):
        f = tmp_path / f"m{expected}.tex"
        f.write_text(r"\documentclass{article}\begin{document}" + body + r"\end{document}")
        assert sum(x.rule_id == "CITE014" for x in check_document(f, ctx)) == expected


def test_doi_broken_before_a_word():
    text = _join_lines(
        ["Dec. 2023. DOI: 10.18653/v1/2023.", "findings-emnlp.900. URL: https://aclanthology.org/2023.", "findings-emnlp.900/."]
    )
    assert find_doi(text) == "10.18653/v1/2023.findings-emnlp.900"
    assert "https://aclanthology.org/2023.findings-emnlp.900/" in text
    assert find_doi(_join_lines(["DOI: 10.9999/abc.", "in press"])) == "10.9999/abc"


@pytest.mark.parametrize("others", ["và các cộng sự", "và cộng sự", "và các c2ng s5", "và ctv."])
def test_vietnamese_author_lists(others):
    assert guess_authors(f"Jane Doe {others}. “A title”", "A title") == (["Jane Doe"], True)
    assert guess_authors("Jane Doe, Ann Lee, và John Roe. “A title”", "A title") == (["Jane Doe", "Ann Lee", "John Roe"], False)


RECORD = Record("arXiv", "Sample: A Multimodal Data Challenge for Responsible Things", ["Duc-Anh Le", "Mai Tran"], 2020)


def _ref(author, title):
    return _from_text(f"[1] {author} và các cộng sự. “{title}”. 2020. arXiv: 2012.99999.", Location("t.pdf"), "[1]")


def _check(ref):
    def fetch(req):
        if req.source != "arXiv":
            return Response(404, "")
        authors = "".join(f"<author><name>{a}</name></author>" for a in RECORD.authors)
        entry = f"<entry><id>http://arxiv.org/abs/2012.99999v1</id><title>{RECORD.title}</title><published>2020-12-16T00:00:00Z</published>{authors}</entry>"
        return Response(200, f'<feed xmlns="http://www.w3.org/2005/Atom">{entry}</feed>')

    return run_lookup(lookup(ref, Settings()), fetch)


def test_shared_family_name_with_a_changed_title():
    changed = "Sample: A Multimodal Data Set for Reliable Things"
    wrong = _ref("Quang Minh Le", "Sample: A Multimodal Data Challenge for Reliable Things")
    assert compare(wrong, RECORD).title_ok and _check(wrong).status == AUTHORS_PARTIAL
    assert _check(wrong).detail == "Quang Minh Le"
    assert _check(_ref("Quang Minh Le", RECORD.title)).status == VERIFIED  # the exact title: could be a nickname
    assert _check(_ref("D.-A. Le", "Sample: A Multimodal Data Challenge for Reliable Things")).status == VERIFIED
    assert given_names_differ(_ref("Duc Anh Le", changed), RECORD.authors) == []


def test_title_printed_without_its_first_part():
    # the title was cut out of the reference with its venue, but it is printed word for word
    ref = _from_text(
        "[1] Quang Minh Le. A Multimodal Data Challenge for Responsible Things. arXiv, 2020.", Location("t.pdf"), "[1]"
    )
    assert title_printed(ref, RECORD)
    assert not title_printed(_ref("Quang Minh Le", "Sample: A Multimodal Data Set for Reliable Things"), RECORD)


FIRE = {
    "title": ["“Fire, Fire Everywhere”: A New Benchmark\n  Dataset for Smoke Detection"],
    "author": [{"given": "Jane Ann", "family": "Doe"}],
    "issued": {"date-parts": [[2017]]},
    "DOI": "10.9999/fire",
}


@pytest.mark.parametrize(
    "text, status",
    [
        ("Jane Ann Doe. “FIRE: A Benchmark Dataset for Smoke Detection”. 2017.", SIMILAR),
        ("John Roe. “FIRE: A Benchmark Dataset for Smoke Detection”. 2017.", NOT_FOUND),
        ("Mary Doe. “FIRE: A Benchmark Dataset for Smoke Detection”. 2017.", NOT_FOUND),
        ("Jane Ann Doe. “FIRE: A Benchmark Dataset for Smoke Detection”. 2012.", NOT_FOUND),
        ("Jane Ann Doe. “A Survey of Water Pumps in Industry”. 2017.", NOT_FOUND),
    ],
)
def test_similar_title_by_the_same_authors_is_suggested(text, status):
    def fetch(req):
        items = [FIRE] if req.source == "Crossref" else []
        return Response(200, json.dumps({"message": {"items": items}})) if req.source == "Crossref" else Response(404, "")

    r = run_lookup(lookup(_from_text(f"[1] {text}", Location("t.pdf"), "[1]"), Settings()), fetch)
    assert r.status == status
    first = findings_from_results([r], "t.pdf")[0]
    assert (first.rule_id, first.severity.value) == ("CITE002", "warning")  # still reported either way
    assert ("You may mean ““Fire, Fire Everywhere”: A New Benchmark Dataset" in first.message) == (status == SIMILAR)
