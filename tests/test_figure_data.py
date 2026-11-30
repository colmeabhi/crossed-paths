"""report/figure_data.py: numbers for the report figures, computed from data/csv (no database)."""

import pytest

import figure_data as fd


@pytest.fixture(scope="module")
def users():
    return fd.load_users()


@pytest.fixture(scope="module")
def follows():
    return fd.load_follows()


def test_node_counts():
    counts = fd.node_counts()
    assert counts == [("Characters", 577), ("Synthetic users", 450), ("Locations", 26)]
    assert sum(n for _, n in counts) == 1053


def test_relationship_counts():
    counts = fd.relationship_counts()
    assert counts == [("CO_PRESENT", 4236), ("FOLLOWS", 4215), ("MENTIONED", 1428),
                      ("WAS_AT", 1417), ("FAMILY", 239)]
    assert sum(n for _, n in counts) == 11535


def test_load_users_has_house_and_source(users):
    assert len(users) == 1027
    assert users["jon_snow"] == {"username": "jon_snow", "name": "Jon Snow", "house": "Stark", "source": "dataset"}
    assert users["jesse_perez"]["source"] == "synthetic" and users["jesse_perez"]["house"] == ""


def test_hop_counts_from_jon_snow(follows):
    assert fd.hop_counts(follows, "jon_snow") == {1: 34, 2: 37, 3: 14, 4: 3}


def test_hop_counts_always_has_every_key():
    assert fd.hop_counts({}, "nobody") == {1: 0, 2: 0, 3: 0, 4: 0}


@pytest.mark.parametrize("a, b, n", [
    ("hot_pie", "jon_snow", 2),
    ("jesse_perez", "olenna_tyrell", 3),
    ("tyene_sand", "hodor", 4),
    ("allison_hill", "tyrion_lannister", 2),
    ("tyrion_lannister", "allison_hill", None),
    ("emily_bennett", "bryan_gomez", None),
    ("jon_snow", "jon_snow", 0),
])
def test_shortest_hops_examples(follows, a, b, n):
    assert fd.shortest_hops(follows, a, b) == n


def test_example_chains_are_valid(follows):
    assert [len(c) - 1 for c in fd.EXAMPLE_CHAINS] == [2, 3, 4]
    for chain in fd.EXAMPLE_CHAINS:
        fd.check_chain(follows, chain)          # raises if not real or not shortest


def test_check_chain_rejects_missing_edge(follows):
    with pytest.raises(ValueError) as e:
        fd.check_chain(follows, ["hot_pie", "jon_snow"])
    assert "hot_pie" in str(e.value) and "jon_snow" in str(e.value)


def _longer_real_chain(follows):
    """A real follow chain a -> x -> b where a also follows b directly (so 2 hops isn't shortest)."""
    for a in sorted(follows):
        for x in sorted(follows[a]):
            for b in sorted(follows.get(x, ())):
                if b != a and b in follows[a]:
                    return [a, x, b]
    raise AssertionError("no such chain in the data")


def test_check_chain_rejects_non_shortest(follows):
    with pytest.raises(ValueError, match="not a shortest path"):
        fd.check_chain(follows, _longer_real_chain(follows))


def test_top_followed(users, follows):
    rows = fd.top_followed(users, follows)
    assert [(r["username"], r["followers"]) for r in rows] == [
        ("jon_snow", 166), ("daenerys_targaryen", 146), ("tyrion_lannister", 137),
        ("jaime_lannister", 130), ("sansa_stark", 107), ("arya_stark", 102),
        ("cersei_lannister", 99), ("jorah_mormont", 85), ("davos_seaworth", 78),
        ("sandor_clegane", 77)]
    assert rows[0] == {"username": "jon_snow", "name": "Jon Snow", "house": "Stark", "followers": 166}


def test_top_followed_ties_by_name():
    users = {u: {"username": u, "name": n, "house": "", "source": "dataset"}
             for u, n in [("zed", "Aaron"), ("abe", "Zara"), ("f", "F")]}
    follows = {"f": {"zed", "abe"}}
    assert [r["username"] for r in fd.top_followed(users, follows)] == ["zed", "abe"]
