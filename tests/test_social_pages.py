"""The UC-5 to UC-12 pages and Encounters, driven with Streamlit's AppTest and a fake db.

No Neo4j needed: the db functions the pages call are swapped for a small in-memory graph, so the
tests check what the pages show and which db calls the buttons make.
"""

import os
import re

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import db
import user_card

APP = os.path.join(os.path.dirname(__file__), "..", "app")
HOME = os.path.join(APP, "Home.py")
PAGES = os.path.join(APP, "pages")

PEOPLE = {
    "arya_stark": ("Arya Stark", "Stark"), "jon_snow": ("Jon Snow", "Stark"),
    "sansa_stark": ("Sansa Stark", "Stark"), "hodor": ("Hodor", ""),
    "tyrion_lannister": ("Tyrion Lannister", "Lannister"), "emily_bennett": ("Emily Bennett", ""),
}
START_FOLLOWS = {("arya_stark", "jon_snow"), ("jon_snow", "sansa_stark"), ("jon_snow", "hodor"),
                 ("sansa_stark", "arya_stark"), ("tyrion_lannister", "jon_snow"),
                 ("tyrion_lannister", "hodor"), ("sansa_stark", "jon_snow")}


def summary(username):
    name, house = PEOPLE[username]
    return {"username": username, "name": name, "house": house}


class FakeDb:
    """Just enough of db.py for the pages, backed by a set of (follower, followed) pairs."""

    def __init__(self):
        self.follows = set(START_FOLLOWS)

    def by_name(self, names):
        return sorted((summary(u) for u in names), key=lambda s: s["name"])

    def follow(self, me, them):
        if me == them:
            return db.SELF
        if me not in PEOPLE or them not in PEOPLE:
            return db.NOT_FOUND
        if (me, them) in self.follows:
            return db.ALREADY_FOLLOWING
        self.follows.add((me, them))
        return db.FOLLOWED

    def unfollow(self, me, them):
        if (me, them) in self.follows:
            self.follows.remove((me, them))
            return True
        return False

    def get_following(self, u):
        return self.by_name(b for a, b in self.follows if a == u)

    def get_followers(self, u):
        return self.by_name(a for a, b in self.follows if b == u)

    def get_mutuals(self, a, b):
        mine = {y for x, y in self.follows if x == a}
        return self.by_name(y for x, y in self.follows if x == b and y in mine)

    def get_recommendations(self, me, limit=10):
        mine = {y for x, y in self.follows if x == me}
        two_hops = {y for x, y in self.follows if x in mine and y != me and y not in mine}
        return [{**summary(u), "reason": "followed by someone you follow"} for u in sorted(two_hops)][:limit]

    def count_users(self):
        return len(PEOPLE)

    def get_all_users(self, limit=None, offset=0):
        everyone = self.by_name(PEOPLE)
        return everyone[offset:offset + limit] if limit else everyone[offset:]

    def search_users(self, text, limit=50):
        q = text.strip().lower()
        return [] if not q else [s for s in self.by_name(PEOPLE)
                                 if q in s["name"].lower() or q in s["username"]][:limit]

    def get_popular(self, limit=10):
        counts = {u: sum(b == u for _, b in self.follows) for u in PEOPLE}
        ranked = sorted((u for u in PEOPLE if counts[u]), key=lambda u: (-counts[u], PEOPLE[u][0]))
        return [{**summary(u), "followers": counts[u]} for u in ranked[:limit]]

    def get_encounter_suggestions(self, me, limit=10):
        # like the real query, people you already follow drop off the list
        if (me, "tyrion_lannister") in self.follows:
            return []
        return [{**summary("tyrion_lannister"), "reason": "shared 12 scenes"}]

    def get_user(self, u):
        return {**summary(u), "email": "", "bio": ""} if u in PEOPLE else None


