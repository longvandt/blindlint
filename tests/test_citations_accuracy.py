"""The finer reference checks: invented co-authors, short author lists, titles and venues that do not match, future
years, versioned arXiv DOIs, plain-text reference lists and dblp through SPARQL. All HTTP is faked."""

from __future__ import annotations

import datetime
import json

from blindlint.citations.bibtex import parse_bibtex
from blindlint.citations.match import Record, compare
from blindlint.citations.refs import _from_text, clean_doi, from_bib_entry, guess_authors, references_for
from blindlint.citations.sources import Dblp, Request, Response, Settings
from blindlint.citations.venue_names import PREPRINT, venue_key
from blindlint.citations.verify import (
    AUTHORS_PARTIAL,
    AUTHORS_SHORT,
    FUTURE,
    PREPRINT_ONLY,
    TITLE,
    VENUE,
    VERIFIED,
    lookup,
    run_lookup,
)
from blindlint.loaders import load
from blindlint.model import Location
from blindlint.rules.citations import findings_from_results

MMLU_AUTHORS = ["Dan Hendrycks", "Collin Burns", "Steven Basart", "Andy Zou", "Mantas Mazeika", "Dawn Song", "Jacob Steinhardt"]
MMLU = "Measuring Massive Multitask Language Understanding"


def sparql(rows):
    """A dblp SPARQL answer: rows of (title, year, venue, authors)."""
    bindings = []
    for i, (title, year, venue, authors) in enumerate(rows):
        bindings.append({
            "pub": {"value": f"https://dblp.org/rec/x/{i}"},
            "title": {"value": title + "."},
            "year": {"value": str(year)},
            "venue": {"value": venue},
            "names": {"value": "|".join(authors)},
        })  # fmt: skip
    return json.dumps({"results": {"bindings": bindings}})


class Web:
    """Crossref knows nothing; dblp answers with the given rows; everything else is empty."""

    def __init__(self, rows):
        self.rows = rows

    def __call__(self, req: Request) -> Response:
        if "sparql.dblp.org" in req.url:
            return Response(200, sparql(self.rows))
        if "api.crossref.org" in req.url:
            return Response(200, json.dumps({"message": {"items": []}}))
        if "semanticscholar" in req.url:
            return Response(404, "{}")
        if "openalex" in req.url:
            return Response(200, json.dumps({"results": []}))
        if "arxiv.org" in req.url:
            return Response(200, '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>')
        return Response(404, "")


def bib(text):
    return from_bib_entry(parse_bibtex(text)[0], "refs.bib")


def check(ref, rows):
    return run_lookup(lookup(ref, Settings(retractions=False, related=False)), Web(rows))


MMLU_ROWS = [(MMLU, 2021, "ICLR", MMLU_AUTHORS), (MMLU, 2020, "CoRR", MMLU_AUTHORS)]


def test_correct_entry_is_verified():
    ref = bib(
        f"@inproceedings{{a, title={{{MMLU}}}, author={{Dan Hendrycks and Collin Burns and others}}, year={{2021}}, booktitle={{ICLR}}}}"
    )
    assert check(ref, MMLU_ROWS).status == VERIFIED


def test_invented_coauthors_are_named():
    ref = _from_text(
        f"Dan Hendrycks, Collin Burns, Steven Basart, Andy Critch, Jerry Li, Dawn Ippolito, et al. {MMLU}. In ICLR, 2021.",
        Location("refs.txt"),
        "[1]",
    )
    r = check(ref, MMLU_ROWS)
    assert r.status == AUTHORS_PARTIAL
    assert "Andy Critch" in r.detail and "Jerry Li" in r.detail and "Dawn Ippolito" in r.detail
    assert "Steven Basart" not in r.detail
    [f] = findings_from_results([r], "refs.txt")[:1]
    assert f.rule_id == "CITE003" and "are not among its authors" in f.message


def test_author_listed_by_another_version_is_not_reported():
    rows = [(MMLU, 2021, "ICLR", MMLU_AUTHORS[:3]), (MMLU, 2020, "CoRR", MMLU_AUTHORS)]
    ref = bib(f"@article{{a, title={{{MMLU}}}, author={{Hendrycks, Dan and Zou, Andy and others}}, year={{2021}}}}")
    assert check(ref, rows).status == VERIFIED


def test_one_author_left_out():
    ref = bib(f"@article{{a, title={{{MMLU}}}, author={{{' and '.join(MMLU_AUTHORS[:6])}}}, year={{2021}}}}")
    r = check(ref, MMLU_ROWS)
    assert r.status == AUTHORS_SHORT and r.detail == "6 of 7"


def test_short_author_list_without_et_al():
    ref = bib(
        f"@inproceedings{{a, title={{{MMLU}}}, author={{Dan Hendrycks and Collin Burns}}, year={{2021}}, booktitle={{ICLR}}}}"
    )
    r = check(ref, MMLU_ROWS)
    assert r.status == AUTHORS_SHORT and r.detail == "2 of 7"


