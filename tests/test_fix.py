"""--fix, --diff and --unsafe-fixes."""

from __future__ import annotations

import json

from paper_preflight.cli import main
from paper_preflight.engine import check_document
from paper_preflight.fix import ACK_NOTE, FIXERS, plan_fixes
from paper_preflight.registry import Context, all_rules
from paper_preflight.venues import get_venue

HEAD = "\\documentclass{article}\n\\usepackage{amsmath}\n"


def rules_of(path, ctx=None):
    return [f.rule_id for f in check_document(path, ctx or Context())]


def fixed(root, name="main.tex"):
    return (root / name).read_text()


# --------------------------------------------------------------------------------------------- ANON006


def test_final_option_is_removed(tex):
    root = tex({"main.tex": HEAD + "\\usepackage[final]{neurips_2026}\n\\begin{document}x\\end{document}\n"})
    assert "ANON006" in rules_of(root)
    assert main(["check", str(root), "--fix", "--fail-on", "never"]) == 0
    assert "\\usepackage{neurips_2026}" in fixed(root)
    assert "ANON006" not in rules_of(root)


def test_other_options_are_kept(tex):
    root = tex({"main.tex": HEAD + "\\usepackage[main, final]{neurips_2026}\n\\usepackage[accepted]{icml2027}\n"})
    plan_fixes(root, Context()).write()
    assert "\\usepackage[main]{neurips_2026}" in fixed(root)
    assert "\\usepackage{icml2027}" in fixed(root)


def test_acl_and_cvpr_get_review_option(tex):
    root = tex({"main.tex": HEAD + "\\usepackage[final]{acl}\n\\usepackage[pagenumbers,final]{cvpr}\n"})
    plan_fixes(root, Context()).write()
    assert "\\usepackage[review]{acl}" in fixed(root)
    assert "\\usepackage[review,pagenumbers]{cvpr}" in fixed(root)


def test_layout_option_on_unrelated_class_is_left_alone(tex):
    root = tex({"main.tex": "\\documentclass[preprint]{elsarticle}\n"})
    assert not plan_fixes(root, Context()).changed


def test_finalcopy_macro_commented_only_when_alone_on_its_line(tex):
    root = tex({"main.tex": HEAD + "\\iclrfinalcopy\n\\colmfinalcopy \\title{X}\n"})
    plan_fixes(root, Context()).write()
    assert "% \\iclrfinalcopy\n" in fixed(root)
    assert "\n\\colmfinalcopy \\title{X}" in fixed(root)


# --------------------------------------------------------------------------------------------- ANON002

ACK_DOC = (
    HEAD
    + "\\begin{document}\nBody.\n\\section*{Acknowledgments}\nWe thank Alice. % private\n\n"
    + "Funded by grant ABC-1234.\n\\section{Appendix}\nKeep me.\n\\end{document}\n"
)


def test_acknowledgements_section_is_commented_out(tex):
    root = tex({"main.tex": ACK_DOC})
    plan_fixes(root, Context()).write()
    out = fixed(root)
    assert ACK_NOTE + "% \\section*{Acknowledgments}\n% We thank Alice. % private\n\n% Funded by" in out
    assert "\n\\section{Appendix}\nKeep me." in out
    assert "ANON002" not in rules_of(root)


def test_acknowledgements_stop_at_bibliography(tex):
    root = tex({"main.tex": HEAD + "\\section{Acknowledgements}\nThanks.\n\\bibliography{refs}\n"})
    plan_fixes(root, Context()).write()
    assert "% Thanks.\n\\bibliography{refs}" in fixed(root)


def test_acknowledgement_paragraph_is_one_paragraph(tex):
    root = tex({"main.tex": HEAD + "\\paragraph{Acknowledgments} Thanks to Bob.\n\nNext paragraph.\n"})
    plan_fixes(root, Context()).write()
    assert "% \\paragraph{Acknowledgments} Thanks to Bob.\n\nNext paragraph." in fixed(root)


def test_acknowledgements_in_an_input_file(tex):
    root = tex({"main.tex": HEAD + "\\input{ack}\n", "ack.tex": "\\section*{Acknowledgments}\nThanks.\n"})
    plan_fixes(root, Context()).write()
    assert fixed(root, "ack.tex") == ACK_NOTE + "% \\section*{Acknowledgments}\n% Thanks.\n"
    assert fixed(root) == HEAD + "\\input{ack}\n"


# ---------------------------------------------------------------------------------------- ANON004 (unsafe)


def test_self_citation_needs_unsafe_flag(tex):
    root = tex({"main.tex": HEAD + "As in our previous work \\cite{a}. Our earlier paper \\cite{b} too.\n"})
    plan = plan_fixes(root, Context())
    assert not plan.changed and plan.unsafe_skipped == 2
    plan_fixes(root, Context(), unsafe=True).write()
    assert "As in prior work \\cite{a}. A prior paper \\cite{b} too." in fixed(root)


# --------------------------------------------------------------------------------------------- NOT008


def test_mathbf_greek_uses_bm_when_loaded(tex):
    root = tex({"main.tex": HEAD + "\\usepackage{bm}\n$\\mathbf{\\theta} + \\mathbf\\alpha + \\mathbf{x}$\n"})
    plan_fixes(root, Context()).write()
    assert "$\\bm{\\theta} + \\bm{\\alpha} + \\mathbf{x}$" in fixed(root)


def test_mathbf_greek_uses_boldsymbol_with_amsmath(tex):
    root = tex({"main.tex": HEAD + "\\newcommand{\\vtheta}{\\mathbf{\\theta}}\n"})
    plan_fixes(root, Context()).write()
    assert "\\newcommand{\\vtheta}{\\boldsymbol{\\theta}}" in fixed(root)


