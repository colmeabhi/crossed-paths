import re

import bcrypt
import streamlit as st
import db

USERNAME_PATTERN = re.compile(r"[a-z0-9_]+")
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
MIN_PASSWORD = 8          # characters
MAX_PASSWORD_BYTES = 72   # bcrypt ignores anything past 72 bytes


def hash_password(password):
    """Generate a bcrypt password hash."""
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")


def authenticate(username, password):
    """Check whether the supplied credentials are valid."""
    stored_hash = db.get_password_hash(username)

    if stored_hash is None:
        return False

    try:
        return bcrypt.checkpw(
            password.encode("utf-8"),
            stored_hash.encode("utf-8")
        )
    except ValueError:
        return False


def signup_error(name, username, email, password, confirm_password, home_location):
    """UC-1. The message to show for a sign-up form, or None when it can be saved.

    Pass the values already stripped of spaces (not the passwords), and the username lowercased. Checks run in form order,
    so the user fixes one problem at a time.
    """
    if not all([name, username, email, password, confirm_password, home_location]):
        return "Please complete all required fields."
    if not USERNAME_PATTERN.fullmatch(username):
        return "Username can only use letters, numbers and underscores."
    if not EMAIL_PATTERN.fullmatch(email):
        return "Please enter a valid email address."
    if len(password) < MIN_PASSWORD:
        return f"Password must be at least {MIN_PASSWORD} characters long."
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return f"Password must not exceed {MAX_PASSWORD_BYTES} bytes."
    if password != confirm_password:
        return "Passwords do not match."
    return None


def profile_error(name, email):
    """UC-4. The message to show for the edit-profile form, or None when it can be saved."""
    if not name or not email:
        return "Name and email are required."
    if not EMAIL_PATTERN.fullmatch(email):
        return "Please enter a valid email address."
    return None


def require_login():
    """The logged-in username, or stop the page with a message when nobody is logged in.

    Home.py only shows the logged-in pages after a login, so this is a safety net for a page that
    runs some other way. It stops instead of calling st.rerun(): rerunning a page with nobody
    logged in would just reach this line again, forever.
    """
    username = st.session_state.get("username")

    if not username:
        st.warning("Log in first.")
        st.stop()

    return username