def test_near_miss_title():
    ref = bib(
        "@inproceedings{a, title={Measuring Massive Multitask Language Understanding Benchmarks}, author={Dan Hendrycks and others}, year={2021}, booktitle={ICLR}}"
    )
    assert check(ref, MMLU_ROWS).status == TITLE


def test_subtitle_left_out_is_fine():
    rows = [
        (
            "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
            2019,
            "NAACL-HLT (1)",
            ["Jacob Devlin", "Ming-Wei Chang"],
        )
    ]
    ref = bib(
        "@inproceedings{a, title={Pre-training of Deep Bidirectional Transformers for Language Understanding}, author={Devlin, Jacob and Chang, Ming-Wei}, year={2019}, booktitle={NAACL}}"
    )
    assert check(ref, rows).status == VERIFIED


def test_wrong_venue():
    ref = bib(f"@inproceedings{{a, title={{{MMLU}}}, author={{Dan Hendrycks and others}}, year={{2021}}, booktitle={{ICML}}}}")
    r = check(ref, MMLU_ROWS)
    assert r.status == VENUE and "ICLR" in r.detail


def test_preprint_cited_as_published():
    rows = [("Rewrite Caption Semantics for Segmentation", 2023, "CoRR", ["Yun Xing", "Jian Kang"])]
    ref = bib(
        "@inproceedings{a, title={Rewrite Caption Semantics for Segmentation}, author={Yun Xing and Jian Kang}, year={2023}, booktitle={CVPR}}"
    )
    assert check(ref, rows).status == PREPRINT_ONLY


def test_future_year():
    year = datetime.date.today().year + 3
    ref = bib(f"@inproceedings{{a, title={{{MMLU}}}, author={{Dan Hendrycks}}, year={{{year}}}, booktitle={{ICLR}}}}")
    r = check(ref, MMLU_ROWS)
    assert r.status == FUTURE
    assert findings_from_results([r], "x")[0].severity.value == "error"


def test_versioned_arxiv_doi_is_cleaned():
    assert clean_doi("10.48550/arXiv.2602.12204v1") == "10.48550/arxiv.2602.12204"
    assert clean_doi("https://doi.org/10.1162/tacl\\_a_00276.") == "10.1162/tacl_a_00276"
    ref = bib("@article{a, title={T}, doi={10.48550/arXiv.2602.12204v2}}")
    assert ref.doi == "10.48550/arxiv.2602.12204"


def test_short_record_title_does_not_match_inside_a_longer_one():
    ref = _from_text(
        "W L Chan and R O Shelton. Can machine learning improve delta hedging? Journal of Derivatives, 9(1):39-56, 2001.",
        Location("x"),
        "[1]",
    )
    m = compare(ref, Record("Crossref", "Delta Hedging", ["A Person"], 2019))
    assert not m.title_ok


def test_guess_authors_formats():
    names, et_al = guess_authors(
        "Uher, R., Goodman, R., Dolan, R.J.: Cognitive predictors of response. Psychol Med 2012",
        "Cognitive predictors of response",
    )
    assert names == ["Uher", "Goodman", "Dolan"] and not et_al
    names, et_al = guess_authors("A. Smith, B. Jones, et al. Some title here. 2020", "Some title here")
    assert names == ["A. Smith", "B. Jones"] and et_al


def test_venue_keys():
    assert venue_key("Advances in Neural Information Processing Systems 36") == "neurips"
    assert venue_key("NIPS") == "neurips"
    assert venue_key("ICLR (Poster)") == "iclr"
    assert venue_key("Findings of the Association for Computational Linguistics: EMNLP 2023") == "findings-acl"
    assert venue_key("EMNLP (Findings)") == "findings-acl"
    assert venue_key("CoRR") == PREPRINT
    assert venue_key("https://www.example.com") is None
    assert venue_key("Symposium on Neural Scaling Laws") is None


def test_dblp_uses_sparql_and_reads_rows():
    ref = bib(f"@article{{a, title={{{MMLU}}}, author={{Dan Hendrycks}}}}")
    d = Dblp(Settings())
    req = d.search(ref)
    assert req.url.startswith("https://sparql.dblp.org/sparql?")
    recs = d.parse(Response(200, sparql([(MMLU, 2021, "ICLR", ["Dan Hendrycks", "Jian Sun 0001"])])))
    assert recs[0].title == MMLU and recs[0].venue == "ICLR" and recs[0].authors[1] == "Jian Sun"


def test_plain_text_reference_list(tmp_path):
    p = tmp_path / "refs.txt"
    p.write_text(
        "[1] A. Vaswani et al. Attention is all you need. NeurIPS 2017.\n[2] J. Devlin, M. Chang. BERT: pre-training. NAACL 2019.\n"
    )
    refs = references_for(load(p))
    assert [r.label for r in refs] == ["[1]", "[2]"]
    assert refs[0].title == "Attention is all you need" and refs[0].et_al


