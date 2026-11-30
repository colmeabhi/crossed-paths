"""viz.py tests: pure helpers, no database needed.

Fixtures are real directed follow paths from the loaded graph (checked by the team in Neo4j),
so the DOT output matches what the UC-13 page draws.
"""

import re

import pytest

import viz


def u(username, name, house=""):
    return {"username": username, "name": name, "house": house}


HOT_PIE, GENDRY = u("hot_pie", "Hot Pie"), u("gendry", "Gendry", "Baratheon")
JON = u("jon_snow", "Jon Snow", "Stark")
JESSE = u("jesse_perez", "Jesse Perez")
GREY_WORM, TYRION = u("grey_worm", "Grey Worm"), u("tyrion_lannister", "Tyrion Lannister", "Lannister")
OLENNA = u("olenna_tyrell", "Olenna Tyrell", "Tyrell")

# db.get_path return values
PATH_2 = [HOT_PIE, GENDRY, JON]                      # hot_pie -> jon_snow = 2
PATH_3 = [JESSE, GREY_WORM, TYRION, OLENNA]          # jesse_perez -> olenna_tyrell = 3


def edges(dot):
    return re.findall(r'"(\w+)" -> "(\w+)"', dot)


# ---------------- path_dot (UC-13) ----------------

def test_path_dot_three_hops_is_a_left_to_right_chain():
    dot = viz.path_dot(PATH_3)
    assert dot.startswith("digraph") and dot.rstrip().endswith("}")
    assert "rankdir=LR" in dot
    assert edges(dot) == [("n0", "n1"), ("n1", "n2"), ("n2", "n3")]
    assert dot.count('label="follows"') == 3
    names = re.findall(r'label="([^"]+)", tooltip', dot)
    assert names == ["Jesse Perez", "Grey Worm", "Tyrion Lannister", "Olenna Tyrell"]


def test_path_dot_single_user_has_no_edges():
    dot = viz.path_dot([JON])
    assert edges(dot) == [] and 'label="Jon Snow"' in dot


def test_path_dot_colors_by_house():
    dot = viz.path_dot(PATH_2)
    assert f'fillcolor="{viz.HOUSE_COLORS["Baratheon"]}"' in dot
    assert f'fillcolor="{viz.HOUSE_COLORS["Stark"]}"' in dot


# ---------------- escaping ----------------

def test_dot_escape_quotes_backslashes_newlines():
    assert viz.dot_escape('Say "hi"') == 'Say \\"hi\\"'
    assert viz.dot_escape("a\\b") == "a\\\\b"
    assert viz.dot_escape("two\nlines") == "two\\nlines"


def test_path_dot_escapes_labels():
    dot = viz.path_dot([u("x", 'The "Mad" King\\'), JON])
    assert 'label="The \\"Mad\\" King\\\\"' in dot
    # every quote that isn't escaped must be part of a balanced attribute pair
    for line in dot.splitlines():
        assert line.replace('\\\\', '').replace('\\"', '').count('"') % 2 == 0


# ---------------- mutuals_dot (UC-8) ----------------

def test_mutuals_dot_caps_and_adds_more_node():
    shared = [u(f"user{i}", f"User {i}") for i in range(20)]
    dot = viz.mutuals_dot(JON, TYRION, shared, cap=15)
    middle = {m for a, m in edges(dot) if a == "a"}
    assert len(middle) == 16 and "more" in middle
    assert 'label="+5 more"' in dot
    assert ("more", "b") in edges(dot)
    assert 'label="User 14"' in dot and 'label="User 15"' not in dot


def test_mutuals_dot_both_sides_point_at_every_shared_user():
    dot = viz.mutuals_dot(JON, TYRION, [GENDRY, HOT_PIE])
    assert set(edges(dot)) == {("a", "m0"), ("m0", "b"), ("a", "m1"), ("m1", "b")}
    assert dot.count("dir=back") == 2          # b's arrows point at the middle, b sits on the right
    assert "more" not in dot


def test_mutuals_dot_no_cap_needed_and_empty():
    assert "more" not in viz.mutuals_dot(JON, TYRION, [GENDRY] * 15)
    assert "no one in common" in viz.mutuals_dot(JON, TYRION, [])


# ---------------- colors ----------------

def test_node_color_house_then_source_then_default():
    assert viz.node_color("Stark") == viz.HOUSE_COLORS["Stark"]
    assert viz.node_color("Stark", "synthetic") == viz.HOUSE_COLORS["Stark"]   # house wins
    assert viz.node_color("", "synthetic") == viz.SOURCE_COLORS["synthetic"]
    assert viz.node_color("", "dataset") == viz.SOURCE_COLORS["dataset"]
    assert viz.node_color("", "app") == viz.SOURCE_COLORS["app"]
    assert viz.node_color("") == viz.DEFAULT_COLOR
    assert viz.node_color("House Nobody") == viz.DEFAULT_COLOR


