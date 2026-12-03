"""UC-11: search users by name or username. Partial matches count ("ary" finds Arya)."""

import streamlit as st

import db
import user_card
import viz

LIMIT = 50                          # most matches to show

st.title("Search users")

me = user_card.require_login()
text = st.text_input("Name or username", key="search_text", placeholder="Try ary, snow or lannister")

if not text.strip():
    st.info("Type part of a name or username to search.")
else:
    results = db.search_users(text, limit=LIMIT)
    if not results:
        st.warning(f"No users match \"{viz.md_escape(text.strip())}\".")
    else:
        # search_users stops at LIMIT, so say "first 50" when it might have cut some off
        many = "first " if len(results) == LIMIT else ""
        st.caption(f"Showing the {many}{len(results)} {'match' if len(results) == 1 else 'matches'}")
        for u in results:
            user_card.card(u, me, key=f"search_{u['username']}", note="(you)" if u["username"] == me else None)
