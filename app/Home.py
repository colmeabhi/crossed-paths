import streamlit as st
from navigation import get_pages

st.set_page_config(
    page_title="ENCORE: Crossed Paths",
    page_icon=":material/hub:",
    layout="wide"
)

pages = get_pages()

# Display pages according to authentication status.
if st.session_state.get("username"):
    page = st.navigation([
        pages["home"],
        pages["profile"],
        pages["search"],
        pages["popular"],
        pages["all_users"],
        pages["connections"],
        pages["suggestions"],
        pages["encounters"],
        pages["mutuals"],
        pages["separation"],
        pages["network"],
        pages["logout"]
    ])
else:
    page = st.navigation([
        pages["login"],
        pages["signup"]
    ])

page.run()