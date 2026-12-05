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
- Helpers return a DOT string or an HTML string. The page decides how to show it.
- Helpers never query the database. If a page needs other data, add a `db.py` function first ([contributing.md](contributing.md)).

## Helpers

| UC | Function | Fed by | Returns | Show it with |
|---|---|---|---|---|
| 13 | `path_dot(path)` | `db.get_path(a, b)["path"]` | DOT string: a left-to-right chain, arrows labeled "follows" | `st.graphviz_chart` |
| 8 | `mutuals_dot(a, b, users, cap=15)` | `a`, `b`: user summaries or `db.get_user(...)`; `users`: `db.get_mutuals(a, b)` | DOT string: A on the left, B on the right, shared follows in the middle, plus a "+N more" node past `cap` | `st.graphviz_chart` |
| extra | `filter_network(data, edge_types)` | `db.get_network(...)` | the same shape, keeping only the chosen link types and dropping people left with no link (never you) | pass to `network_html` |
| extra | `network_html(data, height="600px", me=None)` | `db.get_network(...)`, usually through `filter_network`; `me` is the logged-in username | standalone pyvis HTML page | `st.iframe(html, height=620)` |
| extra | `network_legend_html(show_me=False)` | whether your node is in the graph | HTML legend for the three link types (`EDGE_LABELS`), plus a "You" swatch when `show_me` | `st.html` |
| – | `node_color(house="")` | any user dict | hex color: house color, else gray | anywhere |
| – | `dot_escape(text)` | any label | text safe inside a quoted DOT string | your own DOT |
| – | `md_escape(text)` | any name or username | text that shows literally in Markdown (`st.write`, `st.subheader`, `st.info`, `st.error`), including Streamlit's `:color[...]` and `$math$` | wrap every user-supplied name |

## Streamlit snippets

```python
# UC-13: degrees of separation (see app/pages/separation.py for the full page)
result = db.get_path(me, other)
if result:
    st.metric("Degrees of separation", result["degrees"])
    st.graphviz_chart(viz.path_dot(result["path"]))

# UC-8: mutual connections
st.graphviz_chart(viz.mutuals_dot(db.get_user(me), db.get_user(other), db.get_mutuals(me, other)))

# Network graph (see app/pages/network.py for the full page)
data = db.get_network(me, season=st.slider("Season", 1, 8, 8))
shown = viz.filter_network(data, {"FOLLOWS", "MENTIONED"})
st.html(viz.network_legend_html(show_me=True))
st.iframe(viz.network_html(shown, height="600px", me=me), height=620)
```

`network_html` inlines the vis.js library, so the page works offline. That makes the HTML large (about 700 KB). The network page caches it, and the `get_network` result, for 60 seconds with `st.cache_data`, so toggles and reruns don't rebuild or re-query. A follow made on another page shows up in the graph within a minute.

Use `st.iframe`, not `st.components.v1.html`: Streamlit 1.67 prints a deprecation warning for the old call. `st.iframe` exists in every Streamlit version this project allows (1.65 and up).

## Network page

`app/pages/network.py` shows one person's neighborhood from `db.get_network`:

- **Whose network:** the logged-in user by default; type to pick anyone else (handy for report screenshots).
- **Season** (1 to 8, default 8): hides shared scenes and story follows that started later. Follows made in the app or by the synthetic data show at every season.
- **People shown** (10 to 50, default 30): counts everyone drawn, including the person whose network it is. People they follow come first, then their strongest other connections.
- **Show:** Follows and Mentions are on at first. Shared scenes is off because for popular characters it turns the graph into a hairball. Turn it on to see who shared scenes.

Above the graph: a legend and a count of people and links. When nothing is left to draw, the page says so instead of showing a lone dot.

## Colors

