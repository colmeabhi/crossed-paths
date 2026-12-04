"""Omar's Home and Log in pages, driven with Streamlit's AppTest (no Neo4j needed)."""

import os

import pytest
from streamlit.testing.v1 import AppTest

import db
import viz

HOME = os.path.join(os.path.dirname(__file__), "..", "app", "Home.py")


@pytest.fixture
def home_as(monkeypatch):
    """Open Home.py logged in as a user whose name is `name`."""
    def run(name):
        monkeypatch.setattr(db, "get_user", lambda u: {"username": u, "name": name, "house": "",
                                                       "email": "", "bio": "", "followers": 0, "following": 0})
        at = AppTest.from_file(HOME, default_timeout=10)
        at.session_state["username"] = "zz_test"
        at.run()
        assert not at.exception, at.exception
        return at
    return run


def test_home_welcome_shows_a_plain_name(home_as):
    at = home_as("Arya Stark")
    assert at.header[0].value == "Welcome, Arya Stark!"


def test_home_welcome_escapes_markdown_in_the_name(home_as):
    # names come from sign-ups, so Markdown in them must show as typed, not as a link or italics
    name = "Zz *E2E* [check](https://example.com) `code`"
    at = home_as(name)
    assert at.header[0].value == f"Welcome, {viz.md_escape(name)}!"

