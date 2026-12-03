"""Network graph page (app/pages/network.py) driven with AppTest and a fake db. No Neo4j needed."""

import json
import os
import re

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import db

PAGE = os.path.join(os.path.dirname(__file__), "..", "app", "pages", "network.py")


def shown(markdown):
    """What the browser displays for Markdown source: backslash escapes removed."""
    return re.sub(r"\\(.)", r"\1", markdown)

PEOPLE = {
    "jon_snow": ("Jon Snow", "Stark"), "samwell_tarly": ("Samwell Tarly", "Tarly"),
    "tormund": ("Tormund", ""), "arya_stark": ("Arya Stark", "Stark"),
    "hodor": ("Hodor", ""), "tyene_sand": ("Tyene Sand", "Martell"),
}


def summary(u):
    return {"username": u, "name": PEOPLE[u][0], "house": PEOPLE[u][1]}


def graph(me, edges):
    ids = {me} | {e[0] for e in edges} | {e[1] for e in edges}
    return {"nodes": [{"id": u, "name": PEOPLE[u][0], "house": PEOPLE[u][1], "isMe": u == me} for u in sorted(ids)],
            "edges": [{"source": a, "target": b, "type": t, "count": c} for a, b, t, c in edges]}


JON_EDGES = [  # a small slice of jon_snow's real neighborhood shape
    ("jon_snow", "samwell_tarly", "FOLLOWS", 1),
    ("arya_stark", "jon_snow", "FOLLOWS", 1),
    ("jon_snow", "arya_stark", "MENTIONED", 4),
    ("jon_snow", "tormund", "CO_PRESENT", 42),
    ("samwell_tarly", "tormund", "CO_PRESENT", 20),
]


@pytest.fixture
def fake_db(monkeypatch):
    calls = []

    def get_network(username, season=8, limit=50, min_count=15):
        calls.append((username, season, limit))
        if username == "tyene_sand":
            return graph("tyene_sand", [])                   # no links in early seasons
        if username not in PEOPLE:
            return {"nodes": [], "edges": []}               # unknown user
        return graph(username, JON_EDGES if username == "jon_snow" else [(username, "jon_snow", "FOLLOWS", 1)])

    monkeypatch.setattr(db, "get_all_users", lambda limit=None, offset=0: [summary(u) for u in sorted(PEOPLE)])
    monkeypatch.setattr(db, "get_user", lambda u: {**summary(u), "email": "", "bio": ""} if u in PEOPLE else None)
    monkeypatch.setattr(db, "get_network", get_network)
    st.cache_data.clear()
    yield calls
    st.cache_data.clear()


def run(me="jon_snow"):
    at = AppTest.from_file(PAGE, default_timeout=10)
    if me:
        at.session_state["username"] = me
    at.run()
    assert not at.exception, at.exception
    return at


def srcdoc(at):
    frames = at.get("iframe")
    return frames[0].proto.srcdoc if frames else None


def test_defaults(fake_db):
    at = run()
    assert at.title[0].value == "Network graph"
    assert at.selectbox(key="net_who").value == "jon_snow"
    assert fake_db[-1] == ("jon_snow", 8, 29)            # People shown counts you too: 29 neighbors + you
    assert at.get("button_group")[0].value == ["Follows", "Mentions"]
    html = srcdoc(at)
    assert html and "Samwell Tarly" in html and "Arya Stark" in html
    assert '"opacity": 0.35' not in html and "Tormund" not in html   # scenes off, so tormund is dropped


def test_season_and_people_sliders_pass_through(fake_db):
    at = run()
    at.slider(key="net_season").set_value(3)
    at.slider(key="net_limit").set_value(10).run()
    assert fake_db[-1] == ("jon_snow", 3, 9)


def test_scenes_toggle_adds_scene_links(fake_db):
    at = run()
    at.get("button_group")[0].set_value(["Follows", "Mentions", "Shared scenes"]).run()
    html = srcdoc(at)
    assert '"opacity": 0.35' in html and "Tormund" in html


def test_pick_another_user(fake_db):
    at = run()
    at.selectbox(key="net_who").set_value("hodor").run()
    assert fake_db[-1][0] == "hodor"


