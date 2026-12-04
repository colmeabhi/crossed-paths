import streamlit as st
from auth import authenticate


with st.container(border=True):
    st.title("Log in")

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")

        submitted = st.form_submit_button(
            "Log in",
            type="primary"
        )

    if submitted:
        # sign-up only allows lowercase usernames, so match them however they're typed
        username = username.strip().lower()

        if not username or not password:
            st.error("Please enter your username and password.")

        elif authenticate(username, password):
            st.session_state["username"] = username
            st.rerun()

        else:
            st.error("Wrong username or password.")


st.page_link(
    "pages/signup.py",
    label="Don't have an account? Sign up!"
)