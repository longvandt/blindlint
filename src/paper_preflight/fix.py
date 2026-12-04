"""Automatic fixes for findings that have exactly one right answer.

`preflight check --fix` applies the safe fixes and then checks again; `--diff` shows them without writing anything.
Fixes that change wording or trust a result file over the paper are "unsafe" and need `--unsafe-fixes` as well.

A fixer looks at the same comment-stripped LaTeX the rules see and returns edits at offsets in that text. The plan
maps each edit back to the file on disk by line and column (stripping comments only removes the end of a line), and
drops any edit whose text on disk is not what the fixer saw. Nothing is written for files that are not valid UTF-8.

What is fixed:

- ANON001: the PDF's Author field is blanked and its XMP packet dropped (PDF files only; pages and links are kept).
- ANON002: an Acknowledgements/Funding section in LaTeX is commented out, with a note to restore it at camera-ready.
- ANON006: the template's final/preprint/accepted option is removed, or switched to `review` for styles that need it
  (ACL, CVPR family); a lone `\\iclrfinalcopy`-style line is commented out.
- NOT008: `\\mathbf{\\theta}` becomes `\\bm{\\theta}` (or `\\boldsymbol{\\theta}` without the bm package).
- NUM003: a truncated or double-rounded `\\pfnum` value is replaced by the correctly rounded one.
- unsafe NUM001: a `\\pfnum` value that disagrees with its result file is replaced by the file's value.
- unsafe ANON004: "our previous work [12]" becomes "prior work [12]".

Everything else (emails, names, links, funding sentences in running text) needs a human and is left alone.
"""

from __future__ import annotations

import bisect
import difflib
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from .loaders import load
from .model import Document
from .registry import Context

# --------------------------------------------------------------------------------------------- data types


@dataclass(frozen=True)
class Edit:
    """Replace text[start:end] of one LaTeX file (offsets in the comment-stripped text) with `new`."""

    file: str
    start: int
    end: int
    new: str
    rule_id: str
    note: str
    safe: bool = True


@dataclass(frozen=True)
class Fixer:
    rule_id: str
    func: Callable[[Document, Context], Iterator[Edit]]
    module: str
    safe: bool
    summary: str


FIXERS: dict[str, Fixer] = {}


def fixer(rule_id: str, module: str, summary: str, safe: bool = True):
    def deco(func):
        FIXERS[rule_id] = Fixer(rule_id, func, module, safe, summary)
        return func

    return deco


@dataclass
class Applied:
    rule_id: str
    file: str
    line: int | None
    note: str


@dataclass
class FixPlan:
    """The fixes for one document: new file contents, what changed, and what was held back."""

    path: Path
    old: dict[Path, str] = field(default_factory=dict)  # text files, as read from disk
    new: dict[Path, str] = field(default_factory=dict)
    pdf: Path | None = None  # PDF whose metadata is to be cleared
    applied: list[Applied] = field(default_factory=list)
    unsafe_skipped: int = 0  # unsafe fixes available but not applied

    @property
    def changed(self) -> bool:
        return bool(self.applied)

    def diff(self) -> str:
        out = []
        for p, old in self.old.items():
            new = self.new.get(p, old)
            if new != old:
                out += difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True), f"a/{p}", f"b/{p}", n=2)
                if not out[-1].endswith("\n"):
                    out[-1] += "\n\\ No newline at end of file\n"
        if self.pdf is not None:
            notes = sorted({a.note for a in self.applied if a.rule_id == "ANON001"})
            out.append(f"{self.pdf}: {'; '.join(notes)}\n")
        return "".join(out)

    def write(self) -> None:
        for p, text in self.new.items():
            if text != self.old.get(p):
                with open(p, "w", encoding="utf-8", newline="") as fh:
                    fh.write(text)
        if self.pdf is not None:
            _clear_pdf_metadata(self.pdf)


# ----------------------------------------------------------------------------------------------- planning


