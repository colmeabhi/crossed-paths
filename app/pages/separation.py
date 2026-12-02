"""UC-13: degrees of separation. Shortest directed follow path between two users, up to 4 hops."""

import streamlit as st

import db
import user_card
import user_picker
import viz

QUERY = "separation_query"          # (from, to) of the last search, so results survive reruns


def swap():
    """Reverse-direction button: swap the two pickers and search B → A."""
    a, b = st.session_state["sep_from"], st.session_state["sep_to"]
    st.session_state["sep_from"], st.session_state["sep_to"] = b, a
    st.session_state[QUERY] = (b, a)


def show_result(a, b):
    """Look up the path from a to b and show it, or explain why there isn't one.

    Returns False when either user no longer exists, so there is no reverse direction to offer.
    """
    # check both users still exist first (the picker list is cached, so someone could be gone)
    missing = [u for u in dict.fromkeys((a, b)) if db.get_user(u) is None]
    if missing:
        st.error("User not found: " + ", ".join(f"@{viz.md_escape(u)}" for u in missing))
        return False
    result = db.get_path(a, b, max_hops=db.MAX_SEPARATION)
    if result is None:
        st.warning(f"No connection found within {db.MAX_SEPARATION} hops.")
        return True
    path, n = result["path"], result["degrees"]
    if n == 0:
        st.metric("Degrees of separation", 0)
        st.info("That's the same person: 0 degrees.")
        return True
    st.metric("Degrees of separation", n)
    st.graphviz_chart(viz.path_dot(path))                   # drawn in the browser, no Graphviz install needed
    st.write(" → ".join(viz.md_escape(u["name"]) for u in path))   # same chain as text
    return True


st.title("Degrees of separation")
st.caption(f"The shortest chain of follows from one person to another, up to {db.MAX_SEPARATION} hops.")

me = user_card.require_login()
by_name = user_picker.options(me)

col1, col2 = st.columns(2)
with col1:
    src = user_picker.pick("From", "sep_from", by_name, me=me)
with col2:
    dst = user_picker.pick("To", "sep_to", by_name)

if st.button("Find path", type="primary", disabled=not (src and dst)):
    st.session_state[QUERY] = (src, dst)

# Only show a result for the pair that was searched. Changing a picker hides the old result
# until Find path is clicked again.
if src and dst and st.session_state.get(QUERY) == (src, dst):
    st.subheader(f"{viz.md_escape(by_name[src]['name'])} → {viz.md_escape(by_name[dst]['name'])}")
    found = show_result(src, dst)
    if found and src != dst:
        st.button("Check the reverse direction", on_click=swap)
        st.caption("Follows are one-way: A following B doesn't mean B follows A, "
                   "so the path back can be longer or missing.")