def test_every_house_in_the_dataset_has_a_color():
    houses = {"Stark", "Lannister", "Baratheon", "Targaryen", "Martell", "Frey", "Greyjoy",
              "Tyrell", "Tully", "Mormont", "Bolton", "Arryn", "Umber", "Tarly"}
    assert houses <= set(viz.HOUSE_COLORS)
    assert len(set(viz.HOUSE_COLORS.values())) == len(viz.HOUSE_COLORS)   # no two houses share a color


def test_text_color_contrasts():
    assert viz.text_color("#ffffff") == "#000000"
    assert viz.text_color("#000000") == "#ffffff"


# ---------------- popular_chart_data (UC-12) ----------------

def test_popular_chart_data_sorted_highest_first():
    rows = [  # shape of db.get_popular
        {"username": "tyrion_lannister", "name": "Tyrion Lannister", "house": "Lannister", "followers": 40},
        {"username": "jon_snow", "name": "Jon Snow", "house": "Stark", "followers": 55},
        {"username": "hodor", "name": "Hodor", "house": "", "followers": 40},
    ]
    df = viz.popular_chart_data(rows)
    assert list(df["username"]) == ["jon_snow", "hodor", "tyrion_lannister"]   # ties broken by name
    assert list(df["followers"]) == [55, 40, 40]
    assert df.loc[0, "label"] == "Jon Snow (@jon_snow)"
    assert list(df.columns) == ["label", "username", "name", "house", "followers"]


def test_popular_chart_data_empty():
    df = viz.popular_chart_data([])
    assert len(df) == 0 and "followers" in df.columns


# ---------------- network_html (get_network) ----------------

NETWORK = {  # shape of db.get_network("jon_snow")
    "nodes": [
        {"id": "jon_snow", "name": "Jon Snow", "house": "Stark", "isMe": True},
        {"id": "samwell_tarly", "name": "Samwell Tarly", "house": "Tarly", "isMe": False},
        {"id": "tormund", "name": 'Tormund "Giantsbane"', "house": "", "isMe": False},
    ],
    "edges": [
        {"source": "jon_snow", "target": "samwell_tarly", "type": "FOLLOWS", "count": 1},
        {"source": "jon_snow", "target": "tormund", "type": "CO_PRESENT", "count": 42},
        {"source": "tormund", "target": "jon_snow", "type": "MENTIONED", "count": 7},
        {"source": "jon_snow", "target": "not_in_nodes", "type": "FOLLOWS", "count": 1},
    ],
}


@pytest.fixture(scope="module")
def net_html():
    return viz.network_html(NETWORK, height="500px")


def test_network_html_is_a_page_with_all_nodes(net_html):
    assert net_html.lstrip().lower().startswith("<html") or "<!doctype html" in net_html.lower()
    assert "500px" in net_html
    for name in ("Jon Snow", "Samwell Tarly", "Tormund"):
        assert name in net_html
    assert "House Stark" in net_html            # tooltip


def test_network_html_styles_edge_types(net_html):
    assert viz.EDGE_STYLES["FOLLOWS"]["color"] in net_html
    assert viz.EDGE_STYLES["CO_PRESENT"]["color"] in net_html
    assert viz.EDGE_STYLES["MENTIONED"]["color"] in net_html
    assert '"dashes": true' in net_html
    assert viz.ME_COLOR in net_html


def test_network_html_skips_edges_to_unknown_nodes(net_html):
    assert "not_in_nodes" not in net_html


def test_network_html_empty_graph():
    assert "<html" in viz.network_html({"nodes": [], "edges": []}).lower()


# ---------------- filter_network, scene styling, legend ----------------

def _vis_edges(html):
    import json
    return json.loads(re.search(r"edges = new vis\.DataSet\((.*?)\);", html, re.S).group(1))


def test_filter_network_keeps_only_chosen_types():
    out = viz.filter_network(NETWORK, {"FOLLOWS"})
    assert [e["type"] for e in out["edges"]] == ["FOLLOWS"]


def test_filter_network_drops_isolated_keeps_me():
    assert {n["id"] for n in viz.filter_network(NETWORK, {"FOLLOWS"})["nodes"]} == {"jon_snow", "samwell_tarly"}
    alone = viz.filter_network(NETWORK, set())
    assert {n["id"] for n in alone["nodes"]} == {"jon_snow"} and alone["edges"] == []


def test_filter_network_does_not_mutate():
    before = len(NETWORK["edges"]), len(NETWORK["nodes"])
    viz.filter_network(NETWORK, {"FOLLOWS"})
    assert (len(NETWORK["edges"]), len(NETWORK["nodes"])) == before


