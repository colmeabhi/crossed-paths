"""
Numbers behind the report figures, computed straight from data/csv (the data load_db.py puts
in Neo4j). No database and no Cypher, so the figures can be rebuilt anywhere.

App sign-ups and follows made in the app are NOT included: these figures describe the loaded data.
"""

import csv
import os
from collections import Counter, deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_DIR = os.path.join(ROOT, "data", "csv")
MAX_HOPS = 4

# Aidan's UC-13 examples (2, 3 and 4 hops). check_chain() proves each is still a real shortest path.
EXAMPLE_CHAINS = [
    ["hot_pie", "gendry", "jon_snow"],
    ["jesse_perez", "grey_worm", "tyrion_lannister", "olenna_tyrell"],
    ["tyene_sand", "jaime_lannister", "jon_snow", "bran_stark", "hodor"],
]


def _rows(csv_dir, name):
    """Every row of one CSV in data/csv as a dict (column name -> value)."""
    with open(os.path.join(csv_dir, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_users(csv_dir=CSV_DIR):
    """{username: {username, name, house, source}}; source is "dataset" or "synthetic"."""
    users = {r["username"]: {"username": r["username"], "name": r["name"], "house": r["house"], "source": "dataset"}
             for r in _rows(csv_dir, "users.csv")}
    for r in _rows(csv_dir, "synthetic_users.csv"):
        users[r["username"]] = {"username": r["username"], "name": r["name"], "house": "", "source": "synthetic"}
    return users


def load_follows(csv_dir=CSV_DIR):
    """{follower: {followed, ...}} from the seeded and synthetic follows."""
    follows = {}
    for name in ("follows_seed.csv", "synthetic_follows.csv"):
        for r in _rows(csv_dir, name):
            follows.setdefault(r["follower"], set()).add(r["followed"])
    return follows


def node_counts(csv_dir=CSV_DIR):
    """How many of each kind of node there are, for the dataset chart."""
    return [("Characters", len(_rows(csv_dir, "users.csv"))),
            ("Synthetic users", len(_rows(csv_dir, "synthetic_users.csv"))),
            ("Locations", len(_rows(csv_dir, "locations.csv")))]


def relationship_counts(csv_dir=CSV_DIR):
    """Relationships by type, as load_db.py creates them, largest first."""
    locations = {r["name"] for r in _rows(csv_dir, "locations.csv")}
    # load_db.py also links each synthetic user to their home region with WAS_AT, so count those too
    synthetic_homes = sum(1 for r in _rows(csv_dir, "synthetic_users.csv") if r["home_location"] in locations)
    counts = {
        "FOLLOWS": len(_rows(csv_dir, "follows_seed.csv")) + len(_rows(csv_dir, "synthetic_follows.csv")),
        "CO_PRESENT": len(_rows(csv_dir, "co_present.csv")),
        "MENTIONED": len(_rows(csv_dir, "mentioned.csv")),
        "WAS_AT": len(_rows(csv_dir, "was_at.csv")) + synthetic_homes,
        "FAMILY": len(_rows(csv_dir, "family.csv")),
    }
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def _distances(follows, start, max_hops):
    """Directed BFS: {username: hops} for everyone within max_hops of start (start itself is 0)."""
    # breadth-first: everyone 1 follow away first, then 2, and so on, so the first time we reach
    # someone is the shortest way there
    dist, queue = {start: 0}, deque([start])
    while queue:
        n = queue.popleft()
        if dist[n] == max_hops:              # don't go past the limit (4, same as the app)
            continue
        for m in follows.get(n, ()):
            if m not in dist:
                dist[m] = dist[n] + 1
                queue.append(m)
    return dist


def hop_counts(follows, start, max_hops=MAX_HOPS):
    """{1: n, 2: n, ..., max_hops: n}: how many people are exactly that many follows away."""
    c = Counter(_distances(follows, start, max_hops).values())
    return {h: c.get(h, 0) for h in range(1, max_hops + 1)}


def shortest_hops(follows, a, b, max_hops=MAX_HOPS):
    """Length of the shortest directed follow path a -> b, or None beyond max_hops (same as db.get_path)."""
    return _distances(follows, a, max_hops).get(b)


def check_chain(follows, chain):
    """Raise ValueError unless every link is a real follow and the chain is a shortest path."""
    for x, y in zip(chain, chain[1:]):                   # each person must really follow the next one
        if y not in follows.get(x, ()):
            raise ValueError(f"{chain[0]} -> {chain[-1]}: {x} does not follow {y}")
    # and there can't be a shorter way, or the app would show a different (shorter) path
    best = shortest_hops(follows, chain[0], chain[-1], max_hops=len(chain) - 1)
    if best != len(chain) - 1:
        raise ValueError(f"{chain[0]} -> {chain[-1]}: {len(chain) - 1} hops is not a shortest path "
                         f"(shortest is {best})")


def top_followed(users, follows, limit=10):
    """Most-followed first, ties by name, shaped like db.get_popular: [{username, name, house, followers}]."""
    c = Counter(b for targets in follows.values() for b in targets)   # followers per person
    rows = [{"username": u, "name": users[u]["name"], "house": users[u]["house"], "followers": n}
            for u, n in c.items() if u in users]
    rows.sort(key=lambda r: (-r["followers"], r["name"]))
    return rows[:limit]
