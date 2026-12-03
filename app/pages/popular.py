"""UC-12: the most-followed users, most followers first."""

import streamlit as st

import db
import user_card

st.title("Popular users")
st.caption("Ranked by how many people follow them.")

me = user_card.require_login()
limit = st.select_slider("How many to show", options=[10, 20, 50], value=10, key="popular_limit")

popular = db.get_popular(limit)
if not popular:
    st.info("No popular users yet. Nobody follows anyone so far.")
for rank, u in enumerate(popular, start=1):
    followers = f"{u['followers']:,} follower{'' if u['followers'] == 1 else 's'}"
    user_card.card(u, me, key=f"popular_{u['username']}", note=f"#{rank} · {followers}")
