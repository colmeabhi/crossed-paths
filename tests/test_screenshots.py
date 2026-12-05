"""report/screenshots.py: the scenario table and login detection (no browser needed)."""

import os
import re

import screenshots

ROOT = os.path.join(os.path.dirname(__file__), "..")

STEP_KINDS = {"pick", "click", "toggle", "slider", "type", "follow", "unfollow", "tab", "page", "find_page",
              "expect", "expect_re", "fill", "choose", "remember", "restore"}


def _steps(kind):
    """(shot index, step) for every step of this kind, in SHOTS order."""
    return [(i, step) for i, shot in enumerate(screenshots.SHOTS) for step in shot["steps"] if step[0] == kind]


def test_shot_list_in_order():
    assert [s["name"] for s in screenshots.SHOTS] == [
        "uc01_signup_form", "uc01_signup_success", "uc01_signup_taken",
        "uc02_login_form", "uc02_login_wrong_password", "uc02_login_home",
        "uc13_path_found", "uc13_no_path", "uc13_same_user", "uc13_reverse",
        "network_default", "network_scenes_on", "network_empty",
        "uc07_following", "uc07_followers", "uc09_suggestions",
        "uc05_follow_success", "uc05_follow_already", "uc05_follow_self", "uc06_unfollow",
        "uc08_mutuals", "uc10_all_users", "uc10_all_users_you",
        "uc11_search", "uc11_search_none", "uc12_popular", "uc03_profile", "uc04_edit_profile", "encounters",
        "uc09_no_suggestions"]


def test_shot_names_are_unique():
    names = [s["name"] for s in screenshots.SHOTS]
    assert len(names) == len(set(names))


def test_shots_use_menu_pages_only():
    assert {s["page"] for s in screenshots.SHOTS} == {
        "Log in", "Sign up", "Home", "My Profile",
        "Degrees of separation", "Network graph", "Following and followers", "Suggestions", "Search users",
        "Popular users", "Mutual connections", "All users", "Crossed paths"}


def test_no_shot_shows_a_password():
    # the report must not show passwords: password boxes only ever show dots, and nothing
    # presses the "Show password" eye
    for shot in screenshots.SHOTS:
        for step in shot["steps"] + shot.get("undo", []):
            assert step[:2] != ("click", "Show password"), step


def test_only_the_login_form_shot_types_the_real_password():
    # the real password goes in one box, on a shot that never submits it; every other
    # password box gets a made-up one
    uses_it = [s["name"] for s in screenshots.SHOTS
               if any(screenshots.PASSWORD in step for step in s["steps"] + s.get("undo", []))]
    assert uses_it == ["uc02_login_form"]
    form = next(s for s in screenshots.SHOTS if s["name"] == "uc02_login_form")
    assert ("fill", "Password", screenshots.PASSWORD) in form["steps"]
    assert not any(step[0] == "click" for step in form["steps"])


def test_sign_up_and_login_shots_are_taken_signed_out():
    signed_out = [s["name"] for s in screenshots.shots_for(screenshots.SIGNED_OUT)]
    assert signed_out == ["uc01_signup_form", "uc01_signup_success", "uc01_signup_taken",
                          "uc02_login_form", "uc02_login_wrong_password"]
    assert {s["page"] for s in screenshots.shots_for(screenshots.SIGNED_OUT)} == {"Sign up", "Log in"}


def test_home_shot_comes_first_after_logging_in():
    # uc02_login_home is the page the login lands on, so it's the first shot taken logged in
    first = screenshots.shots_for(screenshots.DEFAULT_USER)[0]
    assert first["name"] == "uc02_login_home"
    assert first["page"] == "Home" and first["heading"] == "ENCORE: Crossed Paths"
    assert ("expect", "Welcome, Arya Stark!") in first["steps"]


def test_every_shot_names_a_heading_only_when_it_differs():
    for shot in screenshots.SHOTS:
        if "heading" in shot:
            assert shot["heading"] != shot["page"], shot["name"]


