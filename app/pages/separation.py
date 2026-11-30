"""UC-13: degrees of separation. Shortest directed follow path between two users, up to 4 hops."""

import streamlit as st

import db
import viz

QUERY = "separation_query"          # (from, to) of the last search, so results survive reruns


@st.cache_data(ttl=300, show_spinner=False)
def all_users():
    return db.get_all_users()


def label(user):
    return f"{user['name']} (@{user['username']})"


def swap():
    """Reverse-direction button: swap the two pickers and search B → A."""
    a, b = st.session_state["sep_from"], st.session_state["sep_to"]
    st.session_state["sep_from"], st.session_state["sep_to"] = b, a
    st.session_state[QUERY] = (b, a)


def show_result(a, b):
    missing = [u for u in dict.fromkeys((a, b)) if db.get_user(u) is None]
    if missing:
        st.error("User not found: " + ", ".join(f"@{u}" for u in missing))
        return
    result = db.get_path(a, b, max_hops=db.MAX_SEPARATION)
    if result is None:
        st.warning(f"No connection found within {db.MAX_SEPARATION} hops.")
        return
    path, n = result["path"], result["degrees"]
    if n == 0:
        st.metric("Degrees of separation", 0)
        st.info("That's the same person: 0 degrees.")
        return
    st.metric("Degrees of separation", n)
    st.graphviz_chart(viz.path_dot(path))
    st.write(" → ".join(u["name"] for u in path))


st.title("Degrees of separation")
st.caption(f"The shortest chain of follows from one person to another, up to {db.MAX_SEPARATION} hops.")

users = all_users()
by_name = {u["username"]: u for u in users}
me = st.session_state.get("username")
if me and me not in by_name:
    # Signed up after the cached list was built: add them so From still defaults to them.
    profile = db.get_user(me)
    if profile:
        by_name[me] = {k: profile[k] for k in ("username", "name", "house")}
usernames = list(by_name)

if "sep_from" not in st.session_state and me in by_name:
    st.session_state["sep_from"] = me

col1, col2 = st.columns(2)
with col1:
    src = st.selectbox("From", usernames, key="sep_from", index=None, format_func=lambda u: label(by_name[u]),
                       placeholder="Type a name or username")
with col2:
    dst = st.selectbox("To", usernames, key="sep_to", index=None, format_func=lambda u: label(by_name[u]),
                       placeholder="Type a name or username")

if st.button("Find path", type="primary", disabled=not (src and dst)):
    st.session_state[QUERY] = (src, dst)

if src and dst and st.session_state.get(QUERY) == (src, dst):
    st.subheader(f"{by_name[src]['name']} → {by_name[dst]['name']}")
    show_result(src, dst)
    if src != dst:
        st.button("Check the reverse direction", on_click=swap)
        st.caption("Follows are one-way: A following B doesn't mean B follows A, "
                   "so the path back can be longer or missing.")