| What | Rule |
|---|---|
| People | `HOUSE_COLORS` for the 14 houses in the data. Everyone else is gray (`DEFAULT_COLOR`). |
| You, in the network | `ME_COLOR` (blue) with a thick border, and "(you)" in the tooltip, in your own network or anyone else's |
| Whose network it is | drawn larger than everyone else (blue too when it's yours) |
| Network edges | `FOLLOWS` purple arrows, `CO_PRESENT` faded blue lines (thicker means more shared scenes, 3px at most), `MENTIONED` orange dashed arrows |
| Text on a filled node | black or white, whichever reads better (`text_color`) |

Shared scenes are faded (35% opacity) because there are far more of them than any other link. Jon Snow's season 8 network has 223 shared-scene links against 84 follows, and drawn at full strength they hide everything else.

Report bar charts use **one** color (`#257de0`) rather than house colors. Each chart is a single series, and 14 house colors can't all be told apart, especially by colorblind readers. The house goes in the label instead.

## Report figures

The figures are built from `data/csv/` (the data `pipeline/load_db.py` loads), not from Neo4j. They show the loaded data and **don't include app sign-ups or follows made in the app**.

```bash
uv run python report/make_figures.py
```

- Output goes to `report/figures/`, as a PNG at 2x for every figure. Pass `--out DIR` to write somewhere else.
- The three path diagrams and the schema need Graphviz: `winget install Graphviz.Graphviz` on Windows (open a new terminal afterwards; if `dot` still isn't found, add `C:\Program Files\Graphviz\bin` to the PATH), or `brew install graphviz` on macOS. Without it, they're skipped with a message and the charts are still built.
- Rerunning on the same machine gives identical files, so they only change when the data changes. A different machine (another Graphviz version, fonts or Python) can produce small byte differences in the files, mostly the path diagrams, so regenerate the committed figures on one machine.
- The numbers in the captions below are typed in by hand. Check them again if the data is regenerated.
- The path diagrams use fixed example chains. If the data changes and a chain is no longer a real shortest path, the script stops and names the broken link instead of drawing a wrong figure.

| File | Suggested caption |
|---|---|
| `dataset_nodes` | Nodes in the graph: 577 characters, 450 synthetic users and 26 locations (1,053 in total). |
| `dataset_relationships` | Relationships by type (11,535 in total). FOLLOWS includes 1,334 seeded and 2,881 synthetic follows. |
| `most_followed` | The ten most-followed users (UC-12), with their house where known. |
| `hops_from_jon_snow` | How many users Jon Snow can reach in 1 to 4 follows (UC-13). Only 88 of the other 1,026 users are within 4 hops, because follows are one-way and most characters follow no one. |
| `schema` | Graph schema: User and Location nodes and the five relationship types with their key properties. CO_PRESENT has no direction; the others point from the user who follows, mentions, is family of, or was at. |
| `path_2_hops` | UC-13 example: Hot Pie reaches Jon Snow in 2 hops, via Gendry. |
| `path_3_hops` | UC-13 example: Jesse Perez, a synthetic user, reaches Olenna Tyrell in 3 hops. |
| `path_4_hops` | UC-13 example at the 4-hop limit: Tyene Sand reaches Hodor through Jaime Lannister, Jon Snow and Bran Stark. |

Some pairs have more than one shortest chain of the same length (Hot Pie can also reach Jon Snow via Arya Stark), so the app can show a different chain with the same number of degrees. Which one it shows depends on the order Neo4j stored the follows in, so it can change after `load_db.py --reset`.

## Report screenshots

`report/screenshots.py` takes the report screenshots from the running app, as 2x PNGs in `report/screenshots/` (git ignores that folder). Pass `--out DIR` to save them somewhere else.

| Shots | What they show |
|---|---|
| `uc01_signup_form`, `uc01_signup_success`, `uc01_signup_taken` | UC-1: a filled-in Sign up form (passwords as dots), a new account created, and `jon_snow` refused as taken. Taken signed out, before the script logs in |
| `uc02_login_form`, `uc02_login_wrong_password`, `uc02_login_home` | UC-2: the Log in form filled in for `arya_stark` (the real password, shown only as dots, not submitted), a wrong password refused with "Wrong username or password.", and Home with "Welcome, Arya Stark!" right after the script's own login. The first two are taken signed out |
| `uc13_path_found`, `uc13_no_path`, `uc13_same_user`, `uc13_reverse` | UC-13: Tyene Sand to Hodor (4), Emily Bennett to Bryan Gomez (none), Jon Snow to himself, Tyrion Lannister to Allison Hill and back |
| `network_default`, `network_scenes_on`, `network_empty` | Network graph for Jon Snow, with shared scenes on, and Tyene Sand at season 1 |
| `uc07_following`, `uc07_followers` | UC-7: Arya's two lists (Followers cropped to the first 6 cards) |
| `uc09_suggestions` | UC-9: Arya's suggestions with the reason line under each |
| `uc05_follow_success`, `uc05_follow_already`, `uc05_follow_self` | UC-5: follow Beric Dondarrion from Suggestions, then the two error messages (Jon Snow on Popular, Arya on herself) |
| `uc06_unfollow` | UC-6: unfollow Beric again from the Following tab |
| `uc08_mutuals` | UC-8: Arya and Jon Snow |
| `uc10_all_users`, `uc10_all_users_you` | UC-10: the top of page 1, and the page where Arya's card says "(you)" (the script steps through pages until it finds her), cropped to end at her card |
| `uc11_search`, `uc11_search_none` | UC-11: "ary" (partial match) and "zzz" (no match) |
| `uc12_popular` | UC-12: the top 10 |
| `uc03_profile`, `uc04_edit_profile` | UC-3: Arya's profile. UC-4: her bio changed and saved (the script puts the old bio back afterwards) |
| `encounters` | Crossed paths for Arya |
| `uc09_no_suggestions` | UC-9 empty state, for `will`, who follows nobody (taken in a second run, see below) |

```bash
uvx --with playwright python -m playwright install chromium   # once per machine
uvx --with playwright python report/screenshots.py --user arya_stark --password <DEMO_PASSWORD>
```

- Start the app first, with Neo4j loaded: `uv run python -m streamlit run app/Home.py --client.toolbarMode viewer`. The flag hides the Deploy button so it doesn't end up in the shots.
- Both commands run through Python, so they work the same on Mac and Windows (see the README for why).
- Log in with `--user <username> --password <password>`: any loaded user, like `arya_stark`, with `DEMO_PASSWORD` from `.env`. The default run needs the password even for the signed-out shots, because `uc02_login_form` types it into the login form. The script always logs in as `--user`, so `--as` can only repeat it; a different name stops the run with an error.
- Each shot belongs to one logged-in user, and a run only takes that user's shots. `uc09_no_suggestions` needs someone who follows nobody, so run again with `--user will`. `--user` sets who the shots are for.
- `--only uc05_follow_self,uc12_popular` retakes just those shots.
- **The run writes to the database.** `uc05_follow_success` makes Arya follow Beric Dondarrion and `uc06_unfollow` removes that follow, and `uc04_edit_profile` restores Arya's bio after its shot, so those end where they started. `uc01_signup_success` does create an account; it is named `new_` plus the date and time so reruns never clash (`--new-user NAME` picks the name). `load_db.py --reset` keeps sign-ups, so remove old ones in Neo4j Browser if you want: `MATCH (u:User) WHERE u.username STARTS WITH 'new_' DETACH DELETE u`. If a run stops between the two, unfollow Beric on the Following page before running again (`uc09_suggestions` stops the run if Beric isn't suggested).
- The script picks people by exact username and clicks the button on the card that shows that `@username`. Some shots also check for a message (like "You can't follow yourself."). If a step can't find its control, picks the wrong person or the message is missing, it stops and names the screenshot rather than saving a wrong one.
- The UC-13 path shots don't check the names in the middle of the chain: Tyene Sand has 16 equally short chains to Hodor, and Neo4j can return any of them after `load_db.py --reset`. They check that the chain starts and ends with the right people and has the right number of hops, and that the Degrees of separation number matches (`expect_re` steps).
- Long lists are cropped to a few whole cards (the `cards` setting in `SHOTS`) so each image fits on a report page.
- Password boxes only ever show dots: no shot presses the eye button that reveals them (a test checks this). The real password is typed only on `uc02_login_form`, which never submits it; the refused-login shot types `not-` plus the real password, so it can never be right by accident.
- Playwright runs through `uvx`, so it isn't a project dependency. `--chromium PATH` uses a Chromium you already have instead of the one Playwright downloads.
