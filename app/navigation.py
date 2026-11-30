import streamlit as st
from icons import LOGIN, LOGOUT, SIGNUP, HOME, CONNECTIONS, NETWORK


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
        "separation": st.Page(
            "pages/separation.py",
            title="Degrees of separation",
            icon=CONNECTIONS
        ),
        "network": st.Page(
            "pages/network.py",
            title="Network graph",
            icon=NETWORK
        ),
        "logout": st.Page(
            "pages/logout.py",
            title="Log out",
            icon=LOGOUT
        )
    }