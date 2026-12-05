import bcrypt
import streamlit as st
import db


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
