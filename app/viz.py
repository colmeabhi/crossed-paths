"""
Drawing helpers for ENCORE pages. Pure functions: they take what db.py returns
and give back a DOT string, a DataFrame or an HTML string. No Cypher, no Streamlit.

  path_dot(path)                 UC-13  Graphviz chain A -> B -> C      (st.graphviz_chart)
  mutuals_dot(a, b, users)       UC-8   A and B pointing at shared follows (st.graphviz_chart)
  popular_chart_data(rows)       UC-12  DataFrame for a horizontal bar   (st.bar_chart / altair)
  network_html(data)             extra  pyvis HTML for get_network()     (st.components.v1.html)
"""

import html

import pandas as pd

# ---------------- colors ----------------

# Only ~80 of 577 characters have a house; synthetic and app users never do.
HOUSE_COLORS = {
    "Stark": "#7f8c8d",
    "Lannister": "#c0392b",
    "Baratheon": "#d4ac0d",
    "Targaryen": "#2c3e50",
    "Martell": "#e67e22",
    "Frey": "#5d6d7e",
    "Greyjoy": "#1a5276",
    "Tyrell": "#27ae60",
    "Tully": "#2e86c1",
    "Mormont": "#145a32",
    "Bolton": "#922b21",
    "Arryn": "#5dade2",
    "Umber": "#6e2c00",
    "Tarly": "#7d3c98",
}

# Fallback when there's no house, by user `source` (see pipeline/load_db.py).
SOURCE_COLORS = {
    "dataset": "#b2babb",     # a character with no known house
    "synthetic": "#a9cce3",   # Faker-generated user
    "app": "#a3e4d7",         # someone who signed up in the app
}
DEFAULT_COLOR = "#d5d8dc"
ME_COLOR = "#3b5bdb"

EDGE_STYLES = {
    "FOLLOWS": {"color": "#7d3c98", "dashes": False, "arrows": "to"},
    "CO_PRESENT": {"color": "#2e86c1", "dashes": False, "arrows": ""},
    "MENTIONED": {"color": "#e67e22", "dashes": True, "arrows": "to"},
}


def node_color(house="", source=None):
    """House color, else a color for the user's source, else neutral gray."""
    if house in HOUSE_COLORS:
        return HOUSE_COLORS[house]
    return SOURCE_COLORS.get(source, DEFAULT_COLOR)


def text_color(fill):
    """Black or white text, whichever reads better on `fill` (#rrggbb)."""
    r, g, b = (int(fill[i:i + 2], 16) for i in (1, 3, 5))
    return "#000000" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


# ---------------- Graphviz (DOT) ----------------

def dot_escape(text):
    """Make text safe inside a double-quoted DOT string."""
    return (str(text).replace("\\", "\\\\").replace('"', '\\"')
            .replace("\r", " ").replace("\n", "\\n"))


def _dot_node(node_id, user, shape="box"):
    fill = node_color(user.get("house", ""), user.get("source"))
    label = dot_escape(user.get("name") or user.get("username", ""))
    house = user.get("house", "")
    tip = dot_escape(f"@{user.get('username', '')}" + (f" · House {house}" if house else ""))
    return (f'  "{dot_escape(node_id)}" [label="{label}", tooltip="{tip}", shape={shape}, '
            f'style="rounded,filled", fillcolor="{fill}", fontcolor="{text_color(fill)}"];')


_DOT_HEADER = [
    '  node [fontname="Helvetica"];',
    '  edge [fontname="Helvetica", fontsize=10, color="#7d3c98", fontcolor="#555555"];',
]


def path_dot(path):
    """UC-13. Left-to-right chain of names from db.get_path(...)["path"], arrows labeled "follows"."""
    lines = ["digraph path {", "  rankdir=LR;", *_DOT_HEADER]
    for i, u in enumerate(path):
        lines.append(_dot_node(f"n{i}", u))
    for i in range(len(path) - 1):
        lines.append(f'  "n{i}" -> "n{i + 1}" [label="follows"];')
    lines.append("}")
    return "\n".join(lines)


