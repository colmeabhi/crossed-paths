import streamlit as st

st.session_state.pop("username", None)

st.rerun()