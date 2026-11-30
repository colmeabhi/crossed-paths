# `app/viz.py` and report figures

`app/viz.py` turns what `db.py` returns into something a page can draw. Every helper is a pure function, with no Cypher and no Streamlit calls:

```python
import db
import viz

result = db.get_path(st.session_state["username"], other)
st.graphviz_chart(viz.path_dot(result["path"]))
```

## Conventions

- Helpers take `db.py` return shapes exactly as they are. A **user summary** is `{"username", "name", "house"}` (see [db-api.md](db-api.md)).
- Helpers return a DOT string, a pandas DataFrame or an HTML string. The page decides how to show it.
- Helpers never query the database. If a page needs other data, add a `db.py` function first ([contributing.md](contributing.md)).

## Helpers

| UC | Function | Fed by | Returns | Show it with |
|---|---|---|---|---|
| 13 | `path_dot(path)` | `db.get_path(a, b)["path"]` | DOT string: a left-to-right chain, arrows labeled "follows" | `st.graphviz_chart` |
| 8 | `mutuals_dot(a, b, users, cap=15)` | `a`, `b`: user summaries or `db.get_user(...)`; `users`: `db.get_mutuals(a, b)` | DOT string: A on the left, B on the right, shared follows in the middle, plus a "+N more" node past `cap` | `st.graphviz_chart` |
| 12 | `popular_chart_data(rows)` | `db.get_popular(limit)` | DataFrame `[label, username, name, house, followers]`, highest first; `label` is `"Name (@username)"` | `st.bar_chart` |
| extra | `network_html(data, height="600px")` | `db.get_network(username, season=...)` | standalone pyvis HTML page | `st.components.v1.html` |
| – | `node_color(house="", source=None)` | any user dict | hex color: house color, else source color, else gray | anywhere |
| – | `dot_escape(text)` | any label | text safe inside a quoted DOT string | your own DOT |

## Streamlit snippets

```python
# UC-13: degrees of separation (see app/pages/separation.py for the full page)
result = db.get_path(me, other)
if result:
    st.metric("Degrees of separation", result["degrees"])
    st.graphviz_chart(viz.path_dot(result["path"]))

# UC-8: mutual connections
st.graphviz_chart(viz.mutuals_dot(db.get_user(me), db.get_user(other), db.get_mutuals(me, other)))

# UC-12: popular users
df = viz.popular_chart_data(db.get_popular(10))
st.bar_chart(df, x="label", y="followers", horizontal=True, sort="-followers")

# Network graph (season slider)
import streamlit.components.v1 as components
data = db.get_network(me, season=st.slider("Season", 1, 8, 8))
components.html(viz.network_html(data, height="600px"), height=620)
```

`network_html` inlines the vis.js library, so the page works offline. That makes the HTML large (about 700 KB), so build it once per rerun.

## Colors

| What | Rule |
|---|---|
| People | `HOUSE_COLORS` for the 14 houses in the data. Otherwise a `SOURCE_COLORS` fallback: `dataset` (character, no house), `synthetic` (Faker user), `app` (signed up). Otherwise gray. |
| You, in the network | `ME_COLOR` (blue), drawn larger |
| Network edges | `FOLLOWS` purple arrows, `CO_PRESENT` blue lines (thicker means more shared scenes), `MENTIONED` orange dashed arrows |
| Text on a filled node | black or white, whichever reads better (`text_color`) |

Path and network nodes from `db.py` don't carry `source`, so characters without a house show in gray there.

Report bar charts use **one** color (`#257de0`) rather than house colors. Each chart is a single series, and 14 house colors can't all be told apart, especially by colorblind readers. The house goes in the label instead.

## Report figures

The figures are built from `data/csv/` (the data `pipeline/load_db.py` loads), not from Neo4j. They show the loaded data and **don't include app sign-ups or follows made in the app**.

```bash
uv run python report/make_figures.py
```

- Output goes to `report/figures/`, as PNG at 2x and SVG for every figure. Pass `--out DIR` to write somewhere else.
- The three path diagrams need Graphviz (`brew install graphviz` on macOS). Without it, they're skipped with a message and the charts are still built.
- Rerunning on the same machine gives identical files, so they only change when the data changes. A different machine (another Graphviz version, fonts or Python) can produce small byte differences in the files, mostly the path diagrams, so regenerate the committed figures on one machine.
- The numbers in the captions below are typed in by hand. Check them again if the data is regenerated.
- The path diagrams use fixed example chains. If the data changes and a chain is no longer a real shortest path, the script stops and names the broken link instead of drawing a wrong figure.

| File | Suggested caption |
|---|---|
| `dataset_nodes` | Nodes in the graph: 577 characters, 450 synthetic users and 26 locations (1,053 in total). |
| `dataset_relationships` | Relationships by type (11,535 in total). FOLLOWS includes 1,334 seeded and 2,881 synthetic follows. |
| `most_followed` | The ten most-followed users (UC-12), with their house where known. |
| `hops_from_jon_snow` | How many users Jon Snow can reach in 1 to 4 follows (UC-13). Only 88 of the other 1,026 users are within 4 hops, because follows are one-way and most characters follow no one. |
| `path_2_hops` | UC-13 example: Hot Pie reaches Jon Snow in 2 hops, via Gendry. |
| `path_3_hops` | UC-13 example: Jesse Perez, a synthetic user, reaches Olenna Tyrell in 3 hops. |
| `path_4_hops` | UC-13 example at the 4-hop limit: Tyene Sand reaches Hodor through Jaime Lannister, Jon Snow and Bran Stark. |

Some pairs have more than one shortest chain of the same length (Hot Pie can also reach Jon Snow via Arya Stark), so the app can show a different chain with the same number of degrees.