def plan_fixes(path: str | Path, ctx: Context, ignore: set[str] | None = None, unsafe: bool = False) -> FixPlan:
    """Work out every fix for one PDF or LaTeX project without writing anything."""
    from .engine import skipped_modules

    doc = load(path)
    plan = FixPlan(Path(path))
    ignore = {i.upper() for i in (ignore or set())}
    skip = skipped_modules(ctx)
    active = [f for f in FIXERS.values() if f.rule_id not in ignore and f.module not in skip]

    if doc.kind == "pdf":
        if any(f.rule_id == "ANON001" for f in active):
            fields = _pdf_identity_fields(doc, ctx)
            if fields:
                plan.pdf = doc.path
                plan.applied.append(Applied("ANON001", doc.name, None, "clear PDF metadata " + ", ".join(fields)))
        return plan

    edits: list[Edit] = []
    for f in active:
        for e in f.func(doc, ctx):
            if e.safe or unsafe:
                edits.append(e)
            else:
                plan.unsafe_skipped += 1

    root = doc.path if doc.path.is_dir() else doc.path.parent
    by_file: dict[str, list[Edit]] = {}
    for e in edits:
        by_file.setdefault(e.file, []).append(e)
    for rel, file_edits in by_file.items():
        disk = root / rel
        try:
            with open(disk, encoding="utf-8", newline="") as fh:
                raw = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        new, applied = _apply(doc.tex_files[rel], raw, file_edits)
        if new != raw:
            plan.old[disk] = raw
            plan.new[disk] = new
            plan.applied += applied
    plan.applied.sort(key=lambda a: (a.file, a.line or 0, a.rule_id))
    return plan


def _line_starts(text: str) -> list[int]:
    return [0] + [i + 1 for i, c in enumerate(text) if c == "\n"]


def _apply(stripped: str, raw: str, edits: list[Edit]) -> tuple[str, list[Applied]]:
    """Map edits from the stripped text onto the raw file and apply the ones that do not overlap."""
    s_starts, r_starts = _line_starts(stripped), _line_starts(raw)

    def to_raw(off: int) -> int | None:
        line = bisect.bisect_right(s_starts, off) - 1
        if line >= len(r_starts):
            return None
        return r_starts[line] + (off - s_starts[line])

    mapped = []
    for e in sorted(edits, key=lambda e: (e.start, e.end)):
        a, b = to_raw(e.start), to_raw(e.end)
        if a is None or b is None or b > len(raw):
            continue
        # Only touch text that is the same on disk; an edit spanning a removed comment is refused.
        if raw[a:b] != stripped[e.start : e.end]:
            continue
        if mapped and a < mapped[-1][1]:
            continue
        mapped.append((a, b, e))
    out, pos, applied = [], 0, []
    for a, b, e in mapped:
        out.append(raw[pos:a])
        out.append(e.new)
        pos = b
        if e.note:  # continuation edits (one per commented line) carry no note
            applied.append(Applied(e.rule_id, e.file, bisect.bisect_right(s_starts, e.start), e.note))
    out.append(raw[pos:])
    return "".join(out), applied


# --------------------------------------------------------------------------------------------------- PDF


def _pdf_identity_fields(doc: Document, ctx: Context) -> list[str]:
    """The metadata fields ANON001 complains about: "Author" and/or "XMP"."""
    from .rules.anonymity import pdf_metadata_author

    return ["XMP" if f.location.where == "XMP metadata" else "Author" for f in pdf_metadata_author(doc, ctx)]


@fixer("ANON001", "anonymity", "blank the PDF's Author field and drop its XMP packet")
def _fix_pdf_metadata(doc: Document, ctx: Context) -> Iterator[Edit]:
    return iter(())  # PDFs are handled in plan_fixes; there is nothing to edit in LaTeX sources


