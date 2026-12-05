"""The account pages: Sign up (UC-1) and My Profile (UC-3, UC-4).

Driven with Streamlit's AppTest and a fake db, so no Neo4j is needed. The tests check what the
pages show and what they hand to db.py (never a plain-text password).
"""

import os

import bcrypt
import pytest
from streamlit.testing.v1 import AppTest

import db

HOME = os.path.join(os.path.dirname(__file__), "..", "app", "Home.py")
REGIONS = ["Dorne", "The North", "The Reach"]


class FakeAccounts:
    """Just enough of db.py for the account pages: {username: profile with its passwordHash}."""

    def __init__(self):
        self.users = {"jon_snow": {"username": "jon_snow", "name": "Jon Snow", "email": "jon@wall.example",
                                   "bio": "", "house": "Stark", "followers": 3, "following": 2,
                                   "passwordHash": "$2b$12$stored"}}
        self.created = []

    def list_locations(self):
        return REGIONS

    def create_user(self, username, name, email, password_hash, bio="", home_location=None):
        call = dict(username=username, name=name, email=email, password_hash=password_hash, bio=bio,
                    home_location=home_location)
        self.created.append(call)
        if username in self.users:
            return False
        self.users[username] = {"username": username, "name": name, "email": email, "bio": bio, "house": "",
                                "followers": 0, "following": 0, "passwordHash": password_hash}
        return True


@pytest.fixture
def fake(monkeypatch):
    f = FakeAccounts()
    for name in ("list_locations", "create_user"):
        monkeypatch.setattr(db, name, getattr(f, name))
    return f


def signup_page():
    """Open Sign up the way a logged-out visitor does: Home.py, then the Sign up link."""
    at = AppTest.from_file(HOME, default_timeout=10)
    at.run()
    at.switch_page("pages/signup.py").run()
    assert not at.exception, at.exception
    return at


FORM = {"signup_name": "Sam Tarly", "signup_username": "sam_tarly", "signup_email": "sam@citadel.example",
        "signup_password": "heartsbane", "signup_confirm_password": "heartsbane", "signup_bio": "I read."}


def submit(at, region="The Reach", **changes):
    """Fill the form (FORM plus changes), pick the region, press Create account."""
    for key, value in {**FORM, **changes}.items():
        widget = at.text_area(key=key) if key == "signup_bio" else at.text_input(key=key)
        widget.input(value)
    if region:
        at.selectbox(key="signup_location").select(region)
    at.button[0].click().run()
    assert not at.exception, at.exception
    return at


def test_region_picker_lists_the_database_locations(fake):
    at = signup_page()
    assert at.selectbox(key="signup_location").options == REGIONS
    assert at.selectbox(key="signup_location").value is None        # no region guessed for you


def test_signup_saves_a_bcrypt_hash_not_the_password(fake):
    at = submit(signup_page(), signup_name="  Sam Tarly ", signup_email=" sam@citadel.example ")
    [call] = fake.created
    assert call["username"] == "sam_tarly" and call["name"] == "Sam Tarly"
    assert call["email"] == "sam@citadel.example" and call["bio"] == "I read."
    assert call["home_location"] == "The Reach"
    assert call["password_hash"] != "heartsbane"
    assert bcrypt.checkpw(b"heartsbane", call["password_hash"].encode())
    assert [s.value for s in at.success] == ["Account created successfully! You can now log in."]


def test_signup_clears_the_form_after_success(fake):
    at = submit(signup_page())
    for key in FORM:
        widget = at.text_area(key=key) if key == "signup_bio" else at.text_input(key=key)
        assert widget.value == "", key
    assert at.selectbox(key="signup_location").value is None


def test_taken_username_is_an_error_and_keeps_the_form(fake):
    at = submit(signup_page(), signup_username="jon_snow")
    assert [e.value for e in at.error] == ["Username already exists."]
    assert at.text_input(key="signup_username").value == "jon_snow"
    assert fake.users["jon_snow"]["name"] == "Jon Snow"             # the existing account is untouched


def test_bad_form_never_reaches_the_database(fake):
    at = submit(signup_page(), signup_confirm_password="heartsbanE")
    assert [e.value for e in at.error] == ["Passwords do not match."]
    assert fake.created == []


def test_missing_region_is_an_error(fake):
    at = submit(signup_page(), region=None)
    assert [e.value for e in at.error] == ["Please complete all required fields."]
    assert fake.created == []


def test_signup_page_never_shows_a_password(fake):
    at = submit(signup_page())
    shown = " ".join(m.value for kind in ("markdown", "success", "error", "caption") for m in getattr(at, kind))
    assert "heartsbane" not in shown and "$2b$" not in shown


def test_username_is_saved_lowercase_like_login_reads_it(fake):
    # the login page lowercases what is typed, so "Sam_Tarly" has to be stored as sam_tarly
    at = submit(signup_page(), signup_username="  Sam_Tarly ")
    assert [c["username"] for c in fake.created] == ["sam_tarly"]
    assert at.error == []


def test_taken_username_in_other_case_is_still_taken(fake):
    at = submit(signup_page(), signup_username="Jon_Snow")
    assert [e.value for e in at.error] == ["Username already exists."]


def test_bad_username_message_matches_what_is_allowed(fake):
    at = submit(signup_page(), signup_username="sam-tarly")
    assert [e.value for e in at.error] == ["Username can only use letters, numbers and underscores."]
