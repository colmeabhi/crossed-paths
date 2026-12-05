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


# ---- My Profile: UC-3 view, UC-4 edit ----

@pytest.fixture
def profiles(monkeypatch, fake):
    """fake plus get_user / update_profile. get_user leaves out the hash, like the real one."""
    updates = []

    def get_user(u):
        user = fake.users.get(u)
        return {k: v for k, v in user.items() if k != "passwordHash"} if user else None

    def update_profile(username, name, email, bio):
        updates.append((username, name, email, bio))
        if username not in fake.users:
            return False
        fake.users[username].update(name=name, email=email, bio=bio)
        return True

    monkeypatch.setattr(db, "get_user", get_user)
    monkeypatch.setattr(db, "update_profile", update_profile)
    fake.updates = updates
    return fake


def profile_page(me="jon_snow"):
    at = AppTest.from_file(HOME, default_timeout=10)
    at.session_state["username"] = me
    at.run()
    at.switch_page("pages/profile.py").run()
    assert not at.exception, at.exception
    return at


def save(at, **fields):
    """Change the edit form's fields ({label: value}) and press Save changes."""
    for label, value in fields.items():
        box = next(w for w in [*at.text_input, *at.text_area] if w.label == label)
        box.input(value)
    at.button[0].click().run()
    assert not at.exception, at.exception
    return at


def shown(at):
    return [t.value for t in at.text]


def test_profile_shows_my_details(profiles):
    at = profile_page()
    assert at.title[0].value == "My Profile"
    assert shown(at)[:3] == ["Jon Snow", "@jon_snow", "jon@wall.example"]
    assert {m.label: m.value for m in at.metric} == {"Followers": "3", "Following": "2"}


def test_profile_never_shows_the_password_hash(profiles):
    at = profile_page()
    everything = " ".join(shown(at) + [m.value for m in at.markdown] + [w.value for w in at.text_input])
    assert "$2b$" not in everything


def test_empty_bio_says_so(profiles):
    assert "No bio provided." in shown(profile_page())


def test_edit_form_starts_with_my_details_and_a_locked_username(profiles):
    at = profile_page()
    boxes = {w.label: w for w in [*at.text_input, *at.text_area]}
    assert boxes["Full name"].value == "Jon Snow" and boxes["Email"].value == "jon@wall.example"
    assert boxes["Username"].value == "jon_snow" and boxes["Username"].disabled


def test_saving_updates_the_profile(profiles):
    at = save(profile_page(), **{"Full name": " Aegon Targaryen ", "Bio (optional)": " King in the North "})
    assert profiles.updates == [("jon_snow", "Aegon Targaryen", "jon@wall.example", "King in the North")]
    assert [s.value for s in at.success] == ["Profile updated successfully!"]
    assert shown(at)[0] == "Aegon Targaryen" and "King in the North" in shown(at)


def test_bad_email_is_an_error_and_saves_nothing(profiles):
    at = save(profile_page(), Email="jon-at-the-wall")
    assert [e.value for e in at.error] == ["Please enter a valid email address."]
    assert profiles.updates == []


def test_blank_name_is_an_error(profiles):
    at = save(profile_page(), **{"Full name": "   "})
    assert [e.value for e in at.error] == ["Name and email are required."]
    assert profiles.updates == []
