"""Splitting the References section of a PDF into entries. The page text below is what pypdf extracts from real arXiv
PDFs (shortened): running headers and footers, appendix headings and reference labels that used to be read as part of
a reference, or as a reference of their own, and then sent to the online checks."""

from __future__ import annotations

from pathlib import Path

from blindlint.citations.refs import pdf_references, running_lines
from blindlint.loaders import load
from blindlint.model import Document

BODY = ["We study a problem.", "Some more text about the method and its results on the benchmark."]


def _doc(pages: list[list[str]]) -> Document:
    return Document(path=Path("paper.pdf"), kind="pdf", pages=["\n".join(p) for p in pages])


def _raws(pages: list[list[str]]) -> list[str]:
    return [r.raw for r in pdf_references(_doc(pages))]


ICLR = "Published as a conference paper at ICLR 2021"  # 2010.11929, also 1409.0473 and 2309.17453


def test_iclr_header_is_not_a_reference():
    pages = [[ICLR, *BODY, str(n)] for n in range(1, 8)]
    pages += [
        [
            ICLR,
            "References",
            "Alexei Baevski and Michael Auli. Adaptive input representations for neural language",
            "modeling. In ICLR, 2019.",
            "Irwan Bello, Barret Zoph, Ashish Vaswani, Jonathon Shlens, and Quoc V. Le. Attention augmented",
            "convolutional networks. In ICCV, 2019.",
            "8",
        ],
        [
            ICLR,
            "Sergey Ioffe and Christian Szegedy. Batch normalization: Accelerating deep network training by",
            "reducing internal covariate shift. 2015.",
            "Diederik P. Kingma and Jimmy Ba. Adam: A method for stochastic optimization. In ICLR, 2015.",
            "9",
        ],
    ]
    raws = _raws(pages)
    assert len(raws) == 4
    assert not any("Published as" in r for r in raws)
    assert raws[2].startswith("Sergey Ioffe and Christian Szegedy. Batch normalization")


def test_journal_headers_alternating_title_and_authors():
    # JMLR (1910.10683): even pages carry the author list, odd pages a short title, both above the first line
    authors, title = (
        "Raffel, Shazeer, Roberts, Lee, Narang, Matena, Zhou, Li and Liu",
        "Exploring the Limits of Transfer Learning",
    )
    pages = [[*BODY, "1"]] + [[authors if n % 2 == 0 else title, *BODY, str(n)] for n in range(2, 10)]
    pages += [
        [
            authors,
            "References",
            "Christian Buck, Kenneth Heafield, and Bas Van Ooyen. N-gram counts and language models",
            "from the common crawl. InLREC, 2014.",
            "10",
        ],
        [
            title,
            "Sergey Edunov, Myle Ott, Michael Auli, and David Grangier. Understanding back-translation",
            "at scale. arXiv preprint arXiv:1808.09381, 2018.",
            "11",
        ],
        [
            authors,
            "Jeffrey Pennington, Richard Socher, and Christopher Manning. GloVe: Global vectors for word",
            "representation. In EMNLP, 2014.",
            "12",
        ],
    ]
    refs = pdf_references(_doc(pages))
    assert [r.raw.split(".")[0] for r in refs] == [
        "Christian Buck, Kenneth Heafield, and Bas Van Ooyen",
        "Sergey Edunov, Myle Ott, Michael Auli, and David Grangier",
        "Jeffrey Pennington, Richard Socher, and Christopher Manning",
    ]
    assert refs[1].author_names[0] == "Sergey Edunov"  # not "Exploring the Limits of Transfer Learning Sergey Edunov"


def test_header_with_page_number():
    # ICML style with the page number on the header line (CLIP 2103.00020, Whisper 2212.04356)
    head = "Learning Transferable Visual Models From Natural Language Supervision"
    pages = [[f"{head} {n}", *BODY] for n in range(1, 6)]
    pages += [
        [
            f"{head} 6",
            "References",
            "Abadi, M., Barham, P., and Chen, J. Tensorflow: A system for large-scale",
            "machine learning. In OSDI, 2016.",
            "Blei, D. M., Ng, A. Y., and Jordan, M. I. Latent dirichlet",
            "allocation. Journal of machine Learning research, 2003.",
        ],
        [
            f"{head} 7",
            "Bolukbasi, T., Chang, K.-W., and Zou, J. Y. Man is to computer programmer as woman",
            "is to homemaker? In NeurIPS, 2016.",
        ],
    ]
    raws = _raws(pages)
    assert len(raws) == 3 and raws[2].startswith("Bolukbasi, T.") and head not in " ".join(raws)


