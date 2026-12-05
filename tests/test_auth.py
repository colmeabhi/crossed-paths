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


# ---- sign-up and profile checks ----

GOOD = {"name": "Sam Tarly", "username": "sam_tarly", "email": "sam@citadel.example",
        "password": "heartsbane", "confirm_password": "heartsbane", "home_location": "The Reach"}


def signup(**changes):
    return auth.signup_error(**{**GOOD, **changes})


def test_good_signup_has_no_error():
    assert signup() is None


@pytest.mark.parametrize("field", list(GOOD))
def test_every_signup_field_is_required(field):
    assert signup(**{field: "" if field != "home_location" else None}) == "Please complete all required fields."


@pytest.mark.parametrize("username", ["sam tarly", "sam-tarly", "sam.tarly", "Sam_Tarly", "sám"])
def test_username_only_lowercase_letters_digits_underscores(username):
    assert "Username must contain only" in signup(username=username)


@pytest.mark.parametrize("email", ["sam", "sam@citadel", "@citadel.example", "sam @citadel.example"])
def test_bad_emails_are_refused(email):
    assert signup(email=email) == "Please enter a valid email address."


def test_short_password_is_refused():
    assert signup(password="seven77", confirm_password="seven77") == \
        "Password must be at least 8 characters long."


def test_password_over_72_bytes_is_refused():
    # 25 dragons are 100 bytes but only 25 characters: bcrypt would silently drop the end
    long = "🐉" * 25
    assert signup(password=long, confirm_password=long) == "Password must not exceed 72 bytes."
    assert signup(password="a" * 72, confirm_password="a" * 72) is None


def test_passwords_must_match():
    assert signup(confirm_password="heartsbanE") == "Passwords do not match."


def test_signup_reports_the_first_problem_in_form_order():
    assert signup(username="Bad Name", email="nope", password="x") == \
        "Username must contain only lowercase letters, numbers and underscores."


def test_profile_checks():
    assert auth.profile_error("Arya Stark", "arya@winterfell.example") is None
    assert auth.profile_error("", "arya@winterfell.example") == "Name and email are required."
    assert auth.profile_error("Arya Stark", "") == "Name and email are required."
    assert auth.profile_error("Arya Stark", "no-at-sign") == "Please enter a valid email address."