def test_only_the_success_shot_creates_an_account():
    # every other shot reuses fixed names; the one that saves an account needs a fresh username
    for shot in screenshots.SHOTS:
        steps = shot["steps"]
        if ("click", "Create account") in steps and ("expect", "Account created successfully!") in steps:
            assert ("fill", "Username", screenshots.NEW_USER) in steps, shot["name"]


def test_new_user_is_filled_in():
    step = ("fill", "Username", screenshots.NEW_USER)
    assert screenshots.fill_in(step, "new_1205") == ("fill", "Username", "new_1205")
    assert screenshots.fill_in(("click", "Create account"), "new_1205") == ("click", "Create account")


def test_password_is_filled_in():
    step = ("fill", "Password", screenshots.PASSWORD)
    assert screenshots.fill_in(step, "new_1205", "s3cret-pw") == ("fill", "Password", "s3cret-pw")
    assert screenshots.fill_in(("fill", "Password", "not-her-password"), "new_1205") ==         ("fill", "Password", "not-her-password")


def test_password_step_needs_the_password():
    import pytest
    with pytest.raises(RuntimeError, match="--password"):
        screenshots.fill_in(("fill", "Password", screenshots.PASSWORD), "new_1205")


def test_wrong_password_never_matches_the_real_one():
    # the refused-login shot only works if the password it types is wrong, whatever --password is
    step = ("fill", "Password", screenshots.WRONG_PASSWORD)
    for real in ["s3cret-pw", "not-her-password", "x", "not-not-x"]:
        typed = screenshots.fill_in(step, "new_1205", real)[2]
        assert typed != real and typed != screenshots.WRONG_PASSWORD


def test_refused_login_shot_types_the_wrong_password():
    shot = next(s for s in screenshots.SHOTS if s["name"] == "uc02_login_wrong_password")
    assert ("fill", "Password", screenshots.WRONG_PASSWORD) in shot["steps"]


def test_wrong_password_step_needs_the_password():
    import pytest
    with pytest.raises(RuntimeError, match="--password"):
        screenshots.fill_in(("fill", "Password", screenshots.WRONG_PASSWORD), "new_1205")


def test_as_has_to_match_the_login_user():
    import pytest
    assert screenshots.logged_in_user(None) == screenshots.DEFAULT_USER
    assert screenshots.logged_in_user("will") == "will"
    assert screenshots.logged_in_user(None, "will") == "will"
    assert screenshots.logged_in_user("Arya_Stark ", "arya_stark") == "arya_stark"   # login lowercases
    with pytest.raises(ValueError, match="--as"):
        screenshots.logged_in_user("will", "arya_stark")


def test_every_profile_edit_is_put_back():
    # like follow/unfollow: the script must leave Arya's profile the way it found it
    for shot in screenshots.SHOTS:
        if shot["page"] != "My Profile":
            continue
        for step in shot["steps"]:
            if step[0] == "fill":
                assert ("remember", step[1]) in shot["steps"], shot["name"]
                assert ("restore", step[1]) in shot.get("undo", []), shot["name"]


def test_shot_steps_use_known_actions():
    for shot in screenshots.SHOTS:
        for step in shot["steps"]:
            assert step[0] in STEP_KINDS, (shot["name"], step)


def test_every_new_follow_is_undone_later():
    # the script writes to the database; it has to leave it the way it found it so it can run again
    for i, step in _steps("follow"):
        expects = [s[1] for s in screenshots.SHOTS[i]["steps"] if s[0] == "expect"]
        if any(text.startswith("You now follow") for text in expects):
            assert any(j > i and s[1] == step[1] for j, s in _steps("unfollow")), step


