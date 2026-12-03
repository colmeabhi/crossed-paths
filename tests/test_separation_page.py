"""UC-13 page (app/pages/separation.py) driven with Streamlit's AppTest and a fake db.

No Neo4j needed: get_all_users / get_user / get_path are replaced with an in-memory
version of real directed follow paths from the loaded graph.
"""

import os
import re

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import db

PAGE = os.path.join(os.path.dirname(__file__), "..", "app", "pages", "separation.py")


def shown(markdown):
    """What the browser displays for Markdown source: backslash escapes removed."""
    return re.sub(r"\\(.)", r"\1", markdown)

NAMES = {
    "hot_pie": ("Hot Pie", ""), "gendry": ("Gendry", "Baratheon"), "jon_snow": ("Jon Snow", "Stark"),
    "jesse_perez": ("Jesse Perez", ""), "grey_worm": ("Grey Worm", ""),
    "tyrion_lannister": ("Tyrion Lannister", "Lannister"), "olenna_tyrell": ("Olenna Tyrell", "Tyrell"),
    "tyene_sand": ("Tyene Sand", "Martell"), "jaime_lannister": ("Jaime Lannister", "Lannister"),
    "bran_stark": ("Bran Stark", "Stark"), "hodor": ("Hodor", ""),
    "allison_hill": ("Allison Hill", ""), "oberyn_martell": ("Oberyn Martell", "Martell"),
    "emily_bennett": ("Emily Bennett", ""), "bryan_gomez": ("Bryan Gomez", ""),
}
PATHS = {  # shortest directed paths (None = nothing within 4 hops)
    ("hot_pie", "jon_snow"): ["hot_pie", "gendry", "jon_snow"],
    ("jesse_perez", "olenna_tyrell"): ["jesse_perez", "grey_worm", "tyrion_lannister", "olenna_tyrell"],
    ("tyene_sand", "hodor"): ["tyene_sand", "jaime_lannister", "jon_snow", "bran_stark", "hodor"],
    ("allison_hill", "tyrion_lannister"): ["allison_hill", "oberyn_martell", "tyrion_lannister"],
}


def summary(username):
    name, house = NAMES[username]
    return {"username": username, "name": name, "house": house}


def fake_get_user(username):
    return {**summary(username), "email": "", "bio": "", "followers": 0, "following": 0} if username in NAMES else None


def fake_get_path(a, b, max_hops=4):
    if a not in NAMES or b not in NAMES:
        return None
    if a == b:
        return {"degrees": 0, "path": [summary(a)]}
    p = PATHS.get((a, b))
    return {"degrees": len(p) - 1, "path": [summary(x) for x in p]} if p and len(p) - 1 <= max_hops else None


@pytest.fixture
def fake_db(monkeypatch):
    monkeypatch.setattr(db, "get_all_users", lambda limit=None, offset=0: sorted(
        (summary(x) for x in NAMES), key=lambda s: s["name"]))
    monkeypatch.setattr(db, "get_user", fake_get_user)
    monkeypatch.setattr(db, "get_path", fake_get_path)
    st.cache_data.clear()
    yield
    st.cache_data.clear()


def run(a, b, me="jon_snow"):
    at = AppTest.from_file(PAGE, default_timeout=10)
    at.session_state["username"] = me
    at.run()
    at.selectbox(key="sep_from").set_value(a)
    at.selectbox(key="sep_to").set_value(b).run()
    at.button[0].click().run()
    assert not at.exception, at.exception
    return at


def text(at):
    return " ".join(m.value for m in at.markdown)


def test_title_and_from_defaults_to_logged_in_user(fake_db):
    at = AppTest.from_file(PAGE, default_timeout=10)
    at.session_state["username"] = "tyene_sand"
    at.run()
    assert not at.exception
    assert at.title[0].value == "Degrees of separation"
    assert at.selectbox(key="sep_from").value == "tyene_sand"
    assert at.selectbox(key="sep_to").value is None
    assert at.selectbox(key="sep_from").format_func("hodor") == "Hodor (@hodor)"
    assert not at.metric and not at.warning                 # nothing shown before "Find path"


