"""report/screenshots.py: the scenario table and login detection (no browser needed)."""

import os

import screenshots

ROOT = os.path.join(os.path.dirname(__file__), "..")


def test_shots_cover_both_pages():
    assert [s["name"] for s in screenshots.SHOTS] == [
        "uc13_path_found", "uc13_no_path", "uc13_same_user", "uc13_reverse",
        "network_default", "network_scenes_on", "network_empty"]
    assert {s["page"] for s in screenshots.SHOTS} == {"Degrees of separation", "Network graph"}


def test_shot_steps_use_known_actions():
    for shot in screenshots.SHOTS:
        for step in shot["steps"]:
            assert step[0] in {"pick", "click", "toggle", "slider"}, (shot["name"], step)


def test_login_step_skipped_when_already_logged_in():
    assert screenshots.needs_login("Home\nDegrees of separation\nNetwork graph\nLog out") is False
    assert screenshots.needs_login("Log in\nUsername\nPassword\nSign up") is True


def test_script_has_no_project_dependency():
    with open(os.path.join(ROOT, "pyproject.toml")) as f:
        assert "playwright" not in f.read().lower()


def test_option_pattern_matches_only_exact_username():
    pattern = screenshots.option_pattern("jon_snow")
    assert pattern.search("Jon Snow (@jon_snow)")
    assert not pattern.search("Baby Jon Snow (@baby_jon_snow)")


def test_login_hint_explains_both_ways_in():
    assert "--user and --password" in screenshots.LOGIN_HINT
    assert 'st.session_state.setdefault("username", "arya_stark")' in screenshots.LOGIN_HINT
    assert "don't commit" in screenshots.LOGIN_HINT