def test_error_shots_check_their_message():
    expected = {
        "uc05_follow_success": "You now follow Beric Dondarrion.",
        "uc05_follow_already": "You already follow Jon Snow.",
        "uc05_follow_self": "You can't follow yourself.",
        "uc06_unfollow": "You unfollowed Beric Dondarrion.",
        "uc11_search_none": 'No users match "zzz".',
        "uc09_no_suggestions": "No suggestions yet.",
        "network_empty": "No links to show for Tyene Sand",
        "uc13_no_path": "No connection found within 4 hops.",
        "uc13_same_user": "That's the same person: 0 degrees.",
        "uc01_signup_success": "Account created successfully!",
        "uc01_signup_taken": "Username already exists.",
        "uc02_login_wrong_password": "Wrong username or password.",
        "uc04_edit_profile": "Profile updated successfully!",
    }
    shots = {s["name"]: s for s in screenshots.SHOTS}
    for name, text in expected.items():
        assert ("expect", text) in shots[name]["steps"], name


def test_shots_for_splits_by_logged_in_user():
    default = [s["name"] for s in screenshots.shots_for(screenshots.DEFAULT_USER)]
    assert "uc13_path_found" in default and "uc05_follow_success" in default
    assert "uc09_no_suggestions" not in default
    assert [s["name"] for s in screenshots.shots_for(screenshots.NO_FOLLOWS_USER)] == ["uc09_no_suggestions"]
    assert screenshots.shots_for("somebody_else") == []


def test_shots_for_can_pick_by_name():
    picked = screenshots.shots_for(screenshots.DEFAULT_USER, only=["uc12_popular", "uc07_following"])
    assert [s["name"] for s in picked] == ["uc07_following", "uc12_popular"]     # SHOTS order, not the given order


def test_handle_pattern_matches_only_exact_username():
    pattern = screenshots.handle_pattern("jon_snow")
    assert pattern.search("Jon Snow · @jon_snow · House Stark")
    assert pattern.search("Jon Snow · @jon_snow")
    assert not pattern.search("Baby Jon Snow · @baby_jon_snow")
    assert not pattern.search("Jon Snow II · @jon_snow_2")


def test_tab_pattern_tells_following_from_followers():
    following = screenshots.tab_pattern("Following")
    assert following.search("Following (7)")
    assert not following.search("Followers (102)")
    assert screenshots.tab_pattern("Followers").search("Followers (102)")


def test_crop_from_top_keeps_the_page_header():
    main = {"x": 300, "y": 0, "width": 980, "height": 2400}
    first = {"x": 316, "y": 250, "width": 950, "height": 90}
    last = {"x": 316, "y": 650, "width": 950, "height": 90}
    assert screenshots.crop(main, first, last, from_top=True) == {
        "x": 300, "y": 0, "width": 980, "height": 740 + screenshots.CROP_PAD}


def test_crop_window_starts_at_the_first_card():
    main = {"x": 300, "y": -900, "width": 980, "height": 2400}
    first = {"x": 316, "y": 100, "width": 950, "height": 90}
    last = {"x": 316, "y": 500, "width": 950, "height": 90}
    assert screenshots.crop(main, first, last, from_top=False) == {
        "x": 300, "y": 100 - screenshots.CROP_PAD, "width": 980, "height": 490 + 2 * screenshots.CROP_PAD}


def test_long_lists_are_capped():
    shots = {s["name"]: s for s in screenshots.SHOTS}
    for name in ("uc07_followers", "uc10_all_users", "uc11_search"):
        first, last = shots[name]["cards"]
        assert 1 <= first <= last and last - first < 8, name
    text, n = shots["uc10_all_users_you"]["cards_up_to"]
    assert text == "(you)" and 1 <= n < 8


def test_every_shot_checks_what_it_shows():
    # a shot with no expect step could save an error banner without anyone noticing
    for shot in screenshots.SHOTS:
        if shot["page"] in ("Degrees of separation", "Mutual connections") or shot["name"] == "network_empty":
            assert any(s[0] in ("expect", "expect_re") for s in shot["steps"]), shot["name"]


def test_all_users_you_finds_its_page():
    # sign-ups that sort before Arya move her to a later page, so the shot can't name a page number
    shot = next(s for s in screenshots.SHOTS if s["name"] == "uc10_all_users_you")
    assert ("find_page", "(you)") in shot["steps"]
    assert not any(s[0] == "page" for s in shot["steps"])


