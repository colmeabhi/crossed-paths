"""UC-9: friend suggestions. People followed by people you follow (exactly two hops), each listed once."""

import streamlit as st

import db
import user_card
from navigation import get_pages

st.title("Suggestions")
st.caption("People followed by the people you follow. Each one shows why it's suggested.")

me = user_card.require_login()
# someone you just followed drops off this list (and a first follow replaces the starter list),
# so "You now follow ..." shows up here instead of under their card
user_card.show_page_message()
suggested = db.get_recommendations(me)

if not suggested:
    # the Page from navigation gives the link the same icon as the menu entry
    popular_link = get_pages()["popular"]
    if db.get_following(me):
        # you follow people, but everyone they follow is you or someone you already follow
        st.info("No suggestions right now. None of the people you follow follow anyone new to you.")
        st.page_link(popular_link, label="See all popular users")
    else:
        # suggestions come from who you follow, so someone who follows nobody gets none
        st.info("No suggestions yet. Suggestions come from the people you follow, so follow a few people "
                "first.")
        st.page_link(popular_link, label="See all popular users")
        starters = db.get_popular(5)
        if starters:                                  # an empty database has nobody to start with
            st.caption("Or start with one of these:")
        for u in starters:
            followers = f"{u['followers']:,} follower{'' if u['followers'] == 1 else 's'}"
            user_card.card(u, me, key=f"start_{u['username']}", note=followers, message_at_top=True)
else:
    for u in suggested:
        user_card.card(u, me, key=f"suggest_{u['username']}", note=u["reason"], message_at_top=True)
