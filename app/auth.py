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
    """Return the logged-in username or return to login."""
    username = st.session_state.get("username")

    if not username:
        # Home.py will rerun with unauthenticated navigation.
        st.rerun()

    return username