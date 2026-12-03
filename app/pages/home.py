import streamlit as st
import db
from auth import require_login


username = require_login()
user = db.get_user(username)

st.title("ENCORE: Crossed Paths")

if user:
    st.header(f"Welcome, {user['name']}!")
    st.caption(f"@{user['username']}")
else:
    st.error("User profile could not be found.")