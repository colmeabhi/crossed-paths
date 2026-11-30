"""
Drawing helpers for ENCORE pages. Pure functions: they take what db.py returns
and give back a DOT string, a DataFrame or an HTML string. No Cypher, no Streamlit.

  path_dot(path)                 UC-13  Graphviz chain A -> B -> C      (st.graphviz_chart)
  mutuals_dot(a, b, users)       UC-8   A and B pointing at shared follows (st.graphviz_chart)
  popular_chart_data(rows)       UC-12  DataFrame for a horizontal bar   (st.bar_chart / altair)
  network_html(data)             extra  pyvis HTML for get_network()     (st.iframe)

Pages call these with whatever db.py gave them and just display the result. Keeping the drawing
code here means it can be tested without Neo4j or a running app (see tests/test_viz.py).
"""

import html
import re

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
DEFAULT_COLOR = "#d5d8dc"   # no house and no known source
ME_COLOR = "#3b5bdb"        # the logged-in user on the network graph

# How each relationship type is drawn on the network graph (and in its legend)
EDGE_STYLES = {
    "FOLLOWS": {"color": "#7d3c98", "dashes": False, "arrows": "to"},
    "CO_PRESENT": {"color": "#2e86c1", "dashes": False, "arrows": ""},
    "MENTIONED": {"color": "#e67e22", "dashes": True, "arrows": "to"},
}
EDGE_LABELS = {"FOLLOWS": "Follows", "MENTIONED": "Mentions", "CO_PRESENT": "Shared scenes"}
SCENE_OPACITY = 0.35    # shared scenes are the most numerous links; fade them so follows stay readable


def node_color(house="", source=None):
    """House color, else a color for the user's source, else neutral gray."""
    if house in HOUSE_COLORS:
        return HOUSE_COLORS[house]
    return SOURCE_COLORS.get(source, DEFAULT_COLOR)


def text_color(fill):
    """Black or white text, whichever reads better on `fill` (#rrggbb)."""
    r, g, b = (int(fill[i:i + 2], 16) for i in (1, 3, 5))
    # perceived brightness (green counts most, blue least); light fill -> black text
    return "#000000" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


# ---------------- text ----------------

# Characters Markdown (or Streamlit) would treat as formatting. Anyone can sign up with any name,
# so a name like "**Bob**" or "![x](url)" has to show as plain text, not bold text or an image.
_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~$:])")


def md_escape(text):
    """Backslash-escape Markdown (and Streamlit's :color[] / $math$) so names show literally."""
    return _MD_SPECIAL.sub(r"\\\1", str(text))


# ---------------- Graphviz (DOT) ----------------

def dot_escape(text):
    """Make text safe inside a double-quoted DOT string."""
    return (str(text).replace("\\", "\\\\").replace('"', '\\"')
            .replace("\r", " ").replace("\n", "\\n"))


def _dot_node(node_id, user, shape="box"):
    """One person as a DOT node line: filled with their house color, name as the label and
    @username (plus house) as the hover tooltip."""
    fill = node_color(user.get("house", ""), user.get("source"))
    label = dot_escape(user.get("name") or user.get("username", ""))
    house = user.get("house", "")
    tip = dot_escape(f"@{user.get('username', '')}" + (f" · House {house}" if house else ""))
    return (f'  "{dot_escape(node_id)}" [label="{label}", tooltip="{tip}", shape={shape}, '
            f'style="rounded,filled", fillcolor="{fill}", fontcolor="{text_color(fill)}"];')


# Shared font and arrow style for every Graphviz diagram
_DOT_HEADER = [
    '  node [fontname="Helvetica"];',
    '  edge [fontname="Helvetica", fontsize=10, color="#7d3c98", fontcolor="#555555"];',
]


def path_dot(path):
    """UC-13. Left-to-right chain of names from db.get_path(...)["path"], arrows labeled "follows"."""
    lines = ["digraph path {", "  rankdir=LR;", *_DOT_HEADER]     # LR = left to right
    # ids are n0, n1, ... instead of usernames so odd characters in a username can't break the DOT
    for i, u in enumerate(path):
        lines.append(_dot_node(f"n{i}", u))
    for i in range(len(path) - 1):                                   # one arrow per follow in the chain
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
        # nobody in common: show a note between A and B (invisible edges keep it in the middle)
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
    # most followers first; same count -> alphabetical, so the order never changes between runs
    df = df.sort_values(["followers", "name"], ascending=[False, True], kind="stable").reset_index(drop=True)
    return df[["label", "username", "name", "house", "followers"]]


# ---------------- network (pyvis) ----------------