def test_scene_links_are_light_and_thin():
    scene = [e for e in _vis_edges(viz.network_html(NETWORK)) if e["title"].startswith("CO_PRESENT")]
    assert scene[0]["color"] == {"color": "#2e86c1", "opacity": 0.35}
    assert scene[0]["width"] <= 3
    big = {"nodes": NETWORK["nodes"],
           "edges": [{"source": "jon_snow", "target": "tormund", "type": "CO_PRESENT", "count": 500}]}
    assert _vis_edges(viz.network_html(big))[0]["width"] <= 3


def test_scene_links_get_thicker_with_more_shared_scenes():
    def width(count):
        data = {"nodes": NETWORK["nodes"],
                "edges": [{"source": "jon_snow", "target": "tormund", "type": "CO_PRESENT", "count": count}]}
        return _vis_edges(viz.network_html(data))[0]["width"]
    assert width(1) < width(15) < width(40)


def _vis_nodes(html):
    import json
    return {n["id"]: n for n in json.loads(re.search(r"nodes = new vis\.DataSet\((.*?)\);", html, re.S).group(1))}


def test_network_html_highlights_the_center_when_no_login_given(net_html):
    nodes = _vis_nodes(net_html)
    assert nodes["jon_snow"]["color"] == viz.ME_COLOR and nodes["jon_snow"]["borderWidth"] == 3
    assert nodes["samwell_tarly"]["color"] == viz.HOUSE_COLORS["Tarly"]


def test_network_html_highlights_the_logged_in_user_in_someone_elses_network():
    nodes = _vis_nodes(viz.network_html(NETWORK, me="samwell_tarly"))
    assert nodes["samwell_tarly"]["color"] == viz.ME_COLOR and nodes["samwell_tarly"]["borderWidth"] == 3
    assert "(you)" in nodes["samwell_tarly"]["title"]
    assert nodes["jon_snow"]["color"] == viz.HOUSE_COLORS["Stark"]      # whose network it is: house color,
    assert nodes["jon_snow"]["size"] > nodes["samwell_tarly"]["size"]   # but still drawn largest


def test_network_html_logged_in_user_not_in_graph():
    nodes = _vis_nodes(viz.network_html(NETWORK, me="arya_stark"))
    assert viz.ME_COLOR not in {n["color"] for n in nodes.values()}


def _vis_options(html):
    import json
    return json.loads(re.search(r"var options = (.*?);\n", html, re.S).group(1))


def test_network_physics_spreads_nodes(net_html):
    physics = _vis_options(net_html)["physics"]
    assert physics["solver"] == "forceAtlas2Based"
    assert physics["forceAtlas2Based"]["springLength"] == 140


def test_network_html_escapes_hostile_names():
    bad = {"nodes": [{"id": "x", "name": '</script><img src=x onerror="alert(1)">', "house": "", "isMe": True}],
           "edges": []}
    html = viz.network_html(bad)
    assert "</script><img" not in html
    assert "\\u003c/script\\u003e" in html


def test_network_legend_html():
    legend = viz.network_legend_html()
    for label in ("Follows", "Mentions", "Shared scenes"):
        assert label in legend
    for style in viz.EDGE_STYLES.values():
        assert style["color"] in legend
    assert "dashed" in legend
    assert "You" not in legend and viz.ME_COLOR not in legend


def test_network_legend_html_with_you():
    legend = viz.network_legend_html(show_me=True)
    assert "You" in legend and viz.ME_COLOR in legend


def test_network_legend_text_follows_the_theme():
    # st.html puts the legend on the page itself, so a fixed dark text color vanishes in dark mode
    legend = viz.network_legend_html(show_me=True)
    assert "#191919" not in legend
    assert legend.count("color:inherit") == 4             # You, Follows, Mentions, Shared scenes


@pytest.mark.parametrize("name", ['<img src=x data-href=1 onerror="document.body.dataset.pwned=1">', "Tyrion href Lannister"])
def test_network_html_never_uses_raw_html_tooltips(name):
    # pyvis switches to a template that does popup.innerHTML = title when any title contains "href"
    data = {"nodes": [{"id": "x", "name": name, "house": "", "isMe": True},
                      {"id": "y", "name": "Y", "house": "", "isMe": False}],
            "edges": [{"source": "x", "target": "y", "type": "FOLLOWS", "count": 1}]}
    assert "popup.innerHTML" not in viz.network_html(data)


def test_md_escape():
    out = viz.md_escape("![x](http://h/p.png) **b** :red[hi] $x$")
    for raw in ("![", "](", "**", ":red[", "$x$"):
        assert raw not in out, raw
    assert viz.md_escape("Jon Snow") == "Jon Snow"
