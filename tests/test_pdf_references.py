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


# A Vietnamese master's thesis (pypdf text, shortened): its own list under "TÀI LIỆU THAM KHẢO", an appendix "PHỤ LỤC",
# then a paper it is built on, with its own "REFERENCES", followed by the conference's acceptance letter.
THESIS = [
    ["MỤC LỤC", "TÀI LIỆU THAM KHẢO 86", "PHỤ LỤC 93", "i"],
    ["Chương 1. Giới thiệu", "Nội dung luận văn trích dẫn [1], [2] và [3].", "1"],
    [
        "TÀI LIỆU THAM KHẢO",
        "[1] R. E. Mayer, “The past, present, and future of the cognitive theory of multimedia",
        "learning,” Educational Psychology Review, vol. 36, no. 1, p. 8, 2024. DOI: 10.",
        "1007/s10648-023-09842-1",
        "[2] V. Srivastav et al., Open asr leaderboard: Towards reproducible and transparent multilingual and",
        "long-form speech recognition evaluation, 2025. arXiv: 2510.06961 [cs.CL].",
        "86",
    ],
    [
        "[3] L. T. Nguyen, N. L. Tran, L. Doan, M. Luong, and D. Q. Nguyen, “A high-quality and large-scale dataset",
        "for english-vietnamese speech translation,” in Proceedings of Interspeech 2022, 2022, pp. 1726–1730. DOI: 10 . 21437 /",
        "Interspeech.2022-218",
        "[4] R. Rei, C. Stewart, A. C. Farinha, and A. Lavie, “COMET: A neural framework for MT evaluation,” in EMNLP,",
        "2020, pp. 2685–2702. DOI: 10.18653/v1/2020.emnlp-",
        "main.213",
        "87",
    ],
    [
        "PHỤ LỤC: DANH MỤC CÔNG BỐ KHOA HỌC",
        "[1] T.-L. Bui, H.-T. Dang, N.-T. Nguyen, and X.-N. Cao, “LoRA-Talk: Parameter-efficient talking face",
        "generation,” in Proc. ICMV 2026, 2026, Chấp nhận đăng bài.",
        "93",
    ],
    [
        "LoRA-Talk: Parameter-Efficient Vietnamese Talking Face Generation",
        "1. INTRODUCTION",
        "Audio-driven talking face generation has achieved significant progress.",
        "REFERENCES",
        "[1] W. Zhong, C. Fang, and G. Li, “Identity-Preserving Talking Face Generation With Landmark and Appearance",
        "Priors,” in CVPR (2023). https://doi.org/10.48550/arXiv.2305.08293",
        "[2] E. J. Hu, Y. Shen, and W. Chen, “LoRA: Low-Rank Adaptation of Large Language Models,” in ICLR (2022).",
        "[3] I. Loshchilov and F. Hutter, “Decoupled Weight Decay Regularization,” in ICLR (2017).",
        "https://doi.org/10.48550/arXiv.1711.05101",
        "101",
    ],
    [
        "Budapest, Hungary | October 15-18, 2026",
        "Acceptance Letter",
        "Dear authors, your paper identified above has been accepted for presentation.",
        "Yours sincerely,",
        "102",
    ],
]


def test_vietnamese_thesis_with_appended_paper():
    refs = pdf_references(_doc(THESIS))
    assert [r.label for r in refs] == ["[1]", "[2]", "[3]", "[4]", "[1]", "[2]", "[3]"]
    thesis, paper = refs[:4], refs[4:]
    assert [r.location.where for r in paper] == ["reference [1], list 2", "reference [2], list 2", "reference [3], list 2"]
    assert thesis[0].location.page == 3 and thesis[2].location.page == 4
    # the appendix with the author's own publications is not glued onto the last reference, nor the letter after
    assert "PHỤ LỤC" not in thesis[-1].raw and "Chấp nhận" not in thesis[-1].raw
    assert paper[-1].raw.endswith("arXiv.1711.05101") and "Budapest" not in paper[-1].raw
    # identifiers broken by the PDF line breaks
    assert thesis[0].doi == "10.1007/s10648-023-09842-1"
    assert thesis[2].doi == "10.21437/interspeech.2022-218"
    assert thesis[3].doi == "10.18653/v1/2020.emnlp-main.213"
    # IEEE style without quotes around the title
    assert thesis[1].title.startswith("Open asr leaderboard: Towards reproducible") and thesis[1].arxiv == "2510.06961"


