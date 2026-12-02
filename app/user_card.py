"""The person card every list of people uses (all users, search, popular, suggestions, ...). No Cypher.

A card shows an initials avatar, the name, @username and house, an optional extra line (like why
someone is suggested) and a Follow or Unfollow button. Clicking the button calls db.follow or
db.unfollow and leaves a message under that card.
"""

import html

import streamlit as st

import db
import viz
from icons import FOLLOW, UNFOLLOW

MESSAGE = "user_card_message"     # (card key, kind, text) from the last button click

# what to say for each db.follow result. The course grades the error cases, so each one gets
# its own message instead of one generic "couldn't follow"
FOLLOW_MESSAGES = {
    db.FOLLOWED: ("success", "You now follow {name}."),
    db.SELF: ("error", "You can't follow yourself."),
    db.ALREADY_FOLLOWING: ("error", "You already follow {name}."),
    db.NOT_FOUND: ("error", "User not found: @{username}."),
}


def initials(name):
    """"Jon Snow" -> "JS", "Brienne of Tarth" -> "BT", "Hodor" -> "H", "" -> "?".

    First and last name, skipping little lowercase words like "of" (unless that's all there is).
    """
    words = [w for w in name.split() if w[:1].isalnum()]
    big = [w for w in words if not w[0].islower()] or words
    if not big:
        return "?"
    return (big[0][0] + (big[-1][0] if len(big) > 1 else "")).upper()


def avatar_html(user):
    """A round initials badge in the person's house color (same colors as the network graph)."""
    fill = viz.node_color(user.get("house", ""))
    return (f'<div style="width:44px;height:44px;border-radius:50%;background:{fill};'
            f'color:{viz.text_color(fill)};display:flex;align-items:center;justify-content:center;'
            f'font-weight:600;font-size:16px">{html.escape(initials(user["name"]))}</div>')


def follow_message(result, user):
    """(kind, text) to show after db.follow returned `result` for `user`."""
    kind, text = FOLLOW_MESSAGES[result]
    return kind, text.format(name=viz.md_escape(user["name"]), username=viz.md_escape(user["username"]))


def _do_follow(me, user, where):
    """Button callback. Runs before the page reruns, so lists drawn after it are already up to date.

    where: the card key to show the result under, or "top" (see card's message_at_top).
    """
    kind, text = follow_message(db.follow(me, user["username"]), user)
    st.session_state[MESSAGE] = (where, kind, text)


def _do_unfollow(me, user):
    """Button callback for the Following list. The card is gone on the next run, so the message
    goes to the top of the page (see show_page_message)."""
    name = viz.md_escape(user["name"])
    if db.unfollow(me, user["username"]):
        st.session_state[MESSAGE] = ("top", "success", f"You unfollowed {name}.")
    else:
        st.session_state[MESSAGE] = ("top", "info", f"You weren't following {name}.")


def _show_message(key):
    """Show the waiting message if it belongs to this card (or "top"), then forget it so it only shows once."""
    waiting = st.session_state.get(MESSAGE)
    if waiting and waiting[0] == key:
        del st.session_state[MESSAGE]
        getattr(st, waiting[1])(waiting[2])        # st.success / st.error / st.info


def show_page_message():
    """Call near the top of a page whose cards can disappear after a click: one with Unfollow
    buttons, or one that uses card(..., message_at_top=True)."""
    _show_message("top")


def card(user, me, key, note=None, action="follow", message_at_top=False):
    """Draw one person.

    user: a user summary {"username", "name", "house"} (extra keys are fine).
    me: the logged-in username. key: unique on the page, like "search_jon_snow".
    note: an optional extra line under the name. action: "follow", "unfollow" or None for no button.
    message_at_top: show the Follow result at the top of the page instead of under this card. For
    lists that leave out people you follow (Suggestions, Crossed paths): there the card is gone after
    a successful follow, and its message would go with it. The page must call show_page_message().
    """
    with st.container(border=True):
        pic, info, button = st.columns([1, 6, 3], vertical_alignment="center")
        with pic:
            st.html(avatar_html(user))
        with info:
            # names come from sign-ups, so escape them before they go through Markdown
            line = f"**{viz.md_escape(user['name'])}** · @{viz.md_escape(user['username'])}"
            if user.get("house"):
                line += f" · House {viz.md_escape(user['house'])}"
            st.markdown(line)
            if note:
                # notes can hold names too (a suggestion's "followed by ..."), so escape them the same way
                st.caption(viz.md_escape(note))
        with button:
            if action == "follow":
                st.button("Follow", key=f"{key}_follow", icon=FOLLOW, width="stretch",
                          on_click=_do_follow, args=(me, user, "top" if message_at_top else key))
            elif action == "unfollow":
                st.button("Unfollow", key=f"{key}_unfollow", icon=UNFOLLOW, width="stretch",
                          on_click=_do_unfollow, args=(me, user))
        _show_message(key)


def require_login():
    """The logged-in username, or stop the page with a message when nobody is logged in."""
    me = st.session_state.get("username")
    if not me:
        st.warning("Log in first.")
        st.stop()
    return me
