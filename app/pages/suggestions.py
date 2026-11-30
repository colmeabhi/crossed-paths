"""UC-9: friend suggestions. People followed by people you follow (exactly two hops), each listed once."""

import streamlit as st

import db
import user_card

st.title("Suggestions")
st.caption("People followed by the people you follow. Each one shows why it's suggested.")

me = user_card.require_login()
suggested = db.get_recommendations(me)

if not suggested:
    # suggestions come from who you follow, so someone who follows nobody gets none
    st.info("No suggestions yet. Suggestions come from the people you follow, so follow a few people "
            "first. Here are some popular ones to start with:")
    for u in db.get_popular(5):
        user_card.card(u, me, key=f"start_{u['username']}", note=f"{u['followers']:,} followers")
else:
    for u in suggested:
        user_card.card(u, me, key=f"suggest_{u['username']}", note=u["reason"])
