"""
Build the report figures from data/csv into report/figures/ (PNG at 2x and SVG).

    uv run python report/make_figures.py [--out DIR]

Path diagrams and the schema need Graphviz's `dot` program (Windows: winget install Graphviz.Graphviz;
macOS: brew install graphviz). Without it they are skipped and the charts are still written. Output is
byte-identical across runs on one machine.
"""

import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# lets this script import figure_data (same folder) and viz (app/) no matter where it's run from
sys.path[:0] = [p for p in (HERE, os.path.join(os.path.dirname(HERE), "app")) if p not in sys.path]

import matplotlib  # noqa: E402

matplotlib.use("Agg")   # draw straight to files, no window (works on any machine, even without a screen)
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402

import figure_data as fd  # noqa: E402
import viz  # noqa: E402

FIGURES_DIR = os.path.join(HERE, "figures")

# dataviz reference palette: one series = slot 1, text inks, recessive grid
BAR = "#257de0"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"
WIDTH_IN = 6.5          # report column width
DPI = 200               # ~2x for a 650px-wide image

plt.rcParams.update({
    "font.family": "DejaVu Sans",    # ships with matplotlib, so every machine renders the same
    "font.size": 10,
    "text.color": TEXT, "axes.labelcolor": TEXT_2,
    "xtick.color": TEXT_2, "ytick.color": TEXT,
    "axes.edgecolor": "#bbbbbb",
    "svg.fonttype": "path",          # text as outlines: looks identical in Docs/Word without the font
    "svg.hashsalt": "encore",        # stable ids -> stable SVG bytes
})


def _save(fig, out_dir, name):
    """Save a chart as <name>.png and <name>.svg and return both file names.

    The metadata=None bits leave out the date and version stamps, so rerunning gives the same files
    and git doesn't see a change every time.
    """
    fig.savefig(os.path.join(out_dir, name + ".png"), dpi=DPI, bbox_inches="tight",
                facecolor="white", metadata={"Software": None})
    fig.savefig(os.path.join(out_dir, name + ".svg"), bbox_inches="tight",
                facecolor="white", metadata={"Date": None, "Creator": None})
    plt.close(fig)
    return [name + ".png", name + ".svg"]


def _hbar(labels, values, xlabel):
    """Horizontal single-series bar chart, largest at the top, value printed past each bar end."""
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 0.42 * len(labels) + 0.8))
    y = range(len(labels))
    ax.barh(y, values, height=0.6, color=BAR, zorder=2)
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()                       # first item at the top instead of the bottom
    pad = max(values) * 0.01                # small gap between the bar and its number
    for i, v in enumerate(values):
        ax.text(v + pad, i, f"{v:,}", va="center", ha="left", color=TEXT, fontsize=9)
    ax.set_xlim(0, max(values) * 1.12)
    ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    _tidy(ax, "x")
    ax.set_xlabel(xlabel)
    return fig, ax


