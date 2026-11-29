import streamlit as st

with st.container(border=True):
    st.title("Log in")

    st.text_input("Username")
    st.text_input("Password", type="password")

    st.button("Log in", type="primary", disabled=True)

st.page_link(
    "pages/signup.py",
    label="Don't have an account? Sign up!"
)