def test_placeholders_are_reported_without_a_lookup():
    from blindlint.citations.verify import BAD_ID

    for text in (
        "A. Author. Some paper title here. arXiv preprint arXiv:2401.xxxxx, 2024.",
        "B. Author. Another title. Blog post, https://example.com/post, 2023.",
    ):
        ref = _from_text(text, Location("x"), "[1]")
        r = check(ref, [])
        assert r.status == BAD_ID and "placeholder" in r.detail
    ref = bib("@misc{a, title={Real title}, author={A B}, url={https://github.com/real/repo}}")
    from blindlint.citations.refs import placeholder

    assert placeholder(ref) is None


def test_bibtex_eprint_placeholder_is_reported():
    from blindlint.citations.refs import placeholder, should_check
    from blindlint.citations.verify import BAD_ID

    for eprint in ("2305.XXXX", "2401.xxxxx", "2403.1XXXX"):
        ref = bib(
            f"@misc{{a, title={{Some title}}, author={{Lou, Nuo and others}}, year={{2023}}, eprint={{{eprint}}}, archivePrefix={{arXiv}}}}"
        )
        assert should_check(ref)
        r = check(ref, [])
        assert r.status == BAD_ID and "placeholder" in r.detail
    real = bib("@misc{a, title={T}, author={A B}, eprint={2305.12345}, archivePrefix={arXiv}}")
    assert placeholder(real) is None


def test_dead_link_for_a_page_no_database_knows():
    from blindlint.citations.pipeline import run_pipeline

    refs = [
        bib(
            "@misc{gone, title={A blog post nobody indexed}, author={A B}, year={2023}, url={https://blog.example-lab.org/gone}}"
        ),
        bib("@misc{live, title={PyTorch}, url={https://pytorch.org}}"),
    ]

    def web(req):
        if req.url.startswith("https://blog.example-lab.org"):
            return Response(404, "<!doctype html>not found")
        if req.url.startswith("https://pytorch.org"):
            return Response(200, "<!doctype html>ok")
        return Web([])(req)

    rep = run_pipeline(refs, Settings(retractions=False, related=False), web)
    by = {r.ref.label: r.status for r in rep.results}
    assert by["gone"] == "dead_link" and by["live"] == "skipped"


def test_venue_name_that_matches_nothing():
    ref = bib(
        f"@inproceedings{{a, title={{{MMLU}}}, author={{Dan Hendrycks and others}}, year={{2021}}, booktitle={{Pacific Rim Symposium on Neural Information Systems}}}}"
    )
    assert check(ref, MMLU_ROWS).status == VENUE
    ref = bib(
        f"@inproceedings{{a, title={{{MMLU}}}, author={{Dan Hendrycks and others}}, year={{2021}}, booktitle={{Ninth International Conference on Learning Representations}}}}"
    )
    assert check(ref, MMLU_ROWS).status == VERIFIED


def test_fixes_from_reading_real_bibliographies():
    from blindlint.citations.bibtex import latex_to_text
    from blindlint.citations.match import authors_not_on, name_tokens, norm

    # eprint written as a URL with a version
    ref = bib(
        "@inproceedings{k, title={Auto-Encoding Variational Bayes}, eprint={http://arxiv.org/abs/1312.6114v10}, archivePrefix={arXiv}}"
    )
    assert ref.arxiv == "1312.6114"
    # accents on a dotless i, Greek letters, HTML in registry titles
    assert latex_to_text(r"D{\'\i}az-Rodr{\'\i}guez") == "Díaz-Rodríguez"
    assert latex_to_text(r"in $\beta$-VAE") == "in beta-VAE"
    assert norm("The <i>n</i>th Power of a β-VAE, Garcıa") == "the nth power of a beta vae garcia"
    # German transliteration
    ref = bib("@article{a, title={T}, author={Raetsch, Gunnar}}")
    assert authors_not_on(ref, name_tokens(["Gunnar Rätsch"])) == []
    # a title with the year pasted at the end
    assert bib("@article{a, title={Neural Codec Language Models, 2023}}").title == "Neural Codec Language Models"


def test_arxiv_year_range_and_weak_evidence():
    rec = Record("arXiv", "The Unbalanced Gromov Wasserstein Distance", ["Thibault Séjourné"], 2020, year_last=2023)
    ref = bib("@misc{a, title={The Unbalanced Gromov Wasserstein Distance}, author={Séjourné, Thibault}, year={2023}}")
    assert compare(ref, rec).year_ok
    old = bib("@article{k, title={On the translocation of masses}, author={Kantorovich, L.}, year={1942}}")
    r = check(old, [])
    assert r.status == "not_found" and r.weak
    assert findings_from_results([r], "x")[0].severity.value == "info"
