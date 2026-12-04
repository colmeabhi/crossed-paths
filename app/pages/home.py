import streamlit as st
import db
import viz
from auth import require_login


username = require_login()
user = db.get_user(username)

st.title("ENCORE: Crossed Paths")

if user:
    # names come from sign-ups, so escape Markdown before it goes into the header
    st.header(f"Welcome, {viz.md_escape(user['name'])}!")
    st.caption(f"@{user['username']}")
else:
    st.error("User profile could not be found.")