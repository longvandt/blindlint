"""Turn a PDF file or a LaTeX project into a Document."""

from __future__ import annotations

import re
from pathlib import Path

from .model import Document


class LoadError(Exception):
    pass


def load(path: str | Path) -> Document:
    p = Path(path)
    if not p.exists():
        raise LoadError(f"{p}: no such file or directory")
    if p.is_dir():
        return load_tex(p)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        return load_pdf(p)
    if suffix == ".tex":
        return load_tex(p)
    if suffix == ".bib":
        return Document(path=p, kind="bib", tex_files={p.name: _read(p)})
    raise LoadError(f"{p}: expected a .pdf, .tex or .bib file, or a LaTeX project directory")


# --------------------------------------------------------------------------- PDF


def load_pdf(path: Path) -> Document:
    try:
        from pypdf import PdfReader
    except ImportError as e:  # pragma: no cover
        raise LoadError("pypdf is required to read PDFs: pip install pypdf") from e

    try:
        reader = PdfReader(str(path))
    except Exception as e:  # pypdf raises many types
        raise LoadError(f"{path}: could not read PDF ({e})") from e

    pages: list[str] = []
    links: list[tuple[int, str]] = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
        links.extend((i, uri) for uri in _page_uris(page))

    metadata: dict[str, str] = {}
    try:
        for key, value in (reader.metadata or {}).items():
            metadata[str(key).lstrip("/")] = str(value)
    except Exception:
        pass

    xmp = None
    try:
        root = reader.trailer["/Root"]
        if "/Metadata" in root:
            xmp = root["/Metadata"].get_object().get_data().decode("utf-8", "replace")
    except Exception:
        pass

    return Document(path=path, kind="pdf", pages=pages, metadata=metadata, xmp=xmp, links=links)


def _page_uris(page) -> list[str]:
    uris = []
    try:
        annots = page.get("/Annots") or []
        for ref in annots:
            annot = ref.get_object()
            action = annot.get("/A")
            if action is None:
                continue
            action = action.get_object()
            uri = action.get("/URI")
            if uri:
                uris.append(str(uri))
    except Exception:
        pass
    return uris


# ------------------------------------------------------------------------- LaTeX

_INPUT_RE = re.compile(r"\\(?:input|include|subfile)\s*\{([^}]+)\}")


def strip_tex_comments(src: str) -> str:
    """Remove % comments but keep line structure, so line numbers stay correct."""
    out = []
    for line in src.split("\n"):
        out.append(re.sub(r"(?<!\\)%.*$", "", line))
    return "\n".join(out)


def find_main_tex(directory: Path) -> Path:
    candidates = sorted(directory.rglob("*.tex"))
    if not candidates:
        raise LoadError(f"{directory}: no .tex files found")
    with_docclass = [c for c in candidates if r"\documentclass" in strip_tex_comments(_read(c))]
    for preferred in ("main.tex", "paper.tex"):
        for c in with_docclass:
            if c.name == preferred:
                return c
    if with_docclass:
        return with_docclass[0]
    return candidates[0]


def load_tex(path: Path) -> Document:
    if path.is_dir():
        root_dir = path
        main = find_main_tex(path)
    else:
        root_dir = path.parent
        main = path

    files: dict[str, str] = {}

    def visit(f: Path) -> None:
        try:
            rel = str(f.relative_to(root_dir))
        except ValueError:
            rel = str(f)
        if rel in files or not f.is_file():
            return
        src = strip_tex_comments(_read(f))
        files[rel] = src
        for m in _INPUT_RE.finditer(src):
            name = m.group(1).strip()
            for cand in (root_dir / name, root_dir / f"{name}.tex", f.parent / name, f.parent / f"{name}.tex"):
                if cand.is_file():
                    visit(cand)
                    break

    visit(main)
    return Document(path=path, kind="tex", tex_files=files)


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")
