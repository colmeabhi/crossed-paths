"""UC-10: view all users, 20 at a time, sorted by name. Includes you and people you already follow."""

import math

import streamlit as st

import db
import user_card

PAGE_SIZE = 20

st.title("All users")
st.caption("Everyone on Crossed Paths, sorted by name. Use the usernames here on the other pages.")

me = user_card.require_login()
total = db.count_users()
pages = max(1, math.ceil(total / PAGE_SIZE))

page = st.number_input(f"Page (of {pages})", min_value=1, max_value=pages, value=1, step=1, key="all_page")
start = (page - 1) * PAGE_SIZE
users = db.get_all_users(limit=PAGE_SIZE, offset=start)
st.caption(f"Showing {start + 1} to {start + len(users)} of {total:,} users")

for u in users:
    # your own card says "(you)"; its Follow button still works and shows the "can't follow yourself" error
    user_card.card(u, me, key=f"all_{u['username']}", note="(you)" if u["username"] == me else None)
