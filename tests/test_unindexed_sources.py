"""Works that no bibliographic database indexes: TREC/TRECVID papers (NIST), Hugging Face models, GitHub
repositories and web pages, found by their own publication list or link."""

from __future__ import annotations

import json

from blindlint.citations.pipeline import page_matches, run_pipeline
from blindlint.citations.refs import _from_text, _join_lines, github_repo, hub_id, pdf_references
from blindlint.citations.sources import Nist, Request, Response, Settings, page_titles
from blindlint.citations.verify import AUTHORS_PARTIAL, DEAD_LINK, NOT_FOUND, VERIFIED, lookup, run_lookup
from blindlint.model import Document, Location

TREC_BROWSER = """<html><body><h4>TREC 2025 Ad-hoc Video Search (AVS) Track Overview</h4>
<div class="highlight"><pre><code>@inproceedings{coordinators-trec2025-avs,
    title = {TREC 2025 Ad-hoc Video Search (AVS) Track Overview},
    author = {George Awad},
    booktitle = {Proceedings of the 34th Text {REtrieval} Conference (TREC 2025)},
    year = {2025},
    url = {https://trec.nist.gov/pubs/trec34/papers/Overview_avs.pdf}
}
</code></pre></div>
<pre><code>@inproceedings{nii-trec2025,
    title = {Exploiting Temporal and Semantic Diversity: A Multi-Stage Retrieval&ndash;Reranking Pipeline for AVS 2025},
    author = {Thuyen Tran Doan and Bao Tran and Shin&#39;ichi Satoh},
    year = {2025}
}
</code></pre></body></html>"""

TRECVID_2023 = """<!DOCTYPE html><html><body>
<b>Paper: </b>TRECVID 2023 - A series of evaluation tracks in video understanding
<a href="./tv23.papers/tv23overview.pdf">(.pdf)</a><br>
G. Awad, K. Curtis, A. Butt, J. Fiscus, A. Godil, Y. Lee, E. Godard -- Information Access Division, NIST, USA<br>
L. Diduch -- Dakota-Consulting, Inc, USA<br>
G. Qu&eacute;not -- Laboratoire d'Informatique de Grenoble, France<br><br>
</body></html>"""


def ref(text: str):
    r = _from_text(text, Location("thesis.pdf"), text.split("]")[0] + "]")
    r.kind = "pdf"
    return r


def nist_web(req: Request) -> Response:
    if "trec-browser/trec34/proceedings" in req.url:
        return Response(200, TREC_BROWSER)
    if "tvpubs/tv.pubs.23.org.html" in req.url:
        return Response(200, TRECVID_2023)
    if "api.crossref.org" in req.url:
        return Response(200, json.dumps({"message": {"items": []}}))
    return Response(404, "")


def test_nist_publication_lists_are_parsed():
    n = Nist(Settings())
    recs = n.parse(Response(200, TREC_BROWSER))
    assert [r.title for r in recs][0] == "TREC 2025 Ad-hoc Video Search (AVS) Track Overview"
    assert recs[1].authors == ["Thuyen Tran Doan", "Bao Tran", "Shin'ichi Satoh"] and "–" in recs[1].title
    n.year = 2023
    (tv,) = n.parse(Response(200, TRECVID_2023))
    assert tv.title.startswith("TRECVID 2023 - A series") and tv.authors[-1] == "G. Quénot" and tv.year == 2023
    assert tv.url == "https://www-nlpir.nist.gov/projects/tvpubs/tv23.papers/tv23overview.pdf"


def test_trec_paper_found_at_nist():
    r = ref("[1] G. Awad, “Trec 2025 ad-hoc video search (avs) track overview,” in Proceedings of TRECVID, 2025.")
    res = run_lookup(lookup(r, Settings(sources=("nist", "crossref"))), nist_web)
    assert res.status == VERIFIED and res.match.record.source == "NIST"


def test_trecvid_author_list_checked_against_nist():
    # the 2023 overview cited with an author of the 2022 one (A. Delgado)
    r = ref(
        "[9] G. Awad, K. Curtis, A. A. Butt, J. Fiscus, A. Godil, Y. Lee, A. Delgado, E. Godard, L. Diduch, et al., "
        "“Trecvid 2023-a series of evaluation tracks in video understanding,” in Proceedings of TRECVID, 2023."
    )
    res = run_lookup(lookup(r, Settings(sources=("nist", "crossref"))), nist_web)
    assert res.status == AUTHORS_PARTIAL and res.detail == "A. Delgado" and not res.weak
    # the TRECVID workshop page sends no CORS headers: the browser does not ask it
    assert Nist(Settings(browser=True)).search(r) is None


