"""report/make_figures.py: writes every report figure as a PNG, reproducibly."""

import os
import shutil
import subprocess
import sys

import pytest

import figure_data as fd
import make_figures

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "report", "make_figures.py")

CHARTS = ["dataset_nodes", "dataset_relationships", "hops_from_jon_snow", "most_followed"]
PATHS = ["path_2_hops", "path_3_hops", "path_4_hops"]
DOT_FIGURES = PATHS + ["schema"]            # everything that needs Graphviz
needs_dot = pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz 'dot' not installed")


def files(names):
    return sorted(f"{n}.png" for n in names)


@needs_dot
def test_writes_all_figures(tmp_path):
    written = make_figures.main(tmp_path)
    assert written == files(CHARTS + DOT_FIGURES)
    for name in written:
        assert (tmp_path / name).read_bytes().startswith(b"\x89PNG")


def test_missing_dot_skips_paths_but_writes_charts(tmp_path, capsys):
    written = make_figures.main(tmp_path, dot_cmd="no-such-dot")
    assert written == files(CHARTS)
    assert not list(tmp_path.glob("path_*")) and not list(tmp_path.glob("schema.*"))
    out = capsys.readouterr().out
    assert "Skipping path diagrams and schema: Graphviz 'dot' not found" in out
    assert "winget install Graphviz.Graphviz" in out
    assert "brew install graphviz" in out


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


def test_path_figure_names_match_chain(tmp_path, monkeypatch):
    drawn = {}
    monkeypatch.setattr(make_figures, "_render_dot",
                        lambda dot, name, out_dir, dot_cmd: drawn.setdefault(name, dot) and [f"{name}.png"])
    make_figures.path_diagrams(tmp_path, fd.load_users(), fd.load_follows())
    for name in ("Jesse Perez", "Grey Worm", "Tyrion Lannister", "Olenna Tyrell"):
        assert name in drawn["path_3_hops"]


def test_most_followed_bars_are_ranked_with_house(tmp_path, monkeypatch):
    bars, real_hbar = {}, make_figures._hbar

    def spy(labels, values, xlabel):
        bars.update(labels=labels, values=values)
        return real_hbar(labels, values, xlabel)

    monkeypatch.setattr(make_figures, "_hbar", spy)
    users, follows = fd.load_users(), fd.load_follows()
    make_figures.most_followed(tmp_path, users, follows)
    top = fd.top_followed(users, follows)
    assert bars["values"] == [r["followers"] for r in top]
    assert bars["labels"] == [f"{r['name']} ({r['house']})" if r["house"] else r["name"] for r in top]


def test_hops_note_text():
    import figure_data as fd
    note = make_figures.hops_note(fd.load_users(), fd.load_follows())
    assert note == "Not reachable within 4 hops: 938 of 1,026 other users"


def test_broken_chain_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(fd, "EXAMPLE_CHAINS", [fd.EXAMPLE_CHAINS[0], ["hot_pie", "jon_snow"]])
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="hot_pie"):
        make_figures.main(out)
    assert not out.exists() or not any(out.iterdir())


def test_cli_runs_from_other_cwd(tmp_path):
    out = tmp_path / "out"
    run = subprocess.run([sys.executable, SCRIPT, "--out", str(out)], cwd=tmp_path, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    written = sorted(p.name for p in out.iterdir())
    printed = [os.path.basename(line) for line in run.stdout.splitlines() if line.startswith(str(out))]
    assert printed == written
    expected = CHARTS + (DOT_FIGURES if shutil.which("dot") else [])
    assert written == files(expected)


def test_schema_dot_has_every_type_and_label():
    dot = make_figures.schema_dot()
    for text in ("FOLLOWS", "CO_PRESENT", "MENTIONED", "FAMILY", "WAS_AT", ":User", ":Location",
                 "username (unique)", "passwordHash", "sinceSeason", "firstSeason"):
        assert text in dot, text