@pytest.fixture
def fake(monkeypatch):
    f = FakeDb()
    for name in ("follow", "unfollow", "get_following", "get_followers", "get_mutuals", "get_recommendations",
                 "count_users", "get_all_users", "search_users", "get_popular", "get_encounter_suggestions",
                 "get_user"):
        monkeypatch.setattr(db, name, getattr(f, name))
    st.cache_data.clear()
    yield f
    st.cache_data.clear()


def open_page(name, me="arya_stark"):
    """Run a page the way the app does: Home.py first, then switch to the page.

    Home.py registers the pages with st.navigation, and st.page_link only accepts registered
    pages. Logged out, Home.py registers only login and signup, so the page file runs on its own.
    """
    if me:
        at = AppTest.from_file(HOME, default_timeout=10)
        at.session_state["username"] = me
        at.run()
        assert not at.exception, at.exception
        at.switch_page(f"pages/{name}")
    else:
        at = AppTest.from_file(os.path.join(PAGES, name), default_timeout=10)
    at.run()
    assert not at.exception, at.exception
    return at


def page_links(at):
    """(label, url path) for each st.page_link on the page."""
    return [(link.proto.label, link.proto.page) for link in at.get("page_link")]


def page_text(at):
    """Everything the page says, with Markdown backslash escapes removed."""
    parts = [m.value for kind in ("markdown", "caption", "info", "warning", "success", "error", "subheader")
             for m in getattr(at, kind)]
    return re.sub(r"\\(.)", r"\1", "\n".join(parts))


def click(at, key):
    at.button(key=key).click().run()
    assert not at.exception, at.exception
    return at


# ---- the card ----

def test_initials():
    assert user_card.initials("Jon Snow") == "JS"
    assert user_card.initials("Hodor") == "H"
    assert user_card.initials("Daenerys Stormborn Targaryen") == "DT"
    assert user_card.initials("Brienne of Tarth") == "BT"
    assert user_card.initials("hot pie") == "HP"
    assert user_card.initials("") == "?"


def test_each_follow_result_has_its_own_message():
    user = summary("jon_snow")
    msgs = {r: user_card.follow_message(r, user) for r in (db.FOLLOWED, db.SELF, db.ALREADY_FOLLOWING, db.NOT_FOUND)}
    assert msgs[db.FOLLOWED][0] == "success"
    assert len({text for _, text in msgs.values()}) == 4          # four different messages
    assert "yourself" in msgs[db.SELF][1]
    assert "already follow" in msgs[db.ALREADY_FOLLOWING][1]
    assert "not found" in msgs[db.NOT_FOUND][1]


def test_avatar_escapes_html(monkeypatch):
    # initials() only returns letters and digits, so force markup through to check avatar_html escapes it
    monkeypatch.setattr(user_card, "initials", lambda name: "<b>")
    html = user_card.avatar_html({"name": "x", "house": ""})
    assert "<b>" not in html and "&lt;b&gt;" in html


def test_logged_out_page_stops(fake):
    at = open_page("popular.py", me=None)
    assert "Log in first" in page_text(at)


# ---- UC-5 follow, from the All users page ----

def test_follow_success_then_already_following(fake):
    at = open_page("all_users.py")
    click(at, "all_hodor_follow")
    assert ("arya_stark", "hodor") in fake.follows
    assert "You now follow Hodor." in page_text(at)
    click(at, "all_hodor_follow")
    assert "You already follow Hodor." in page_text(at)


def test_follow_yourself_is_an_error(fake):
    at = open_page("all_users.py")
    before = set(fake.follows)
    click(at, "all_arya_stark_follow")
    assert "You can't follow yourself." in page_text(at)
    assert fake.follows == before


def test_follow_someone_deleted_since_the_page_loaded(fake, monkeypatch):
    at = open_page("all_users.py")
    # pretend Jon deleted his account after the list was drawn
    monkeypatch.setattr(db, "follow", lambda me, them: db.NOT_FOUND)
    click(at, "all_jon_snow_follow")
    assert "User not found: @jon_snow." in page_text(at)