def test_page_titles_and_matching():
    body = (
        '<html><head><meta property="og:title" content="YouTube Statistics 2026 - The Numbers You Need to Know">'
        "<title>Models &amp; Pricing | DeepSeek API Docs</title></head><body><h1>2026 YouTube Stats</h1></body></html>"
    )
    titles = page_titles(body)
    assert "Models & Pricing" in titles and "DeepSeek API Docs" in titles and "2026 YouTube Stats" in titles
    assert page_matches("Models & Pricing", ref("[44] DeepSeek, Models and pricing, https://api-docs.deepseek.com/x/, 2026."))
    seo = ref("[5] SEO.AI. “How many videos are on youtube? statistics & facts (2025).” Available: https://seo.ai/blog/x")
    assert page_matches("How Many Videos Are on YouTube? Statistics & Facts (2025)", seo)
    assert not page_matches("SEO.AI Blog", seo)


def test_hub_and_github_ids():
    assert hub_id(ref("[29] OpenAI, Whisper large-v3, Hugging Face Hub model card: openai/whisper-large-v3, 2023.")) == (
        "openai/whisper-large-v3"
    )
    assert hub_id(ref("[39] Meta AI, NLLB, https : / / huggingface . co / facebook/nllb-200-distilled-600M, 2022.")) == (
        "facebook/nllb-200-distilled-600M"
    )
    assert github_repo(ref("[6] S. Mangrulkar, “PEFT,” (2022). Available: https://github.com/huggingface/peft.")) == (
        "huggingface/peft"
    )
    # a model id broken at a line break keeps its hyphen; ordinary words are still joined
    assert _join_lines(["model card: openai/whisper-", "large-v3, 2023."]) == "model card: openai/whisper-large-v3, 2023."
    assert _join_lines(["in the multi-", "modal setting"]) == "in the multimodal setting"


def test_links_checked_after_the_databases():
    refs = [
        ref("[30] HojoAI, Hojo-asr-v1, Hugging Face Hub model card: HojoAI/Hojo-ASR-V1, 2026."),
        ref("[5] SEO.AI. “How many videos are on youtube? statistics & facts (2025).” Available: https://seo.ai/blog/videos"),
        ref("[26] Rask AI. “Ai video translator with lip sync,” 2026. Available: https://www.rask.ai/tools/videotranslator"),
        ref("[7] A. Lee. “A page that moved elsewhere,” 2026. Available: https://lee-lab.net/moved"),
    ]

    def web(req: Request) -> Response:
        if req.url == "https://huggingface.co/api/models/HojoAI/Hojo-ASR-V1":
            return Response(200, "{}")
        if req.url == "https://seo.ai/blog/videos":
            return Response(200, "<html><title>How Many Videos Are on YouTube? Statistics &amp; Facts (2025)</title></html>")
        if req.url == "https://lee-lab.net/moved":
            return Response(200, "<html><title>Welcome</title></html>")
        if "rask.ai" in req.url:
            return Response(404, "")
        if "api.crossref.org" in req.url:
            return Response(200, json.dumps({"message": {"items": []}}))
        return Response(404, "")

    s = Settings(sources=("crossref",), related=False, retractions=False)
    got = {r.ref.label: r for r in run_pipeline(refs, s, web).results}
    assert got["[30]"].status == VERIFIED and got["[30]"].match.record.source == "Hugging Face"
    assert got["[5]"].status == VERIFIED and "titled" in got["[5]"].detail
    assert got["[26]"].status == DEAD_LINK
    assert got["[7]"].status == NOT_FOUND  # a page with another title proves nothing either way
    # the browser cannot read other sites' pages (CORS): only the Hugging Face API, which allows it
    got = {
        r.ref.label: r
        for r in run_pipeline(refs, Settings(sources=("crossref",), browser=True, related=False, retractions=False), web).results
    }
    assert got["[30]"].status == VERIFIED and got["[5]"].status == NOT_FOUND and got["[26]"].status == NOT_FOUND


def test_pdftotext_line_break_hyphen_marker():
    page = "\n".join(
        [
            "References",
            "[1] R. Rei, “COMET: A neural framework for MT evaluation,” in EMNLP, 2020. DOI: 10.18653/v1/2020.emnlp\x02main.213",
            "[2] A. Vaswani, “Attention is all you need,” in Advances in Neural Informa\x02tion Processing Systems, 2017.",
            "[3] Rask AI, “Ai video translator,” 2026. Available: https://www.rask.ai/tools/video\x02translator",
        ]
    )
    refs = pdf_references(Document(path=__import__("pathlib").Path("t.pdf"), kind="pdf", pages=[page]))
    assert refs[0].doi == "10.18653/v1/2020.emnlp-main.213"
    assert "Information Processing" in refs[1].raw
    assert refs[2].raw.endswith("https://www.rask.ai/tools/video-translator")