def test_reference_headings_in_other_languages():
    for heading in [
        "Tài liệu tham khảo",
        "TÀI LIỆU THAM KHẢO",
        "DANH MỤC TÀI LIỆU THAM KHẢO",
        "Literaturverzeichnis",
        "Références",
        "Referências bibliográficas",
        "Daftar Pustaka",
        "参考文献",
        "V. REFERENCES",
    ]:
        pages = [
            BODY,
            [
                heading,
                "[1] A. Lee and B. Chen, “A first paper on widgets,” in ICML, 2019.",
                "[2] C. Diaz, “A second paper on widgets,” 2018.",
                "[3] E. Fox, “A third paper,” 2017.",
            ],
        ]
        assert len(pdf_references(_doc(pages))) == 3, heading
    # decomposed accents, as some PDF fonts give them
    import unicodedata

    pages = [
        BODY,
        [
            unicodedata.normalize("NFD", "TÀI LIỆU THAM KHẢO"),
            "[1] A. Lee, “A paper on widgets,” 2019.",
            "[2] B. Chen, “Another paper on widgets,” 2018.",
            "[3] C. Diaz, “A third paper,” 2017.",
        ],
    ]
    assert len(pdf_references(_doc(pages))) == 3


def test_table_of_contents_entry_is_not_the_heading():
    pages = [["MỤC LỤC", "TÀI LIỆU THAM KHẢO 86", "Bibliography 12"], BODY]
    assert pdf_references(_doc(pages)) == []


def test_header_missed_at_top_of_page_does_not_end_the_list():
    # a short paper: a page header that appears on too few pages to be taken for a running header
    pages = [
        BODY,
        ["REFERENCES", "[1] A. Lee, “A first paper on widgets,” in ICML, 2019.", "[2] B. Chen, “A second paper,” 2018."],
        [
            "SIGNAL PROCESSING LETTERS, VOL. 1",
            "[3] C. Diaz, “A third paper on widgets,” 2017.",
            "[4] D. Fox, “A fourth,” 2016.",
        ],
    ]
    refs = pdf_references(_doc(pages))
    assert [r.label for r in refs] == ["[1]", "[2]", "[3]", "[4]"]
    assert "SIGNAL" not in refs[1].raw


def test_author_names_mended_after_pdf_extraction():
    from blindlint.citations.refs import _from_text
    from blindlint.model import Location

    cases = {
        # a space after a kerned capital, as pypdf extracts "Yao" and "Yooyoung" set in Times
        "[14] Satya Krishna Gorti, Lewei Y ao, and Guangwei Yu. X-pool: Cross-modal language-video attention for "
        "text-video retrieval. In CVPR, 2022.": (["Satya Krishna Gorti", "Lewei Yao", "Guangwei Yu"], False),
        # a space before an accented letter
        "[20] J. A. Portillo-Quintero and H. Terashima-Mar ín, “A straightforward framework for video retrieval using "
        "clip,” in MCPR, 2021.": (["J. A. Portillo-Quintero", "H. Terashima-Marín"], False),
        # IEEE "et al." with the space lost
        "[22] B. Zhu, B. Lin, J. Zhang, Z. Liet al., “Languagebind: Extending video-language pretraining,” in ICLR, 2024.": (
            ["B. Zhu", "B. Lin", "J. Zhang", "Z. Li"],
            True,
        ),
    }
    for text, (names, et_al) in cases.items():
        r = _from_text(text, Location("x.pdf"), "x")
        assert (r.author_names, r.et_al) == (names, et_al), text
