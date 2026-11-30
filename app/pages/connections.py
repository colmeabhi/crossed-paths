"""UC-6 and UC-7: who you follow and who follows you, as two separate lists. Unfollow from the first."""

import streamlit as st

import db
import user_card

st.title("Following and followers")
st.caption("Follows are one-way, so these are two different lists.")

me = user_card.require_login()
user_card.show_page_message()          # "You unfollowed ..." lands here since that card is gone

# fetched after any Unfollow click (the callback runs first), so the lists are already up to date
following = db.get_following(me)
followers = db.get_followers(me)

tab_following, tab_followers = st.tabs([f"Following ({len(following)})", f"Followers ({len(followers)})"])

with tab_following:
    if not following:
        st.info("You don't follow anyone yet. Try the Suggestions or Popular pages.")
    for u in following:
        user_card.card(u, me, key=f"following_{u['username']}", action="unfollow")

with tab_followers:
    if not followers:
        st.info("Nobody follows you yet.")
    following_names = {u["username"] for u in following}
    for u in followers:
        # Follow back only for people you don't follow yet
        back = u["username"] not in following_names
        user_card.card(u, me, key=f"followers_{u['username']}", action="follow" if back else None,
                       note=None if back else "You follow each other")