def test_ordinary_repeated_lines_are_kept():
    # a line that happens to repeat at the bottom of a few pages is not a running header
    pages = [[*BODY, "Some closing sentence of the page.", str(n)] for n in range(1, 10)]
    pages += [
        ["References", "Ann Lee and Bo Chen. A first paper on widgets. In ICML, 2019.", "In ICML, 2019."],
        ["Cara Diaz and Dan Evans. A second paper on widgets. In ICML, 2019.", "In ICML, 2019."],
    ]
    running = running_lines(["\n".join(p) for p in pages])
    assert "someclosingsentenceofthepage." in running and "inicml,#." not in running
    assert "In ICML, 2019. In ICML, 2019." in " ".join(_raws(pages))


def test_appendix_heading_ends_the_list():
    last = "Matthew D. Zeiler. ADADELTA: An adaptive learning rate method. arXiv:1212.5701, 2012."
    for heading in (
        "A M ODEL ARCHITECTURE",
        "A D ISCUSSIONS",
        "A. Object Detection Baselines",
        "A. Linear-probe evaluation",
        "A. Evaluation Datasets.",
    ):
        pages = [
            [
                "References",
                "Ann Lee and Bo Chen. A first paper on widgets. In ICML, 2019.",
                last,
                heading,
                "In this section we describe the model, with 12 layers trained for 2019 steps.",
            ]
        ]
        raws = _raws(pages)
        assert raws[-1] == last, heading


def test_alphabetic_labels():
    # [BCV13] (1312.6114), [ADG+16] (2005.14165)
    pages = [
        [
            "References",
            "[ADG+16] Marcin Andrychowicz, Misha Denil, and Sergio Gomez. Learning to learn by gradient descent by",
            "gradient descent. In NeurIPS, 2016.",
            "[BCV13] Yoshua Bengio, Aaron Courville, and Pascal Vincent. Representation learning: A review and new",
            "perspectives. 2013.",
            "[Kin14a] Diederik P. Kingma. Fast gradient-based inference with continuous latent variable models. 2014.",
        ]
    ]
    refs = pdf_references(_doc(pages))
    assert [r.label for r in refs] == ["[ADG+16]", "[BCV13]", "[Kin14a]"]
    assert refs[1].query_text().startswith("Yoshua Bengio")


def test_wrapped_numbers_do_not_switch_to_numbered_list():
    # author-year list where wrapped lines start with "7. IEEE, 2017." and such (CLIP): not a numbered list
    pages = [
        [
            "References",
            "Ann Lee and Bo Chen. A first paper on widgets. In Proceedings of the IEEE Conference, pp. 1–",
            "7. IEEE, 2017.",
            "Cara Diaz and Dan Evans. A second paper on widgets. Journal of Widgets, 3:1–",
            "12. 2018.",
            "Eve Fox and Gil Hart. A third paper on widgets. In Proceedings of ACL, pp. 4–",
            "9. ACL, 2019.",
            "Hal Ito. A fourth paper on widgets. In ICML, 2020.",
        ]
    ]
    raws = _raws(pages)
    assert len(raws) == 4 and raws[1].startswith("Cara Diaz")


def test_numbered_list_still_split():
    pages = [
        [
            "References",
            "1. Ann Lee and Bo Chen. A first paper on widgets. In ICML, 2019.",
            "2. Cara Diaz. A second paper on",
            "widgets. 2018.",
            "3. Eve Fox. A third paper on widgets. 2017.",
        ]
    ]
    assert [r.label for r in pdf_references(_doc(pages))] == ["[1]", "[2]", "[3]"]


def test_real_pdf_with_running_header(pdf):
    # end to end through pypdf: a header on every page of a generated PDF
    head = "Under review as a conference paper at ICLR 2027"
    pages = [[head, *BODY] for _ in range(4)]
    pages.append([head, "References", "Ann Lee and Bo Chen. A first paper on widgets. In ICML, 2019."])
    pages.append([head, "Cara Diaz and Dan Evans. A second paper on widgets. In ICML, 2019."])
    refs = pdf_references(load(pdf(pages)))
    assert [r.raw for r in refs] == [
        "Ann Lee and Bo Chen. A first paper on widgets. In ICML, 2019.",
        "Cara Diaz and Dan Evans. A second paper on widgets. In ICML, 2019.",
    ]
