"""report/make_figures.py: writes every report figure as PNG and SVG, reproducibly."""

import shutil

import pytest

import make_figures

CHARTS = ["dataset_nodes", "dataset_relationships", "hops_from_jon_snow", "most_followed"]
PATHS = ["path_2_hops", "path_3_hops", "path_4_hops"]
needs_dot = pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz 'dot' not installed")


def files(names):
    return sorted(f"{n}.{ext}" for n in names for ext in ("png", "svg"))


@needs_dot
def test_writes_all_figures(tmp_path):
    written = make_figures.main(tmp_path)
    assert written == files(CHARTS + PATHS)
    for name in written:
        data = (tmp_path / name).read_bytes()
        if name.endswith(".png"):
            assert data.startswith(b"\x89PNG")
        else:
            assert b"<svg" in data


def test_missing_dot_skips_paths_but_writes_charts(tmp_path, capsys):
    written = make_figures.main(tmp_path, dot_cmd="no-such-dot")
    assert written == files(CHARTS)
    assert not list(tmp_path.glob("path_*"))
    assert "Skipping path diagrams: Graphviz 'dot' not found (macOS: brew install graphviz)" in capsys.readouterr().out


def test_output_is_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    make_figures.main(a)
    make_figures.main(b)
    names = sorted(p.name for p in a.iterdir())
    assert names == sorted(p.name for p in b.iterdir())
    for name in names:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_runs_from_other_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    written = make_figures.main(tmp_path / "out", dot_cmd="no-such-dot")
    assert written == files(CHARTS)


@needs_dot
def test_path_figure_names_match_chain(tmp_path):
    make_figures.main(tmp_path)
    svg = (tmp_path / "path_3_hops.svg").read_text()
    for name in ("Jesse Perez", "Grey Worm", "Tyrion Lannister", "Olenna Tyrell"):
        assert name in svg


def test_hops_note_text():
    import figure_data as fd
    note = make_figures.hops_note(fd.load_users(), fd.load_follows())
    assert note == "Not reachable within 4 hops: 938 of 1,026 other users"
