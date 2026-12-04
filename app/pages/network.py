"""Network graph: a user's neighborhood (follows, mentions, shared scenes) as of a season."""

import streamlit as st

import db
import user_card
import user_picker
import viz

TYPE_BY_LABEL = {label: edge_type for edge_type, label in viz.EDGE_LABELS.items()}   # "Follows" -> "FOLLOWS"
DEFAULT_TYPES = ["Follows", "Mentions"]       # shared scenes start off: they outnumber the rest and hide it


def plural(n, word):
    """plural(1, "follow") -> "1 follow", plural(3, "follow") -> "3 follows"."""
    return f"{n} {word}{'' if n == 1 else 's'}"


def counts_line(shown):
    """The line above the graph, like "30 people · 36 follows · 33 mentions". Skips types with 0."""
    by_type = {t: sum(e["type"] == t for e in shown["edges"]) for t in viz.EDGE_LABELS}
    n = len(shown["nodes"])
    parts = [f"{n} {'person' if n == 1 else 'people'}"]
    for edge_type, word in (("FOLLOWS", "follow"), ("MENTIONED", "mention"), ("CO_PRESENT", "shared-scene link")):
        if by_type[edge_type]:
            parts.append(plural(by_type[edge_type], word))
    return " · ".join(parts)


st.title("Network graph")
st.caption("Who someone follows, mentions and shares scenes with. Arrows point from the person "
           "doing the following or mentioning. Drag to move people, scroll to zoom, hover for details.")

me = user_card.require_login()
users = user_picker.options(me)
who = user_picker.pick("Whose network", "net_who", users, me=me)

col1, col2 = st.columns(2)
with col1:
    season = st.slider("Season", 1, 8, 8, key="net_season",
                       help="Hides shared scenes and story follows that started later.")
with col2:
    limit = st.slider("People shown", 10, 50, 30, key="net_limit",
                      help="Including the person whose network it is. People they follow come first, "
                           "then the strongest other connections.")
chosen = st.pills("Show", list(TYPE_BY_LABEL), selection_mode="multi", default=DEFAULT_TYPES, key="net_types")


@st.cache_data(ttl=60, show_spinner=False)
def network_data(username, season, limit):
    """get_network, cached briefly so toggles and reruns don't re-query (new follows show within 60 s)."""
    return db.get_network(username, season=season, limit=limit)


@st.cache_data(ttl=60, show_spinner=False)
def graph_html(shown, me):
    """The graph as HTML, cached too because building it takes a moment (it's ~700 KB)."""
    return viz.network_html(shown, height="600px", me=me)


if not who:
    st.info("Pick someone to see their network.")
else:
    data = network_data(who, season, limit - 1)     # get_network's limit counts neighbors only
    if not data["nodes"]:
        st.error(f"User not found: @{viz.md_escape(who)}")
    else:
        # keep only the link types turned on under "Show"
        shown = viz.filter_network(data, {TYPE_BY_LABEL[c] for c in chosen or []})
        if not shown["edges"]:
            name = users[who]["name"] if who in users else who
            st.info(f"No links to show for {viz.md_escape(name)} in season {season} with these link types. "
                    "Try a later season or turn on more link types.")
        else:
            me_drawn = any(n["id"] == me for n in shown["nodes"])   # only show "You" in the legend if you're in it
            st.html(viz.network_legend_html(show_me=me_drawn))
            st.caption(counts_line(shown))
            st.iframe(graph_html(shown, me), height=620)