def test_window_up_to_ends_at_the_card():
    assert screenshots.window_up_to(20, 6) == (15, 20)
    assert screenshots.window_up_to(1, 6) == (1, 1)          # first card on a page: title plus that card
    assert screenshots.window_up_to(4, 6) == (1, 4)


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


def test_login_hint_says_how_to_log_in():
    assert "--user and --password" in screenshots.LOGIN_HINT
    assert "DEMO_PASSWORD" in screenshots.LOGIN_HINT


def test_expect_re_patterns_compile():
    for _, step in _steps("expect_re"):
        re.compile(step[1])


# What the Degrees of separation page shows for Tyene Sand -> Hodor (inner text of the main area)
PATH_PAGE = ("Degrees of separation\nThe shortest chain of follows from one person to another, up to 4 hops.\n"
             "From\nTyene Sand (@tyene_sand)\nTo\nHodor (@hodor)\nFind path\n"
             "Tyene Sand → Hodor\nDegrees of separation\n4\n"
             "{chain}\nCheck the reverse direction")


def test_path_shot_accepts_any_shortest_chain():
    # 16 chains tie at 4 hops; Neo4j can return any of them after a fresh load
    shot = next(s for s in screenshots.SHOTS if s["name"] == "uc13_path_found")
    checks = [s for s in shot["steps"] if s[0] in ("expect", "expect_re")]
    for chain in ("Tyene Sand → Jaime Lannister → Jon Snow → Bran Stark → Hodor",
                  "Tyene Sand → Jaime Lannister → Arya Stark → Bran Stark → Hodor",
                  "Tyene Sand → Bronn → Daenerys Targaryen → Bran Stark → Hodor"):
        page = PATH_PAGE.format(chain=chain)
        assert all(screenshots.page_shows(step, page) for step in checks), chain


def test_path_shot_rejects_wrong_length_or_ends():
    shot = next(s for s in screenshots.SHOTS if s["name"] == "uc13_path_found")
    checks = [s for s in shot["steps"] if s[0] in ("expect", "expect_re")]
    for chain in ("Tyene Sand → Jaime Lannister → Bran Stark → Hodor",                  # 3 hops
                  "Tyene Sand → Jaime Lannister → Jon Snow → Bran Stark → Hodor → Bran Stark",
                  "Hodor → Jaime Lannister → Jon Snow → Bran Stark → Tyene Sand"):
        assert not all(screenshots.page_shows(step, PATH_PAGE.format(chain=chain)) for step in checks), chain
    # the heading "Tyene Sand → Hodor" alone is not a chain, and the title's caption is not the metric
    no_result = "Degrees of separation\nThe shortest chain of follows, up to 4 hops.\nTyene Sand → Hodor"
    assert not any(screenshots.page_shows(step, no_result) for step in checks)


def test_path_shots_check_ends_and_degrees_not_middle_names():
    shots = {s["name"]: s for s in screenshots.SHOTS}
    for name, first, last, hops in (("uc13_path_found", "Tyene Sand", "Hodor", 4),
                                    ("uc13_reverse", "Allison Hill", "Tyrion Lannister", 2)):
        steps = shots[name]["steps"]
        assert ("expect_re", screenshots.chain_pattern(first, last, hops)) in steps, name
        assert ("expect_re", screenshots.degrees_pattern(hops)) in steps, name
        assert not any(s[0] == "expect" and "→" in s[1] for s in steps), name


def test_degrees_pattern_matches_only_that_number():
    assert screenshots.page_shows(("expect_re", screenshots.degrees_pattern(4)), "Degrees of separation\n4\n")
    assert not screenshots.page_shows(("expect_re", screenshots.degrees_pattern(4)), "Degrees of separation\n3\n")
    assert not screenshots.page_shows(("expect_re", screenshots.degrees_pattern(4)), "Degrees of separation\n40")


def test_page_shows_plain_expect_is_substring():
    assert screenshots.page_shows(("expect", "You now follow"), "x\nYou now follow Beric Dondarrion.")
    assert not screenshots.page_shows(("expect", "You now follow"), "You unfollowed Beric Dondarrion.")