@pytest.mark.parametrize("a, b, n, chain", [
    ("hot_pie", "jon_snow", 2, "Hot Pie → Gendry → Jon Snow"),
    ("jesse_perez", "olenna_tyrell", 3, "Jesse Perez → Grey Worm → Tyrion Lannister → Olenna Tyrell"),
    ("tyene_sand", "hodor", 4, "Tyene Sand → Jaime Lannister → Jon Snow → Bran Stark → Hodor"),
])
def test_path_found(fake_db, a, b, n, chain):
    at = run(a, b)
    assert at.metric[0].label == "Degrees of separation" and at.metric[0].value == str(n)
    assert chain in text(at)
    charts = at.get("graphviz_chart")
    assert len(charts) == 1 and charts[0].proto.spec.count('label="follows"') == n
    assert not at.warning and not at.error


def test_no_path_warns(fake_db):
    at = run("emily_bennett", "bryan_gomez")
    assert at.warning[0].value == "No connection found within 4 hops."
    assert not at.metric


def test_same_user_is_zero_degrees(fake_db):
    at = run("jon_snow", "jon_snow")
    assert at.metric[0].value == "0"
    assert "0 degrees" in at.info[0].value
    assert len(at.button) == 1                                # no reverse button for yourself


def test_reverse_direction_is_directed(fake_db):
    at = run("tyrion_lannister", "allison_hill")
    assert at.warning[0].value == "No connection found within 4 hops."
    assert any("one-way" in c.value for c in at.caption)
    at.button[1].click().run()                               # "Check the reverse direction"
    assert not at.exception
    assert at.selectbox(key="sep_from").value == "allison_hill"
    assert at.selectbox(key="sep_to").value == "tyrion_lannister"
    assert at.metric[0].value == "2"
    assert "Allison Hill → Oberyn Martell → Tyrion Lannister" in text(at)


def test_unknown_user_errors(fake_db, monkeypatch):
    at = run("hot_pie", "jon_snow")
    monkeypatch.setattr(db, "get_user", lambda u: None if u == "jon_snow" else fake_get_user(u))
    at.run()                                                 # e.g. the account was deleted meanwhile
    assert "User not found: @jon_snow" in shown(at.error[0].value)
    assert not at.metric and not at.warning
    # there's nothing to reverse, so no reverse button or one-way note under the error
    assert "Check the reverse direction" not in [b.label for b in at.button]
    assert not any("Follows are one-way" in c.value for c in at.caption)


def test_changing_selection_hides_old_result(fake_db):
    at = run("hot_pie", "jon_snow")
    at.selectbox(key="sep_to").set_value("hodor").run()
    assert not at.metric and not at.warning


def test_new_signup_missing_from_cached_list_is_still_from(fake_db, monkeypatch):
    # The cached user list predates this sign-up; From must still be them, not a stranger.
    monkeypatch.setattr(db, "get_user", lambda u: (
        {"username": "new_user", "name": "New User", "house": "", "email": "", "bio": "",
         "followers": 0, "following": 0} if u == "new_user" else fake_get_user(u)))
    at = AppTest.from_file(PAGE, default_timeout=10)
    at.session_state["username"] = "new_user"
    at.run()
    assert not at.exception
    assert at.selectbox(key="sep_from").value == "new_user"
    assert at.selectbox(key="sep_from").format_func("new_user") == "New User (@new_user)"


def test_logged_out_page_stops(fake_db, monkeypatch):
    # nobody logged in: no picker and no path queries, same as the other pages
    monkeypatch.setattr(db, "get_path", lambda *a, **k: pytest.fail("get_path ran while logged out"))
    at = AppTest.from_file(PAGE, default_timeout=10)
    at.run()
    assert not at.exception
    assert [w.value for w in at.warning] == ["Log in first."]
    assert not at.selectbox


def test_markdown_in_names_is_shown_literally(fake_db, monkeypatch):
    monkeypatch.setitem(NAMES, "evil", ("![x](http://h/p.png)", ""))
    monkeypatch.setitem(PATHS, ("evil", "jon_snow"), ["evil", "gendry", "jon_snow"])
    at = run("evil", "jon_snow")
    source = at.subheader[0].value + " " + text(at)
    assert "![x](" not in source                              # not an image in Markdown
    assert "![x](http://h/p.png) → Gendry → Jon Snow" in shown(source)   # displayed literally
