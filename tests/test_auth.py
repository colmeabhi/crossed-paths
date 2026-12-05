"""app/auth.py: password hashing, the login check and the login guard (no Neo4j needed)."""

import os

import bcrypt
import pytest
from streamlit.testing.v1 import AppTest

import auth
import db

PAGES = os.path.join(os.path.dirname(__file__), "..", "app", "pages")


@pytest.fixture
def stored(monkeypatch):
    """A fake user table {username: hash} behind db.get_password_hash."""
    hashes = {}
    monkeypatch.setattr(db, "get_password_hash", lambda u: hashes.get(u))
    return hashes


def test_hash_is_bcrypt_not_the_password():
    h = auth.hash_password("winteriscoming")
    assert h != "winteriscoming" and "winteriscoming" not in h
    assert h.startswith("$2b$")
    assert bcrypt.checkpw(b"winteriscoming", h.encode())


def test_same_password_gets_a_new_salt_each_time():
    assert auth.hash_password("winteriscoming") != auth.hash_password("winteriscoming")


def test_right_password_logs_in(stored):
    stored["arya_stark"] = auth.hash_password("valar morghulis")
    assert auth.authenticate("arya_stark", "valar morghulis") is True


def test_wrong_password_is_refused(stored):
    stored["arya_stark"] = auth.hash_password("valar morghulis")
    assert auth.authenticate("arya_stark", "valar dohaeris") is False
    assert auth.authenticate("arya_stark", "") is False


def test_unknown_user_is_refused(stored):
    assert auth.authenticate("nobody", "anything") is False


def test_broken_stored_hash_is_refused_not_a_crash(stored):
    # a user created by hand in Neo4j Browser could have a plain-text or empty passwordHash
    stored["hand_made"] = "not-a-bcrypt-hash"
    assert auth.authenticate("hand_made", "not-a-bcrypt-hash") is False


def test_non_ascii_password_round_trips(stored):
    stored["daenerys"] = auth.hash_password("Dracarys 🐉 ñ")
    assert auth.authenticate("daenerys", "Dracarys 🐉 ñ") is True
    assert auth.authenticate("daenerys", "Dracarys") is False


@pytest.mark.parametrize("page", ["home.py", "profile.py"])
def test_logged_out_page_stops_instead_of_rerunning_forever(page):
    # these pages use auth.require_login; it used to call st.rerun(), which looped until a timeout
    at = AppTest.from_file(os.path.join(PAGES, page), default_timeout=10)
    at.run()
    assert not at.exception, at.exception
    assert [w.value for w in at.warning] == ["Log in first."]
