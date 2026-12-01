"""Encounters: people you've crossed paths with (shared scenes, mentions) but don't follow yet."""

import streamlit as st

import db
import user_card

st.title("Crossed paths")
st.caption("People you've been in scenes with or talked about, even if none of your follows know them. "
           "New accounts get regulars from their home region instead.")

me = user_card.require_login()
user_card.show_page_message()          # someone you just followed drops off this list, message and all
people = db.get_encounter_suggestions(me)

if not people:
    st.info("Nobody to show yet.")
for u in people:
    user_card.card(u, me, key=f"enc_{u['username']}", note=u.get("reason") or None, message_at_top=True)