# ---- UC-6 / UC-7 ----

def test_following_and_followers_are_separate(fake):
    at = open_page("connections.py")
    assert [t.label for t in at.tabs] == ["Following (1)", "Followers (1)"]
    # Sansa follows Arya but Arya doesn't follow her back, so Sansa gets a Follow button
    assert "followers_sansa_stark_follow" in {b.key for b in at.button}
    click(at, "followers_sansa_stark_follow")
    assert "You follow each other" in page_text(at)


def test_unfollow_removes_the_follow(fake):
    at = open_page("connections.py")
    click(at, "following_jon_snow_unfollow")
    assert ("arya_stark", "jon_snow") not in fake.follows
    assert "You unfollowed Jon Snow." in page_text(at)
    assert at.tabs[0].label == "Following (0)"


# ---- UC-8 ----

def test_mutuals(fake):
    at = open_page("mutuals.py", me="tyrion_lannister")
    at.selectbox(key="mut_second").set_value("sansa_stark").run()
    text = page_text(at)
    assert "followed by both Tyrion Lannister and Sansa Stark" in text
    assert "Jon Snow" in text and "Hodor" not in text


def test_mutuals_none_in_common(fake):
    at = open_page("mutuals.py")
    at.selectbox(key="mut_second").set_value("emily_bennett").run()
    assert "don't follow anyone in common" in page_text(at)


def test_mutuals_same_person(fake):
    at = open_page("mutuals.py")
    at.selectbox(key="mut_second").set_value("arya_stark").run()
    assert "Pick two different people." in page_text(at)


# ---- UC-9 ----

def test_suggestions_are_two_hops_and_skip_people_you_follow(fake):
    at = open_page("suggestions.py")
    text = page_text(at)
    # Arya -> Jon -> Sansa / Hodor. Not Jon (already followed), not Arya herself.
    assert "Sansa Stark" in text and "Hodor" in text
    assert "followed by someone you follow" in text
    assert "jon_snow_follow" not in {b.key for b in at.button}


def test_no_suggestions_shows_popular_people(fake):
    at = open_page("suggestions.py", me="emily_bennett")
    assert "follow a few people first" in page_text(at)
    assert any(b.key.startswith("start_") for b in at.button)


def test_no_suggestions_links_to_popular(fake):
    # the spec asks for a link to Popular in the empty state
    at = open_page("suggestions.py", me="emily_bennett")
    assert page_links(at) == [("See all popular users", "popular")]


def test_no_suggestions_while_following_people(fake):
    # Emily follows Hodor, who follows nobody, so there are no two-hop suggestions.
    # She already follows someone, so the "follow a few people first" note would be wrong.
    fake.follows.add(("emily_bennett", "hodor"))
    at = open_page("suggestions.py", me="emily_bennett")
    text = page_text(at)
    assert "follow a few people first" not in text
    assert "None of the people you follow follow anyone new" in text
    assert not any(b.key.startswith("start_") for b in at.button)
    assert page_links(at) == [("See all popular users", "popular")]


def test_starter_list_says_1_follower(fake):
    # Hodor has two followers to start with; drop one so the starter list has a 1-follower card
    fake.follows.discard(("jon_snow", "hodor"))
    at = open_page("suggestions.py", me="emily_bennett")
    captions = [re.sub(r"\\(.)", r"\1", c.value) for c in at.caption]
    assert "1 follower" in captions and "1 followers" not in captions
    assert "3 followers" in captions                              # Jon still says "followers"


def test_starter_list_hidden_when_nobody_is_popular(fake):
    fake.follows.clear()                                          # a fresh database: no follows at all
    at = open_page("suggestions.py", me="emily_bennett")
    assert "follow a few people first" in page_text(at)
    assert "Or start with one of these:" not in page_text(at)
    assert not any(b.key.startswith("start_") for b in at.button)