def mutuals_dot(a, b, users, cap=15):
    """UC-8. User `a` on the left, `b` on the right, people both follow in the middle.

    `a` and `b` are user summaries (or get_user dicts); `users` is db.get_mutuals(a, b).
    Shows at most `cap` people, plus a "+N more" node for the rest.
    """
    shown, extra = users[:cap], max(0, len(users) - cap)
    lines = ["digraph mutuals {", "  rankdir=LR;", "  nodesep=0.15;", *_DOT_HEADER,
             _dot_node("a", a, shape="ellipse"), _dot_node("b", b, shape="ellipse")]
    middle = []
    for i, u in enumerate(shown):
        lines.append(_dot_node(f"m{i}", u))
        middle.append(f"m{i}")
    if extra:
        lines.append(f'  "more" [label="+{extra} more", shape=plaintext, fontcolor="#555555"];')
        middle.append("more")
    for m in middle:
        dashed = ", style=dashed" if m == "more" else ""
        lines.append(f'  "a" -> "{m}" [arrowhead=normal{dashed}];')
        # Written m -> b with dir=back: B ranks to the right, but the arrow still points b → m.
        lines.append(f'  "{m}" -> "b" [dir=back{dashed}];')
    if not middle:
        lines.append('  "none" [label="no one in common", shape=plaintext, fontcolor="#555555"];')
        lines.append('  "a" -> "none" [style=invis]; "none" -> "b" [style=invis];')
    lines.append("}")
    return "\n".join(lines)


# ---------------- charts ----------------

def popular_chart_data(rows):
    """UC-12. db.get_popular(...) rows → DataFrame [label, username, name, house, followers], highest first.

    `label` is "Name (@username)" so two people with the same name stay separate bars.
    For a horizontal bar: st.bar_chart(df, x="label", y="followers", horizontal=True, sort="-followers").
    """
    df = pd.DataFrame(rows, columns=["username", "name", "house", "followers"])
    df["label"] = df["name"] + " (@" + df["username"] + ")"
    df = df.sort_values(["followers", "name"], ascending=[False, True], kind="stable").reset_index(drop=True)
    return df[["label", "username", "name", "house", "followers"]]


# ---------------- network (pyvis) ----------------

def network_html(data, height="600px"):
    """db.get_network(...) output → standalone HTML for st.components.v1.html(html, height=...).

    FOLLOWS = purple arrows, CO_PRESENT = blue lines (thicker = more shared scenes),
    MENTIONED = orange dashed arrows. Hover a node for name and house.
    """
    from pyvis.network import Network   # imported here so pages that only need DOT stay light

    net = Network(height=height, width="100%", directed=True, cdn_resources="in_line", bgcolor="#ffffff")
    net.toggle_physics(True)
    ids = set()
    for n in data.get("nodes", []):
        house = n.get("house", "")
        tip = n["name"] + (f"\nHouse {house}" if house else "") + f"\n@{n['id']}"
        color = ME_COLOR if n.get("isMe") else node_color(house, n.get("source"))
        net.add_node(n["id"], label=n["name"], title=tip, color=color,
                     size=28 if n.get("isMe") else 16, borderWidth=3 if n.get("isMe") else 1)
        ids.add(n["id"])
    for e in data.get("edges", []):
        if e["source"] not in ids or e["target"] not in ids:
            continue
        style = EDGE_STYLES.get(e["type"], {"color": DEFAULT_COLOR, "dashes": False, "arrows": ""})
        count = e.get("count", 1)
        net.add_edge(e["source"], e["target"], color=style["color"], dashes=style["dashes"],
                     arrows=style["arrows"], title=f"{e['type']} ({count})",
                     width=1 + min(count, 50) / 10 if e["type"] == "CO_PRESENT" else 1.5)
    return net.generate_html(notebook=False)
