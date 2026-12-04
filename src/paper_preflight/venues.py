"""Venue rules: page limits and required sections.

Every venue records where its numbers come from and when they were checked.
Calls for papers change every year: if you are submitting somewhere, re-read the
official call and open a pull request if anything here is out of date.
"""

from __future__ import annotations

from dataclasses import dataclass

# Headings after which text never counts toward a page limit, at any venue.
ALWAYS_EXEMPT = ("References", "Bibliography", "Appendix", "Appendices", "Supplementary Material")


@dataclass(frozen=True)
class Venue:
    key: str
    name: str
    max_pages: int
    # Headings that may sit between the main text and the references without counting.
    exempt_headings: tuple[str, ...] = ()
    # (heading, severity, why) that must appear somewhere in the submission.
    required_sections: tuple[tuple[str, str, str], ...] = ()
    source: str = ""
    checked: str = ""  # date the numbers were checked against `source`
    notes: str = ""

    @property
    def all_exempt(self) -> tuple[str, ...]:
        return ALWAYS_EXEMPT + self.exempt_headings


VENUES: dict[str, Venue] = {
    v.key: v
    for v in [
        Venue(
            key="iclr2027",
            name="ICLR 2027",
            max_pages=9,
            exempt_headings=(
                "Ethics Statement",
                "Reproducibility Statement",
                "Acknowledgements",
                "Acknowledgments",
                "AI Use Statement",
                "LLM Usage Statement",
            ),
            source="https://iclr.cc/Conferences/2027/AuthorGuidelines",
            checked="2026-12-04",
            notes="9 pages at submission, 10 at rebuttal and camera-ready. Over-length papers are desk rejected.",
        ),
        Venue(
            key="icml2027",
            name="ICML 2027",
            max_pages=8,
            exempt_headings=("Impact Statement", "AI Disclosure Statement"),
            source="https://icml.cc/Conferences/2027/CallForPapers",
            checked="2026-12-04",
            notes="8 pages; references, impact statement and appendices are unlimited. One extra page at camera-ready.",
        ),
        Venue(
            key="neurips2026",
            name="NeurIPS 2026",
            max_pages=9,
            exempt_headings=("Acknowledgments", "Acknowledgements", "NeurIPS Paper Checklist"),
            required_sections=(
                ("NeurIPS Paper Checklist", "warning", "NeurIPS requires the paper checklist in the submitted PDF."),
            ),
            source="https://www.overleaf.com/latex/templates/formatting-instructions-for-neurips-2026/bjdwqfdkyftc.pdf",
            checked="2026-12-04",
            notes="9 content pages; acknowledgments, references, checklist and appendices do not count. "
            "NeurIPS 2027 rules were not published when this was checked.",
        ),
        Venue(
            key="acl-long",
            name="ACL Rolling Review, long paper",
            max_pages=8,
            exempt_headings=("Limitations", "Ethics Statement", "Ethical Considerations"),
            required_sections=(("Limitations", "error", 'ARR desk rejects papers without a section titled "Limitations".'),),
            source="https://aclrollingreview.org/cfp",
            checked="2026-12-04",
            notes="8 pages of content; Limitations, ethics, references and appendices do not count.",
        ),
        Venue(
            key="acl-short",
            name="ACL Rolling Review, short paper",
            max_pages=4,
            exempt_headings=("Limitations", "Ethics Statement", "Ethical Considerations"),
            required_sections=(("Limitations", "error", 'ARR desk rejects papers without a section titled "Limitations".'),),
            source="https://aclrollingreview.org/cfp",
            checked="2026-12-04",
            notes="4 pages of content; Limitations, ethics, references and appendices do not count.",
        ),
        Venue(
            key="cvpr2027",
            name="CVPR 2027",
            max_pages=8,
            exempt_headings=("LLM Usage Statement",),
            source="https://cvpr.thecvf.com/Conferences/2027/AuthorGuidelines",
            checked="2026-12-04",
            notes="8 pages including figures and tables; extra pages may hold only references and the LLM usage statement.",
        ),
    ]
}


def custom_venue(max_pages: int) -> Venue:
    return Venue(key=f"custom-{max_pages}", name=f"custom ({max_pages} pages)", max_pages=max_pages)


def get_venue(key: str) -> Venue:
    try:
        return VENUES[key.lower()]
    except KeyError:
        known = ", ".join(sorted(VENUES))
        raise KeyError(f"unknown venue {key!r}; known venues: {known}") from None
