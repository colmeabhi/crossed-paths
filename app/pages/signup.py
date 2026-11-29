import streamlit as st

with st.container(border=True):
    st.title("Sign up")

    st.text_input("Full name")
    st.text_input("Username")
    st.text_input("Email")
    st.text_input("Password", type="password")
    st.text_input("Confirm password", type="password")

    st.button("Create account", type="primary", disabled=True)

st.page_link(
    "pages/login.py",
    label="Already have an account? Log in!"
)