def _tidy(ax, grid_axis):
    """Cleaner look: no top/right border, light grid lines behind the bars, no tick marks."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8, zorder=0)
    ax.tick_params(length=0)


def dataset_nodes(out_dir):
    """Bar chart: characters, synthetic users and locations."""
    counts = fd.node_counts()
    fig, _ = _hbar([k for k, _ in counts], [v for _, v in counts], "Nodes")
    return _save(fig, out_dir, "dataset_nodes")


def dataset_relationships(out_dir):
    """Bar chart: how many of each relationship type."""
    counts = fd.relationship_counts()
    fig, _ = _hbar([k for k, _ in counts], [v for _, v in counts], "Relationships")
    return _save(fig, out_dir, "dataset_relationships")


def most_followed(out_dir, users, follows):
    """Bar chart: the 10 most-followed users (UC-12), with their house in parentheses."""
    df = viz.popular_chart_data(fd.top_followed(users, follows))
    labels = [f"{n} ({h})" if h else n for n, h in zip(df["name"], df["house"])]
    fig, _ = _hbar(labels, [int(v) for v in df["followers"]], "Followers")
    return _save(fig, out_dir, "most_followed")


def hops_note(users, follows, start="jon_snow"):
    """The line printed under the hops chart."""
    others = len(users) - 1
    unreachable = others - sum(fd.hop_counts(follows, start).values())
    return f"Not reachable within {fd.MAX_HOPS} hops: {unreachable:,} of {others:,} other users"


def hops_from(out_dir, users, follows, start="jon_snow"):
    """Bar chart: how many people `start` can reach in exactly 1, 2, 3 and 4 follows (UC-13)."""
    counts = fd.hop_counts(follows, start)
    labels = [f"{h} hop{'' if h == 1 else 's'}" for h in counts]
    values = list(counts.values())
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 3.4))
    ax.bar(labels, values, width=0.6, color=BAR, zorder=2)
    for i, v in enumerate(values):
        ax.text(i, v + max(values) * 0.02, f"{v:,}", ha="center", va="bottom", color=TEXT, fontsize=9)
    ax.set_ylim(0, max(values) * 1.15)
    ax.set_ylabel(f"Users that many follows from {users[start]['name']}")
    _tidy(ax, "y")
    fig.text(0.5, -0.04, hops_note(users, follows, start), ha="center", va="top", color=TEXT_2, fontsize=9)
    return _save(fig, out_dir, f"hops_from_{start}")


def _render_dot(dot, name, out_dir, dot_cmd):
    """DOT source -> <name>.png (2x) and <name>.svg via Graphviz. Raises FileNotFoundError without dot."""
    written = []
    for fmt, extra in (("png", ["-Gdpi=192"]), ("svg", [])):     # 192 dpi = 2x so the PNG stays sharp
        out = os.path.join(out_dir, f"{name}.{fmt}")
        # runs the dot program and feeds it the diagram text
        subprocess.run([dot_cmd, f"-T{fmt}", *extra, "-o", out], input=dot.encode(), check=True)
        written.append(f"{name}.{fmt}")
    return written


def path_diagrams(out_dir, users, follows, dot_cmd="dot"):
    """The three UC-13 example chains (2, 3 and 4 hops), drawn the same way the app draws them."""
    written = []
    for chain in fd.EXAMPLE_CHAINS:
        fd.check_chain(follows, chain)                       # never draw a path that isn't real
        dot = viz.path_dot([{k: users[u][k] for k in ("username", "name", "house")} for u in chain])
        written += _render_dot(dot, f"path_{len(chain) - 1}_hops", out_dir, dot_cmd)
    return written


USER_PROPS = ["username (unique)", "name", "email", "bio", "passwordHash (bcrypt)", "house",
              "source", "isCharacter"]
NEUTRAL = "#666666"


def _box(title, props):
    """A node box for the schema: the label on top, one property per row (Graphviz HTML table)."""
    rows = "".join(f'<TR><TD ALIGN="LEFT">{p}</TD></TR>' for p in props)
    return (f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" COLOR="#bbbbbb">'
            f'<TR><TD BGCOLOR="#eef3fb"><B>{title}</B></TD></TR>{rows}</TABLE>>')


def schema_dot():
    """Graph schema for report section B (from docs/data-model.md), as Graphviz DOT."""
    s = viz.EDGE_STYLES
    edges = [  # (from, to, label, color, style, arrowhead)
        ("u1", "u2", "FOLLOWS {since | sinceSeason}", s["FOLLOWS"]["color"], "solid", "normal"),
        ("u1", "u2", "MENTIONED {count}", s["MENTIONED"]["color"], "dashed", "normal"),
        ("u1", "u2", "CO_PRESENT {count, firstSeason}", s["CO_PRESENT"]["color"], "solid", "none"),
        ("u1", "u2", "FAMILY {type}", NEUTRAL, "solid", "normal"),
        ("u1", "loc", "WAS_AT {count, firstSeason}", NEUTRAL, "solid", "normal"),
    ]
    lines = ["digraph schema {", "  rankdir=LR; nodesep=0.6; ranksep=1.6;",
             '  node [shape=plaintext, fontname="Helvetica", fontsize=11];',
             '  edge [fontname="Helvetica", fontsize=10, fontcolor="#191919", penwidth=1.6];',
             f'  u1 [label={_box(":User", USER_PROPS)}];',
             f'  u2 [label={_box(":User", ["(same properties)"])}];',
             f'  loc [label={_box(":Location", ["name (unique)"])}];']
    for a, b, label, color, style, head in edges:
        lines.append(f'  {a} -> {b} [label="{viz.dot_escape(label)}", color="{color}", style={style}, '
                     f'arrowhead={head}];')
    lines.append("}")
    return "\n".join(lines)


def main(out_dir=FIGURES_DIR, dot_cmd="dot"):
    """Build every figure into out_dir and return the file names. dot_cmd is only changed by tests."""
    out_dir = os.fspath(out_dir)
    users, follows = fd.load_users(), fd.load_follows()
    for chain in fd.EXAMPLE_CHAINS:          # fail before touching any file, never leave a half-updated set
        fd.check_chain(follows, chain)
    os.makedirs(out_dir, exist_ok=True)
    written = dataset_nodes(out_dir) + dataset_relationships(out_dir)
    written += most_followed(out_dir, users, follows) + hops_from(out_dir, users, follows)
    try:                                     # these two need Graphviz; the charts above don't
        written += path_diagrams(out_dir, users, follows, dot_cmd)
        written += _render_dot(schema_dot(), "schema", out_dir, dot_cmd)
    except FileNotFoundError:
        print(
            "Skipping path diagrams and schema: Graphviz 'dot' not found "
            "(Windows: winget install Graphviz.Graphviz; macOS: brew install graphviz)"
        )
    written.sort()
    for name in written:
        print(os.path.join(out_dir, name))
    return written


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--out", default=FIGURES_DIR, help="output folder (default: report/figures)")
    main(parser.parse_args().out)