def test_no_links_shows_info(fake_db):
    at = run(me="tyene_sand")
    assert at.info[0].value.startswith("No links to show for Tyene Sand in season 8")
    assert srcdoc(at) is None


def test_unknown_user_errors(fake_db, monkeypatch):
    at = run()
    monkeypatch.setattr(db, "get_network", lambda *a, **k: {"nodes": [], "edges": []})
    st.cache_data.clear()                                     # a deleted account shows once the 60 s cache expires
    at.run()
    assert shown(at.error[0].value) == "User not found: @jon_snow"
    assert srcdoc(at) is None


def test_network_defaults_to_new_signup(fake_db, monkeypatch):
    # a new sign-up isn't in the cached picker list yet and has no links, only their own node
    monkeypatch.setattr(db, "get_user", lambda u: (
        {"username": "new_user", "name": "New User", "house": "", "email": "", "bio": ""}
        if u == "new_user" else {**summary(u), "email": "", "bio": ""}))
    real_get_network = db.get_network
    monkeypatch.setattr(db, "get_network", lambda username, *a, **k: (
        {"nodes": [{"id": "new_user", "name": "New User", "house": "", "isMe": True}], "edges": []}
        if username == "new_user" else real_get_network(username, *a, **k)))
    at = run(me="new_user")
    assert at.selectbox(key="net_who").value == "new_user"
    assert not at.error
    assert at.info[0].value.startswith("No links to show for New User")


def test_counts_caption(fake_db):
    at = run()
    captions = " ".join(c.value for c in at.caption)
    assert "3 people · 2 follows · 1 mention" in captions      # jon, samwell, arya; scenes hidden
    at.get("button_group")[0].set_value(["Follows", "Mentions", "Shared scenes"]).run()
    captions = " ".join(c.value for c in at.caption)
    assert "4 people · 2 follows · 1 mention · 2 shared-scene links" in captions


def test_legend_shown(fake_db):
    at = run()
    assert any("Shared scenes" in h.proto.body for h in at.get("html"))


def test_markdown_in_names_is_shown_literally(fake_db, monkeypatch):
    monkeypatch.setitem(PEOPLE, "tyene_sand", ("![x](http://h/p.png)", ""))
    at = run(me="tyene_sand")
    assert "![x](" not in at.info[0].value
    assert shown(at.info[0].value).startswith("No links to show for ![x](http://h/p.png) in season 8")


def test_cleared_picker_prompts(fake_db):
    at = run()
    at.selectbox(key="net_who").set_value(None).run()
    assert at.info[0].value == "Pick someone to see their network."
    assert srcdoc(at) is None


def test_network_data_cached(fake_db):
    at = run()
    at.run()
    assert len(fake_db) == 1                                  # second run reused the cached get_network


def test_legend_above_graph(fake_db):
    at = run()
    types = [e.type for e in at.main]
    assert types.index("html") < types.index("iframe")


def test_logged_in_user_highlighted_in_someone_elses_network(fake_db):
    at = run(me="arya_stark")
    at.selectbox(key="net_who").set_value("jon_snow").run()
    html = srcdoc(at)
    nodes = json.loads(re.search(r"nodes = new vis\.DataSet\((.*?)\);", html, re.S).group(1))
    arya = next(n for n in nodes if n["id"] == "arya_stark")
    assert arya["color"] == "#3b5bdb" and "(you)" in arya["title"]
    assert any("You" in h.proto.body for h in at.get("html"))     # legend explains the blue node


def test_legend_has_no_you_when_you_are_not_drawn(fake_db):
    at = run(me="arya_stark")
    at.selectbox(key="net_who").set_value("hodor").run()       # hodor's graph: hodor -> jon_snow only
    assert not any("You" in h.proto.body for h in at.get("html"))


def test_logged_out_page_stops(fake_db):
    # nobody logged in: no picker and no network query, same as the other pages
    at = run(me=None)
    assert [w.value for w in at.warning] == ["Log in first."]
    assert not at.selectbox
    assert fake_db == []
