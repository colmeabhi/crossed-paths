import streamlit as st
from icons import LOGIN, LOGOUT, SIGNUP, HOME, CONNECTIONS, NETWORK, EXPLORE, RECOMMENDATIONS, PROFILE, LOCATION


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
        "profile": st.Page(
            "pages/profile.py",
            title="My Profile",
            icon=PROFILE
        ),
        "all_users": st.Page(
            "pages/all_users.py",
            title="All users",
            icon=PROFILE
        ),
        "search": st.Page(
            "pages/search.py",
            title="Search users",
            icon=EXPLORE
        ),
        "popular": st.Page(
            "pages/popular.py",
            title="Popular users",
            icon=":material/trending_up:"
        ),
        "connections": st.Page(
            "pages/connections.py",
            title="Following and followers",
            icon=CONNECTIONS
        ),
        "suggestions": st.Page(
            "pages/suggestions.py",
            title="Suggestions",
            icon=RECOMMENDATIONS
        ),
        "encounters": st.Page(
            "pages/encounters.py",
            title="Crossed paths",
            icon=LOCATION
        ),
        "mutuals": st.Page(
            "pages/mutuals.py",
            title="Mutual connections",
            icon=":material/join_inner:"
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