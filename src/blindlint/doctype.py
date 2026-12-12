"""Is the document a paper for review, a thesis or a book?

A thesis or a book is not submitted to double-blind review and has no venue page limit, so for those only the
references are checked. The guess reads the front matter (title page, declaration, acknowledgements, table of
contents) for the words a thesis or book puts there, in English and the other languages theses are written in, and
counts chapter headings. A long paper with a table of contents (a technical report) is still a paper: words such as
"thesis" or "ISBN" on the title page decide, not length. The person can always say otherwise (``--as paper``, or
one click in the web page).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .model import Document

KINDS = ("auto", "paper", "thesis", "book")
REFERENCES_ONLY = ("thesis", "book")

# What a thesis says about itself on its title page
_THESIS = re.compile(
    r"\b(?:doctoral|ph\.?\s?d\.?|master'?s?|bachelor'?s?|diploma|undergraduate|honou?rs|senior|graduation)\s+"
    r"(?:thesis|dissertation)\b"
    r"|\b(?:thesis|dissertation)\s+(?:submitted|presented)\b|\ba\s+(?:thesis|dissertation)\s+(?:submitted|presented)\b"
    r"|\bsubmitted\s+in\s+(?:partial\s+)?fulfil?ll?ment\b|\bin\s+partial\s+fulfil?ll?ment\s+of\b"
    r"|\bfor\s+the\s+degree\s+of\b|\bdoctor\s+of\s+philosophy\b|\bachieving\s+a\s+doctoral\s+degree\b"
    r"|\bthis\s+(?:thesis|dissertation)\b"
    # Vietnamese
    r"|lu[aậ]n\s+v[aă]n|lu[aậ]n\s+[aá]n|kh[oó]a\s+lu[aậ]n|đồ\s+án\s+tốt\s+nghiệp"
    # Spanish, Catalan, Portuguese, Italian
    r"|\btesis\s+doctoral\b|\btesi\s+doctoral\b|\btesi\s+di\s+(?:laurea|dottorato)\b|\btese\s+de\s+(?:doutorado|doutoramento|mestrado)\b"
    r"|\bdisserta[cç][aã]o\s+de\s+mestrado\b|\btrabajo\s+(?:de\s+)?fin\s+de\s+(?:grado|m[aá]ster)\b|\bpara\s+optar\s+al\s+grado\b"
    # French
    r"|\bth[eè]se\s+(?:de\s+doctorat|pr[eé]sent[eé]e|pour\s+obtenir)\b|\bm[eé]moire\s+de\s+(?:master|fin\s+d)|\bgrade\s+de\s+docteur\b"
    # German, Dutch
    r"|\bdissertation\s+zur\s+erlangung\b|\binaugural-?dissertation\b|\b(?:doktor|master|bachelor|diplom)arbeit\b|\bproefschrift\b"
    # Indonesian and Malay, Turkish, Russian, Chinese
    r"|\bskripsi\b|\b(?:yüksek\s+lisans|doktora)\s+tezi\b|диссертаци|на\s+соискание\s+уч[её]ной\s+степени"
    r"|学位论文|毕业论文|學位論文",
    re.IGNORECASE,
)
_THESIS_LINE = re.compile(r"^\s*(?:THESIS|DISSERTATION|TESIS|TESI|THÈSE|LUẬN VĂN|LUẬN ÁN)\s*$", re.MULTILINE)
_SUPERVISOR = re.compile(
    r"\b(?:supervisors?|advisors?|advisers?|promotors?|co-?supervisor|directores?\s+de\s+tes[ie]s?|directores?:|director:"
    r"|betreuer(?:in)?|gutachter(?:in)?|directeur\s+de\s+th[eè]se)\b|gi[aả]ng\s+vi[eê]n\s+h[uư][oớ]ng\s+d[aẫ]n"
    r"|ng[uư][oờ][iì]\s+h[uư][oớ]ng\s+d[aẫ]n|c[aá]n\s+b[oộ]\s+h[uư][oớ]ng\s+d[aẫ]n|指导教师|导师",
    re.IGNORECASE,
)
_DECLARATION = re.compile(
    r"\bI\s+hereby\s+declare\b|\bdeclaration\s+of\s+authorship\b|\bstatement\s+of\s+originality\b|l[oờ]i\s+cam\s+đoan"
    r"|eidesstattliche|\bdeclaraci[oó]n\b|\bd[eé]claration\s+sur\s+l'honneur\b",
    re.IGNORECASE,
)
_THANKS = re.compile(
    r"^\s*(?:acknowledge?ments?|l[oờ]i\s+c[aả]m\s+[oơ]n|agradecimientos|agraïments|agradecimentos|danksagung|remerciements"
    r"|ringraziamenti|dankwoord|致谢|謝辞)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_TOC = re.compile(
    r"^\s*(?:table\s+of\s+contents|contents|m[uụ]c\s+l[uụ]c|[ií]ndice(?:\s+general)?|inhaltsverzeichnis|sommaire"
    r"|table\s+des\s+mati[eè]res|daftar\s+isi|inhoudsopgave|indice|sumário|目录|目次|содержание)\b",
    re.IGNORECASE | re.MULTILINE,
)
_CHAPTER = re.compile(
    r"^\s*(?:chapter|ch[uư][oơ]ng|cap[ií]tulo|kapitel|chapitre|capitolo|bab|hoofdstuk|rozdział|глава)\s+(\d{1,2}|[IVX]{1,5})\b"
    r"|^\s*第\s*([一二三四五六七八九十\d]{1,3})\s*章",
    re.IGNORECASE | re.MULTILINE,
)
_ISBN = re.compile(r"\bISBN(?:-1[03])?:?\s*(?:97[89][\s\-]?)?\d", re.IGNORECASE)
_PREFACE = re.compile(
    r"^\s*(?:preface|foreword|l[oờ]i\s+n[oó]i\s+đ[aầ]u|vorwort|pr[eé]face|pr[oó]logo|prefazione)\s*$", re.I | re.M
)
_TEX_CLASS = re.compile(r"\\documentclass\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")


@dataclass
class DocType:
    kind: str  # "paper", "thesis" or "book"
    reason: str  # what the guess rests on, for the person to read: 'found “Luận văn thạc sĩ” on page 1'
    auto: bool = True  # guessed, not chosen by the person

    @property
    def references_only(self) -> bool:
        return self.kind in REFERENCES_ONLY

    def to_dict(self) -> dict:
        return {"kind": self.kind, "reason": self.reason, "auto": self.auto, "references_only": self.references_only}


def _quote(m: re.Match) -> str:
    return "“" + " ".join(m.group(0).split())[:60] + "”"


def detect(doc: Document) -> DocType:
    if doc.kind == "pdf":
        pages = [unicodedata.normalize("NFC", p) for p in doc.pages]
        return _detect_pages(pages, len(pages))
    if doc.kind == "tex":
        return _detect_tex(doc)
    return DocType("paper", "a reference list or BibTeX file")


def _detect_pages(pages: list[str], n_pages: int, page_word: str = "page") -> DocType:
    front = pages[:8]
    strong = None
    for i, text in enumerate(pages[:5], start=1):
        m = _THESIS.search(text) or _THESIS_LINE.search(text)
        if m:
            strong = (i, m)
            break
    chapters = {m.group(1) or m.group(2) for p in pages for m in _CHAPTER.finditer(p)}
    signals = []
    if any(_SUPERVISOR.search(p) for p in front):
        signals.append("a supervisor")
    if any(_DECLARATION.search(p) for p in front):
        signals.append("a declaration")
    if n_pages >= 40 and any(_THANKS.search(p) for p in front):
        signals.append("acknowledgements before the text")
    if any(_TOC.search(p) for p in pages[:10]):
        signals.append("a table of contents")
    if len(chapters) >= 3:
        signals.append(f"{len(chapters)} chapters")
    if strong and (n_pages >= 40 or signals):
        i, m = strong
        return DocType("thesis", f"found {_quote(m)} on {page_word} {i}")
    if n_pages >= 60 and len(signals) >= 3 and ("a supervisor" in signals or "a declaration" in signals):
        return DocType("thesis", f"{n_pages} pages with " + ", ".join(signals))
    if n_pages >= 60 and len(chapters) >= 3:
        for i, text in enumerate(pages[:15], start=1):
            m = _ISBN.search(text) if i <= 8 else None
            m = m or _PREFACE.search(text)
            if m:
                return DocType("book", f"found {_quote(m)} on {page_word} {i}, and {len(chapters)} chapters")
    return DocType("paper", "no thesis or book front matter found")


def _detect_tex(doc: Document) -> DocType:
    srcs = doc.tex_files
    main = next((s for s in srcs.values() if "\\documentclass" in s), "")
    cls = _TEX_CLASS.search(main)
    if cls and re.search(r"thesis|dissertation|th[eè]se|tesis|luanvan|luan-?an|diplom", cls.group(1), re.I):
        return DocType("thesis", f"the document class is “{cls.group(1).strip()}”")
    every = "\n".join(srcs.values())
    n_chapters = len(re.findall(r"\\chapter\*?\s*(?:\[[^\]]*\])?\s*\{", every))
    m = _THESIS.search(main[:20000]) or _THESIS.search(every[:40000])
    if m and (n_chapters >= 2 or _SUPERVISOR.search(every[:40000]) or _DECLARATION.search(every[:40000])):
        return DocType("thesis", f"found {_quote(m)} in the source")
    if cls and re.search(r"\bbook\b|memoir", cls.group(1)) and n_chapters >= 3:
        return DocType("book", f"the document class is “{cls.group(1).strip()}” with {n_chapters} chapters")
    return DocType("paper", "no thesis or book front matter found")


def resolve(doc: Document, chosen: str | None) -> DocType:
    """The person's choice ("paper", "thesis", "book") if they made one, else the guess."""
    if chosen and chosen != "auto":
        if chosen not in KINDS:
            raise ValueError(f"unknown document type {chosen!r}; choose from {', '.join(KINDS)}")
        return DocType(chosen, "chosen", auto=False)
    return detect(doc)