def test_mathbf_greek_left_alone_without_a_bold_package(tex):
    root = tex({"main.tex": "\\documentclass{article}\n$\\mathbf{\\theta}$\n"})
    assert not plan_fixes(root, Context()).changed


# --------------------------------------------------------------------------------------------- numbers


def numbers_project(tex):
    root = tex(
        {
            "main.tex": HEAD
            + "\\providecommand{\\pfnum}[3][]{#3}\n\\pfresults{res.json}\n"
            + "Acc \\pfnum{res.acc}{$92.1$}\\%, loss \\pfnum{res.loss}{0.50}, f1 \\pfnum{res.f1}{1{,}234}.\n"
        }
    )
    (root / "res.json").write_text(json.dumps({"acc": 92.17, "loss": 0.62, "f1": 1300}))
    return root


def test_rounding_is_safe_mismatch_is_not(tex):
    root = numbers_project(tex)
    plan = plan_fixes(root, Context())
    assert [a.rule_id for a in plan.applied] == ["NUM003"]
    assert plan.unsafe_skipped == 1  # loss; 1{,}234 is not a plain number and is never touched
    plan.write()
    assert "\\pfnum{res.acc}{$92.2$}" in fixed(root)
    plan_fixes(root, Context(), unsafe=True).write()
    assert "\\pfnum{res.loss}{0.62}" in fixed(root)
    assert "\\pfnum{res.f1}{1{,}234}" in fixed(root)


# ------------------------------------------------------------------------------------------ general rules


def test_commented_text_is_never_touched(tex):
    src = HEAD + "% \\usepackage[final]{neurips_2026}\n$x$ % \\mathbf{\\theta}\n"
    root = tex({"main.tex": src})
    assert not plan_fixes(root, Context()).changed


def test_crlf_line_endings_are_kept(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "main.tex").write_bytes(b"\\documentclass{article}\r\n\\usepackage[final]{neurips_2026}\r\n% note\r\n")
    plan_fixes(root, Context()).write()
    assert (root / "main.tex").read_bytes() == b"\\documentclass{article}\r\n\\usepackage{neurips_2026}\r\n% note\r\n"


def test_non_utf8_file_is_not_written(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    data = "\\documentclass{article}\n\\usepackage[final]{neurips_2026}\n% Sch\xf6n\n".encode("latin-1")
    (root / "main.tex").write_bytes(data)
    plan_fixes(root, Context()).write()
    assert (root / "main.tex").read_bytes() == data


def test_ignore_and_single_blind_turn_fixes_off(tex):
    root = tex({"main.tex": HEAD + "\\usepackage[final]{neurips_2026}\n"})
    assert not plan_fixes(root, Context(), ignore={"anon006"}).changed
    single_blind = get_venue("vldb")
    assert single_blind.review == "single-blind"
    assert not plan_fixes(root, Context(venue=single_blind)).changed


def test_diff_changes_nothing_and_exits_1(tex, capsys):
    root = tex({"main.tex": ACK_DOC})
    before = fixed(root)
    assert main(["check", str(root), "--diff"]) == 1
    out = capsys.readouterr()
    assert "-\\section*{Acknowledgments}" in out.out and "+% \\section*{Acknowledgments}" in out.out
    assert "would fix 1 issue" in out.err
    assert fixed(root) == before
    plan_fixes(root, Context()).write()
    assert main(["check", str(root), "--diff"]) == 0


def test_fix_then_json_output_stays_clean(tex, capsys):
    root = tex({"main.tex": HEAD + "\\usepackage[final]{neurips_2026}\n"})
    main(["check", str(root), "--fix", "--format", "json", "--fail-on", "never"])
    out = capsys.readouterr()
    json.loads(out.out)
    assert "fixed 1 issue" in out.err


def test_every_fixer_belongs_to_a_rule():
    ids = {r.id for r in all_rules()}
    assert set(FIXERS) <= ids


# ------------------------------------------------------------------------------------------------- PDF


def test_pdf_author_is_cleared(pdf, capsys):
    p = pdf([["Hello world"]], author="Jane Doe", links=[(1, "https://example.org")])
    p.chmod(0o644)
    assert "ANON001" in rules_of(p)
    assert main(["check", str(p), "--diff"]) == 1
    assert "clear PDF metadata Author" in capsys.readouterr().out
    plan_fixes(p, Context()).write()
    assert "ANON001" not in rules_of(p)
    assert oct(p.stat().st_mode & 0o777) == "0o644"
    from pypdf import PdfReader

    r = PdfReader(str(p))
    assert len(r.pages) == 1 and r.metadata.get("/Title") == "Test paper"


def test_pdf_xmp_creator_is_dropped(pdf):
    from pypdf import PdfReader, PdfWriter

    p = pdf([["Hello world"]])
    w = PdfWriter(clone_from=PdfReader(str(p)))
    xmp = (
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator><rdf:Seq><rdf:li>Jane Doe</rdf:li>'
        "</rdf:Seq></dc:creator></rdf:Description></rdf:RDF></x:xmpmeta>"
    )
    w.xmp_metadata = xmp.encode() if hasattr(w, "xmp_metadata") else None
    with open(p, "wb") as fh:
        w.write(fh)
    if "ANON001" not in rules_of(p):  # pragma: no cover - older pypdf without xmp_metadata setter
        return
    plan_fixes(p, Context()).write()
    assert "ANON001" not in rules_of(p)
