import zipfile

from paper_preflight.web import DEFAULT_PYODIDE_URL, build_site


def test_build_site(tmp_path):
    build_site(tmp_path)
    html = (tmp_path / "index.html").read_text()
    assert DEFAULT_PYODIDE_URL in html and "loadPyodide" in html and "{{" not in html
    names = zipfile.ZipFile(tmp_path / "py.zip").namelist()
    assert "paper_preflight/api.py" in names and "paper_preflight/rules/anonymity.py" in names
    assert "paper_preflight/numbers/tfevents.py" in names and "paper_preflight/rules/numbers.py" in names
    assert "pypdf/__init__.py" in names
    assert "paper_preflight/venues/data/iclr.toml" in names
    assert not any("__pycache__" in n for n in names)
    assert (tmp_path / "leaky-paper.pdf").is_file()


def test_server_page_has_no_placeholders():
    from paper_preflight.ui import render_page

    assert "{{" not in render_page("server")


def test_page_ids_are_unique():
    import re
    from collections import Counter

    from paper_preflight.ui import render_page

    for mode in ("server", "pyodide"):
        ids = Counter(re.findall(r'\bid="([^"]+)"', render_page(mode)))
        assert [i for i, n in ids.items() if n > 1] == []


def test_guide_explains_every_step():
    import re

    from paper_preflight.ui import render_page

    for mode in ("server", "pyodide"):
        page = render_page(mode)
        steps = re.findall(r'data-step="([^"]+)"', page)
        assert steps == ["paper", "venue", "you", "results", "online"]
        for step in steps:
            assert re.search(rf"\b{step}: \{{step: \d", page), f"no help text for step {step}"
            assert f'data-for="{step}"' in page and f'data-why="{step}"' in page
        assert 'id="guide"' in page and "{{" not in page