def filter_network(data, edge_types):
    """Keep only edges whose type is in edge_types (and whose ends are both nodes); drop people left
    with no edge, except "me".

    Returns a new {"nodes", "edges"} dict; `data` (db.get_network output) is not changed.
    """
    known = {n["id"] for n in data.get("nodes", [])}
    # keep the links of the chosen types (and only ones where both people are in the graph)
    edges = [dict(e) for e in data.get("edges", [])
             if e["type"] in edge_types and e["source"] in known and e["target"] in known]
    # then drop anyone who has no links left, so the graph doesn't fill up with loose dots
    linked = {e["source"] for e in edges} | {e["target"] for e in edges}
    nodes = [dict(n) for n in data.get("nodes", []) if n.get("isMe") or n["id"] in linked]
    return {"nodes": nodes, "edges": edges}


def network_html(data, height="600px", me=None):
    """db.get_network(...) output (optionally through filter_network) → standalone HTML.

    Show it with st.iframe(html, height=620). FOLLOWS = purple arrows, CO_PRESENT = faded blue
    lines (thicker = more shared scenes, max 3px), MENTIONED = orange dashed arrows.
    Hover a node for name and house. `me` is the logged-in username: that node is blue with a
    thick border. Without `me`, the person whose network it is (isMe) gets that look. Whose
    network it is (isMe) is always drawn largest.
    """
    from pyvis.network import Network   # imported here so pages that only need DOT stay light

    # in_line puts the vis.js library inside the HTML, so the graph works without internet
    net = Network(height=height, width="100%", directed=True, cdn_resources="in_line", bgcolor="#ffffff")
    # physics settings that spread people out instead of piling them in the middle
    net.force_atlas_2based(gravity=-60, central_gravity=0.01, spring_length=140, spring_strength=0.06, damping=0.6)
    # dark names with a white outline so they stay readable on top of the lines
    label_font = {"size": 16, "color": "#191919", "strokeWidth": 3, "strokeColor": "#ffffff"}
    ids = set()
    for n in data.get("nodes", []):
        house = n.get("house", "")
        # "you" = the logged-in user if we know who that is, otherwise whoever's network this is
        is_you = n["id"] == me if me else n.get("isMe")
        you = " (you)" if me and is_you else ""
        tip = n["name"] + you + (f"\nHouse {house}" if house else "") + f"\n@{n['id']}"
        # pyvis switches to a template that injects titles as raw HTML (popup.innerHTML) when any
        # title contains "href". Names come from sign-ups, so break that word with a zero-width space.
        tip = tip.replace("href", "hre\u200bf")
        color = ME_COLOR if is_you else node_color(house, n.get("source"))
        net.add_node(n["id"], label=n["name"], title=tip, color=color, font=label_font,
                     size=28 if n.get("isMe") else 16, borderWidth=3 if is_you else 1)
        ids.add(n["id"])
    for e in data.get("edges", []):
        if e["source"] not in ids or e["target"] not in ids:      # pyvis errors on links to missing people
            continue
        style = EDGE_STYLES.get(e["type"], {"color": DEFAULT_COLOR, "dashes": False, "arrows": ""})
        count = e.get("count", 1)
        if e["type"] == "CO_PRESENT":
            # more shared scenes -> thicker line: 1px for 1 scene up to 3px at 50+ scenes
            color, width = {"color": style["color"], "opacity": SCENE_OPACITY}, 1 + min(count, 50) / 25
        else:
            color, width = style["color"], 1.5
        net.add_edge(e["source"], e["target"], color=color, dashes=style["dashes"],
                     arrows=style["arrows"], title=f"{e['type']} ({count})", width=width)
    return net.generate_html(notebook=False)


def network_legend_html(show_me=False):
    """Static legend for the network graph's three link types (show with st.html).

    show_me adds a "You" swatch for the logged-in user's node.
    """
    items = []
    if show_me:
        items.append(
            f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:18px">'
            f'<span style="display:inline-block;width:14px;height:14px;border-radius:50%;'
            f'background:{ME_COLOR}"></span><span style="color:inherit">You</span></span>')
    for edge_type, text in EDGE_LABELS.items():
        style = EDGE_STYLES[edge_type]
        line = "dashed" if style["dashes"] else "solid"
        arrow = (f'<span style="color:{style["color"]};margin-left:-4px">&#9654;</span>'
                 if style["arrows"] else "")
        items.append(
            f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:18px">'
            f'<span style="display:inline-block;width:28px;border-top:3px {line} {style["color"]}"></span>'
            f'{arrow}<span style="color:inherit">{text}</span></span>')
    return '<div style="font-size:14px;line-height:2">' + "".join(items) + "</div>"
