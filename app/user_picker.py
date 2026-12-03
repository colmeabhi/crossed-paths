"""Type-to-search user picker shared by pages (UC-13 separation, network graph). No Cypher."""

import streamlit as st

import db


@st.cache_data(ttl=60, show_spinner=False)
def all_users():
    """Every user summary, cached for a minute (there are 1,000+), so a new sign-up can be picked
    within a minute."""
    return db.get_all_users()


def label(user):
    """What each option says, like "Jon Snow (@jon_snow)". The username keeps people with the
    same name apart."""
    return f"{user['name']} (@{user['username']})"


def options(me=None):
    """{username: user summary} for the picker.

    Someone who signed up after the cached list was built is added from db.get_user, so a page can
    still default to them.
    """
    users = {u["username"]: u for u in all_users()}
    if me and me not in users:
        profile = db.get_user(me)
        if profile:
            users[me] = {k: profile[k] for k in ("username", "name", "house")}
    return users


def pick(title, key, users, me=None, placeholder="Type a name or username"):
    """A selectbox over `users` (from options()) that starts on `me` when given; never guesses otherwise."""
    # only set the default the first time; after that keep whatever the user picked
    if me in users and key not in st.session_state:
        st.session_state[key] = me
    # the options are usernames; format_func shows them as "Name (@username)"
    return st.selectbox(title, list(users), key=key, index=None, placeholder=placeholder,
                        format_func=lambda u: label(users[u]))
