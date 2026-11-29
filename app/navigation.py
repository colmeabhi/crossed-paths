import streamlit as st
from icons import LOGIN, LOGOUT, SIGNUP, HOME


def get_pages():
    return {
        "login": st.Page(
            "pages/login.py",
            title="Log in",
            icon=LOGIN
        ),
        "signup": st.Page(
            "pages/signup.py",
            title="Sign up",
            icon=SIGNUP
        ),
        "home": st.Page(
            "pages/home.py",
            title="Home",
            icon=HOME
        ),
        "logout": st.Page(
            "pages/logout.py",
            title="Log out",
            icon=LOGOUT
        )
    }