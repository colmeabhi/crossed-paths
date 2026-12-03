"""UC-8: mutual connections. Pick two people and see who they both follow."""

import streamlit as st

import db
import user_card
import user_picker
import viz

st.title("Mutual connections")
st.caption("People that both of them follow.")

me = user_card.require_login()
users = user_picker.options(me)

col1, col2 = st.columns(2)
with col1:
    first = user_picker.pick("First person", "mut_first", users, me=me)
with col2:
    second = user_picker.pick("Second person", "mut_second", users)

if not (first and second):
    st.info("Pick two people.")
elif first == second:
    st.info("Pick two different people.")
else:
    a, b = users[first], users[second]
    both = db.get_mutuals(first, second)
    names = f"{viz.md_escape(a['name'])} and {viz.md_escape(b['name'])}"
    if not both:
        st.warning(f"{names} don't follow anyone in common.")
    else:
        st.subheader(f"{len(both)} {'person' if len(both) == 1 else 'people'} followed by both {names}")
        st.graphviz_chart(viz.mutuals_dot(a, b, both))     # drawn in the browser, no Graphviz install needed
        for u in both:
            user_card.card(u, me, key=f"mutual_{u['username']}")