def _clear_pdf_metadata(path: Path) -> None:
    """Blank the Author field and drop the XMP packet, keeping every page, link and outline."""
    import os
    import shutil
    import tempfile

    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject

    reader = PdfReader(str(path))
    writer = PdfWriter(clone_from=reader)
    writer.add_metadata({"/Author": ""})
    root = writer._root_object
    if NameObject("/Metadata") in root:
        del root[NameObject("/Metadata")]
    fd, tmp = tempfile.mkstemp(suffix=".pdf", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            writer.write(fh)
        len(PdfReader(tmp).pages)  # refuse to replace the file with something that does not open
        shutil.copymode(path, tmp)  # mkstemp makes the file private; keep the original permissions
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# ------------------------------------------------------------------------------------------------- ANON002

_ACK_FIX_RE = re.compile(
    r"^([ \t]*)\\(section|subsection|subsubsection|paragraph)\*?\s*\{\s*(?:acknowledge?ments?|funding)\s*\}",
    re.IGNORECASE | re.MULTILINE,
)
_LEVEL = {"section": 1, "subsection": 2, "subsubsection": 3, "paragraph": 4}
_SECTION_RE = re.compile(r"^[ \t]*\\(part|chapter|section|subsection|subsubsection|paragraph)\b", re.MULTILINE)
_HARD_END_RE = re.compile(
    r"^[ \t]*\\(?:appendix|bibliography|bibliographystyle|printbibliography|begin\s*\{\s*(?:thebibliography|appendix|appendices)\s*\}"
    r"|end\s*\{\s*document\s*\}|clearpage|newpage|input|include)\b",
    re.MULTILINE,
)
ACK_NOTE = "% preflight --fix: hidden for anonymous review; uncomment for the camera-ready version\n"


@fixer("ANON002", "anonymity", "comment out the Acknowledgements/Funding section")
def fix_acknowledgements(doc: Document, ctx: Context) -> Iterator[Edit]:
    for rel, text in doc.tex_files.items():
        for m in _ACK_FIX_RE.finditer(text):
            level = _LEVEL[m.group(2).lower()]
            end = len(text)
            for s in _SECTION_RE.finditer(text, m.end()):
                if s.group(1) in ("part", "chapter") or _LEVEL[s.group(1)] <= level:
                    end = s.start()
                    break
            h = _HARD_END_RE.search(text, m.end())
            if h and h.start() < end:
                end = h.start()
            if level == 4:  # \paragraph{Acknowledgments}: one paragraph
                blank = re.search(r"\n[ \t]*\n", text[m.end() : end])
                if blank:
                    end = m.end() + blank.start() + 1
            body = text[m.start() : end].rstrip()
            if not body:
                continue
            # One insertion per line, so comments inside the section (which the rules never see) stay untouched.
            yield Edit(rel, m.start(), m.start(), ACK_NOTE + "% ", "ANON002", "commented out the acknowledgements section")
            pos = m.start()
            while True:
                nl = text.find("\n", pos, m.start() + len(body))
                if nl < 0:
                    break
                pos = nl + 1
                if text[pos : text.find("\n", pos) if "\n" in text[pos:] else len(text)].strip():
                    yield Edit(rel, pos, pos, "% ", "ANON002", "")


# ------------------------------------------------------------------------------------------------- ANON006

# Styles whose anonymous mode is an explicit `review` option rather than the default.
_REVIEW_OPTION_STYLES = re.compile(r"^(?:acl|naacl|emnlp|eacl|coling|cvpr|iccv|eccv|wacv)", re.IGNORECASE)
_FINAL_WORDS = re.compile(r"^(?:final|preprint|accepted|camera-?ready|nonanonymous)$", re.IGNORECASE)


@fixer("ANON006", "anonymity", "switch the template back to review mode")
def fix_camera_ready(doc: Document, ctx: Context) -> Iterator[Edit]:
    from .rules.anonymity import _FINAL_MACRO_RE, _FINAL_OPTION_RE, _STYLE_NAMES

    for rel, text in doc.tex_files.items():
        for m in _FINAL_OPTION_RE.finditer(text):
            pkg = m.group(2).strip()
            if not re.search(_STYLE_NAMES, pkg, re.IGNORECASE):
                continue  # e.g. \documentclass[preprint]{elsarticle}: a layout option, not an author switch
            a, b = m.start(1) - 1, m.end(1) + 1
            if text[a] != "[" or text[b - 1] != "]":
                continue
            opts = [o.strip() for o in m.group(1).split(",") if o.strip()]
            dropped = [o for o in opts if _FINAL_WORDS.match(o)]
            kept = [o for o in opts if not _FINAL_WORDS.match(o)]
            added = ""
            if _REVIEW_OPTION_STYLES.match(pkg) and "review" not in (o.lower() for o in kept):
                kept.insert(0, "review")
                added = ", added [review]"
            new = f"[{','.join(kept)}]" if kept else ""
            if not kept:
                while b < len(text) and text[b] in " \t":  # "\usepackage[final] {x}" -> "\usepackage{x}"
                    b += 1
            yield Edit(rel, a, b, new, "ANON006", f"removed [{', '.join(dropped)}] from {pkg}{added}")
        for m in _FINAL_MACRO_RE.finditer(text):
            rest = text[m.end() : text.find("\n", m.end()) if "\n" in text[m.end() :] else len(text)]
            if rest.strip():
                continue  # something else follows on the line; commenting it out would hide that too
            yield Edit(rel, m.start(), m.end(), "% " + m.group(0), "ANON006", f"commented out \\{m.group(1)}")


# ------------------------------------------------------------------------------------------------- ANON004

_OUR_PRIOR_RE = re.compile(
    r"\b(our|my)\s+(?:own\s+)?(?:previous|prior|earlier|past|former)(\s+)"
    r"(work|works|paper|papers|publication|publications|study|studies|research|article|articles)\b",
    re.IGNORECASE,
)
_SINGULAR = {"paper", "publication", "study", "article"}


@fixer("ANON004", "anonymity", 'rewrite "our previous work" as "prior work"', safe=False)
def fix_self_citation(doc: Document, ctx: Context) -> Iterator[Edit]:
    for rel, text in doc.tex_files.items():
        for m in _OUR_PRIOR_RE.finditer(text):
            noun = m.group(3)
            new = ("a prior" if noun.lower() in _SINGULAR else "prior") + m.group(2) + noun
            if m.group(1)[0].isupper():
                new = new[0].upper() + new[1:]
            yield Edit(rel, m.start(), m.end(), new, "ANON004", f'"{m.group(0)}" -> "{new}"', safe=False)


# ------------------------------------------------------------------------------------------------- NOT008


def _uses_package(doc: Document, name: str) -> bool:
    pat = re.compile(r"\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\])?\s*\{[^}]*\b" + re.escape(name) + r"\b[^}]*\}")
    return any(pat.search(t) for t in doc.tex_files.values())


@fixer("NOT008", "notation", "\\mathbf on a Greek letter becomes \\bm or \\boldsymbol")
def fix_mathbf_greek(doc: Document, ctx: Context) -> Iterator[Edit]:
    from .notation.symbols import LOWER_GREEK

    if _uses_package(doc, "unicode-math"):
        return
    if _uses_package(doc, "bm"):
        cmd = "bm"
    elif _uses_package(doc, "amsmath") or _uses_package(doc, "amsbsy"):
        cmd = "boldsymbol"
    else:
        return  # neither command is available; adding a package is the author's call
    greek = "|".join(sorted(LOWER_GREEK, key=len, reverse=True))
    pat = re.compile(r"\\mathbf\s*(?:\{\s*\\(" + greek + r")\s*\}|\\(" + greek + r")(?![A-Za-z]))")
    for rel, text in doc.tex_files.items():
        for m in pat.finditer(text):
            g = m.group(1) or m.group(2)
            yield Edit(rel, m.start(), m.end(), f"\\{cmd}{{\\{g}}}", "NOT008", f"\\mathbf{{\\{g}}} -> \\{cmd}{{\\{g}}}")


# ------------------------------------------------------------------------------------------- NUM001/NUM003

_DIGITS_RE = re.compile(r"\d+(?:\.\d+)?")


def _number_edits(doc: Document, ctx: Context, kinds: set[str]) -> Iterator[Edit]:
    from .numbers.latex import PFNUM_RE
    from .numbers.values import compare, fmt
    from .rules.numbers import analyse

    a = analyse(doc, ctx)
    if a.registry is None:
        return
    for n in a.pfnums:
        if n.error or n.printed is None:
            continue
        entry, _ = a.registry.lookup(n.key)
        if entry is None:
            continue
        tol = n.tol if n.tol is not None else ctx.numbers.tolerance
        v = compare(n.printed, entry.value, n.scale, tol)
        if v.ok or v.kind not in kinds or v.hint_scale:
            continue
        if (v.rounded < 0) != (n.printed.value < 0):
            continue
        text = doc.tex_files[n.file]
        m = PFNUM_RE.match(text, n.offset)
        if not m:
            continue
        digits = list(_DIGITS_RE.finditer(m.group(3)))
        # Only a plain number: "93.4", "$93.4$", "93.4\%", "\textbf{93.4}". Not 1,234 or 1.2\times10^{3}.
        if len(digits) != 1 or re.search(r"[eE]\d|\\times|\\cdot|,", m.group(3)):
            continue
        new = fmt(abs(v.rounded))
        start = m.start(3) + digits[0].start()
        rule_id = "NUM003" if v.kind in ("truncated", "double-rounded") else "NUM001"
        yield Edit(
            n.file,
            start,
            start + len(digits[0].group(0)),
            new,
            rule_id,
            f"{n.key}: {digits[0].group(0)} -> {new} ({entry.file} has {fmt(entry.value)})",
            safe=rule_id == "NUM003",
        )


@fixer("NUM003", "numbers", "round a truncated or double-rounded \\pfnum value correctly")
def fix_rounding(doc: Document, ctx: Context) -> Iterator[Edit]:
    yield from _number_edits(doc, ctx, {"truncated", "double-rounded"})


@fixer("NUM001", "numbers", "copy the result file's value into a mismatched \\pfnum", safe=False)
def fix_mismatch(doc: Document, ctx: Context) -> Iterator[Edit]:
    yield from _number_edits(doc, ctx, {"mismatch"})


def fixable_rules() -> dict[str, Fixer]:
    return dict(FIXERS)
