"""Build examples/sample-thesis.pdf, a made-up 48-page master's thesis with one invented reference.

    pip install reportlab
    python examples/make_demo_thesis.py
    blindlint check examples/sample-thesis.pdf --online

blindlint sees from the title page that this is a thesis and checks only its references. The author, university
and supervisor are fictional; the references are real papers except [5], which does not exist.
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).with_name("sample-thesis.pdf")
FILLER = "Long documents are hard to search, so we study how sparse attention can retrieve passages across chapters."
REFERENCES = [
    "[1] A. Vaswani, N. Shazeer, N. Parmar, J. Uszkoreit, L. Jones, A. N. Gomez, L. Kaiser, and I. Polosukhin.",
    "Attention is all you need. In Advances in Neural Information Processing Systems, 2017.",
    "[2] K. He, X. Zhang, S. Ren, and J. Sun. Deep residual learning for image recognition. In Proceedings of the",
    "IEEE Conference on Computer Vision and Pattern Recognition (CVPR), pages 770-778, 2016.",
    "[3] J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova. BERT: Pre-training of deep bidirectional transformers for",
    "language understanding. In Proceedings of NAACL-HLT, pages 4171-4186, 2019.",
    "[4] D. P. Kingma and J. Ba. Adam: A method for stochastic optimization. In International Conference on",
    "Learning Representations (ICLR), 2015.",
    "[5] M. Albright and K. Osei. Recursive sparse retrieval for chapter-length documents. In Proceedings of the",
    "Annual Meeting of the Association for Computational Linguistics, 2023.",
    "[6] I. Beltagy, M. E. Peters, and A. Cohan. Longformer: The long-document transformer. arXiv preprint",
    "arXiv:2004.05150, 2020.",
]


def main() -> None:
    c = canvas.Canvas(str(OUT), pagesize=A4)
    c.setAuthor("Jane Doe")
    c.setTitle("Sparse Retrieval for Long Documents")

    def page(lines, size=11):
        c.setFont("Helvetica", size)
        y = 780
        for line in lines:
            c.drawString(64, y, line)
            y -= size + 4
        c.showPage()

    page(
        [
            "EXAMPLE STATE UNIVERSITY",
            "Faculty of Computer Science",
            "",
            "Sparse Retrieval for Long Documents",
            "",
            "Jane Doe",
            "",
            "A thesis submitted in partial fulfilment of the requirements",
            "for the degree of Master of Science in Computer Science",
            "",
            "Supervisor: Prof. John Roe",
            "2026",
        ],
        size=14,
    )
    page(["Declaration", "I hereby declare that this thesis is my own work.", "Jane Doe"])
    page(["Acknowledgements", "I thank my supervisor, Prof. John Roe, for his guidance."])
    page(
        [
            "Contents",
            "1 Introduction .......... 5",
            "2 Background .......... 12",
            "3 Method .......... 24",
            "4 Experiments .......... 33",
            "5 Conclusion .......... 44",
            "References .......... 47",
        ]
    )
    chapters = {5: "Introduction", 12: "Background", 24: "Method", 33: "Experiments", 44: "Conclusion"}
    n = 1
    for p in range(5, 47):
        head = [f"Chapter {n}", chapters[p]] if p in chapters else []
        n += p in chapters
        page(head + [FILLER] * (44 - len(head)))
    page(["References", *REFERENCES])
    c.save()


if __name__ == "__main__":
    main()