def test_reason_line_markdown_is_shown_literally(fake, monkeypatch):
    # reasons include names from sign-ups ("followed by ..."), so Markdown in them must not render
    evil = "followed by ![x](http://h/p.png)"
    monkeypatch.setattr(db, "get_recommendations",
                        lambda me, limit=10: [{**summary("hodor"), "reason": evil}])
    at = open_page("suggestions.py")
    captions = [c.value for c in at.caption]
    assert not any("![x](" in c for c in captions)                 # not an image in Markdown
    assert evil in page_text(at)                                     # displayed literally


def test_suggestions_have_no_popular_link(fake):
    at = open_page("suggestions.py")
    assert page_links(at) == []


def test_follow_from_suggestions_shows_the_message(fake):
    # a followed person drops off Suggestions on the rerun, so the message can't sit under their card
    at = open_page("suggestions.py")
    click(at, "suggest_hodor_follow")
    assert ("arya_stark", "hodor") in fake.follows
    assert "suggest_hodor_follow" not in {b.key for b in at.button}
    assert "You now follow Hodor." in page_text(at)
    at.run()
    assert "You now follow Hodor." not in page_text(at)          # shown once, not on every rerun


def test_follow_from_the_starter_list_shows_the_message(fake):
    # Emily follows nobody; after her first follow she has suggestions and the starter list is gone
    at = open_page("suggestions.py", me="emily_bennett")
    click(at, "start_jon_snow_follow")
    assert ("emily_bennett", "jon_snow") in fake.follows
    assert "follow a few people first" not in page_text(at)
    assert "You now follow Jon Snow." in page_text(at)


# ---- UC-10 to UC-12 ----

def test_all_users_includes_you(fake):
    at = open_page("all_users.py")
    text = page_text(at)
    assert all(name in text for name, _ in PEOPLE.values())
    assert "(you)" in text
    assert f"of {len(PEOPLE)} users" in text


def test_search_partial_match(fake):
    at = open_page("search.py")
    at.text_input(key="search_text").set_value("ary").run()
    text = page_text(at)
    assert "Arya Stark" in text and "Jon Snow" not in text


def test_search_empty_and_no_match(fake):
    at = open_page("search.py")
    assert "Type part of a name" in page_text(at)
    at.text_input(key="search_text").set_value("zzz").run()
    assert 'No users match "zzz".' in page_text(at)


def test_popular_is_ranked(fake):
    at = open_page("popular.py")
    shown = [re.sub(r"\\(.)", r"\1", c.value) for c in at.caption]   # as displayed, without escapes
    notes = [n for n in shown if n.startswith("#")]
    assert notes[0] == "#1 · 3 followers"                    # Jon: Arya, Tyrion, Sansa
    counts = [int(re.search(r"· (\d+)", n).group(1)) for n in notes]
    assert counts == sorted(counts, reverse=True)


def test_popular_empty(fake):
    fake.follows.clear()                                      # nobody follows anyone yet
    at = open_page("popular.py")
    assert "No popular users yet." in page_text(at)
    assert not any(b.key.startswith("popular_") for b in at.button)


def test_search_asks_for_the_shown_limit(fake, monkeypatch):
    # the "first 50" caption compares against the same LIMIT the page asks db.search_users for
    asked = []
    monkeypatch.setattr(db, "search_users", lambda text, limit=50: asked.append(limit) or
                        [summary("hodor")] * limit)
    at = open_page("search.py")
    at.text_input(key="search_text").set_value("o").run()
    assert asked == [50]
    assert "Showing the first 50 matches" in page_text(at)


# ---- Encounters ----

def test_encounters_show_reason(fake):
    at = open_page("encounters.py")
    assert "shared 12 scenes" in page_text(at)


def test_follow_from_crossed_paths_shows_the_message(fake):
    at = open_page("encounters.py")
    click(at, "enc_tyrion_lannister_follow")
    assert ("arya_stark", "tyrion_lannister") in fake.follows
    assert "You now follow Tyrion Lannister." in page_text(at)
