"""
Take the report screenshots (UC-1 to UC-13, the network and Crossed paths pages) from the running app.

    uv run python -m streamlit run app/Home.py                        # in one terminal
    uvx --with playwright python -m playwright install chromium       # once per machine
    uvx --with playwright python report/screenshots.py --user U --password P [--as USER] [--only a,b]

Playwright comes from uvx, so it is not a project dependency. The script logs in through the
login page with --user/--password (any loaded user, with DEMO_PASSWORD from .env), then clicks
through the sidebar like a person (opening a URL directly would start a new, logged-out session).

Most shots are taken as arya_stark. The sign-up and login shots (UC-1, UC-2) are taken first, before
logging in, in the same run; uc02_login_home is the Home page right after the script logs in. uc09_no_suggestions needs someone who follows nobody, so it runs on its own: log
in with --user will.

Some shots write to the database: uc05_follow_success follows Beric Dondarrion and uc06_unfollow
unfollows him again, and uc04_edit_profile puts Arya's bio back after its shot, so a full run
leaves the data the way it found it. The one exception is uc01_signup_success, which has to create
an account: it is named after --new-user (by default new_ and the date and time, so a rerun never
clashes with the last one).
PNGs (2x) go to report/screenshots/, which git ignores.
"""

import argparse
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "screenshots")

DEFAULT_USER = "arya_stark"      # who the shots are taken as, unless a shot says otherwise
NO_FOLLOWS_USER = "will"         # follows nobody, so Suggestions shows its empty state
SIGNED_OUT = "(signed out)"      # a shot's "user" for pages taken before logging in (Sign up)
NEW_USER = "{new_user}"          # stands for --new-user in a step: the account uc01_signup_success creates
PASSWORD = "{password}"          # stands for --password in a step (the login form shot; the box shows only dots)
WRONG_PASSWORD = "{wrong_password}"  # stands for a password that is never --password (the refused login shot)

SEPARATION, NETWORK = "Degrees of separation", "Network graph"
LOGIN, SIGNUP, HOME, PROFILE = "Log in", "Sign up", "Home", "My Profile"
CONNECTIONS, SUGGESTIONS, SEARCH = "Following and followers", "Suggestions", "Search users"
POPULAR, MUTUALS, ALL_USERS, ENCOUNTERS = "Popular users", "Mutual connections", "All users", "Crossed paths"

MAIN = '[data-testid="stMainBlockContainer"]'
# a person card is a bordered st.container: a vertical block sitting right inside a layout wrapper
CARD = '[data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]'
STATUS = '[data-testid="stStatusWidget"]'
CROP_PAD = 12                   # px of space kept around cropped cards

# Each step: ("pick", widget label, username) | ("click", button text) | ("toggle", pill text)
#            | ("slider", label, value, minimum) | ("type", text box label, text)
#            | ("follow", username) | ("unfollow", username)   (the button on that person's card)
#            | ("tab", tab name) | ("page", number) (All users) | ("expect", text that must show)
#            | ("expect_re", regex that must match somewhere on the page; ^ and $ match at each line)
#            | ("find_page", text) (All users: step through the pages until the text shows)
#            | ("fill", box label, text) (no Enter, which would submit a form) | ("choose", label, option)
#            | ("remember", box label) | ("restore", box label) (put back what remember saw)
# Optional per shot: "user" (who must be logged in, default DEFAULT_USER; SIGNED_OUT for Sign up and Log in),
# "heading": the page's title when it isn't the menu label (Home's title is the app name),
# "undo": steps run after the screenshot, to put the data back the way it was,
# "cards": (first, last) to crop a long list to those cards (1-based; 1 keeps the page title), and
# "cards_up_to": (text, n) to crop to the card showing the text and up to n - 1 cards before it.
def chain_pattern(first, last, hops):
    """Regex for the Degrees of separation chain line: first → … → last with exactly `hops` arrows.

    The middle names aren't fixed: several chains can tie for shortest, and which one Neo4j's
    shortestPath returns depends on storage order. The heading "First → Last" has only one arrow,
    so it can't match a longer chain.
    """
    middle = r"(?: → [^→\n]+)" + f"{{{hops - 1}}}"
    return rf"^{re.escape(first)}{middle} → {re.escape(last)}$"


def degrees_pattern(n):
    """Regex for the "Degrees of separation" metric showing n (not the page title and its caption)."""
    return rf"Degrees of separation\s*{n}(?!\d)"


SHOTS = [
    # UC-1, taken before logging in. The password boxes only ever show dots.
    {"name": "uc01_signup_form", "page": SIGNUP, "user": SIGNED_OUT,
     "steps": [("fill", "Full name", "Samwell Tarly"), ("fill", "Username", "samwell_reads"),
               ("fill", "Email", "sam@citadel.example"), ("fill", "Password", "heartsbane"),
               ("fill", "Confirm password", "heartsbane"), ("fill", "Bio (optional)", "Maester in training."),
               ("choose", "Home region", "The Reach")]},
    {"name": "uc01_signup_success", "page": SIGNUP, "user": SIGNED_OUT,
     "steps": [("fill", "Full name", "Samwell Tarly"), ("fill", "Username", NEW_USER),
               ("fill", "Email", "sam@citadel.example"), ("fill", "Password", "heartsbane"),
               ("fill", "Confirm password", "heartsbane"), ("choose", "Home region", "The Reach"),
               ("click", "Create account"), ("expect", "Account created successfully!")]},
    {"name": "uc01_signup_taken", "page": SIGNUP, "user": SIGNED_OUT,
     "steps": [("fill", "Full name", "Jon Snow"), ("fill", "Username", "jon_snow"),
               ("fill", "Email", "jon@wall.example"), ("fill", "Password", "longclaw1"),
               ("fill", "Confirm password", "longclaw1"), ("choose", "Home region", "The North"),
               ("click", "Create account"), ("expect", "Username already exists.")]},

    # UC-2, also signed out. The form shot fills in the real login but doesn't press Log in: the
    # script's own login does that right after, and uc02_login_home shows where it lands.
    {"name": "uc02_login_form", "page": LOGIN, "user": SIGNED_OUT,
     "steps": [("fill", "Username", DEFAULT_USER), ("fill", "Password", PASSWORD)]},
    {"name": "uc02_login_wrong_password", "page": LOGIN, "user": SIGNED_OUT,
     "steps": [("fill", "Username", DEFAULT_USER), ("fill", "Password", WRONG_PASSWORD),
               ("click", "Log in"), ("expect", "Wrong username or password.")]},
    {"name": "uc02_login_home", "page": HOME, "heading": "ENCORE: Crossed Paths",
     "steps": [("expect", "Welcome, Arya Stark!"), ("expect", "@arya_stark")]},

    {"name": "uc13_path_found", "page": SEPARATION,
     "steps": [("pick", "From", "tyene_sand"), ("pick", "To", "hodor"), ("click", "Find path"),
               # 16 chains tie at 4 hops and Neo4j may return any of them, so don't pin the middle names
               ("expect_re", chain_pattern("Tyene Sand", "Hodor", 4)), ("expect_re", degrees_pattern(4))]},
    {"name": "uc13_no_path", "page": SEPARATION,
     "steps": [("pick", "From", "emily_bennett"), ("pick", "To", "bryan_gomez"), ("click", "Find path"),
               ("expect", "No connection found within 4 hops.")]},
    {"name": "uc13_same_user", "page": SEPARATION,
     "steps": [("pick", "From", "jon_snow"), ("pick", "To", "jon_snow"), ("click", "Find path"),
               ("expect", "That's the same person: 0 degrees.")]},
    {"name": "uc13_reverse", "page": SEPARATION,
     "steps": [("pick", "From", "tyrion_lannister"), ("pick", "To", "allison_hill"), ("click", "Find path"),
               ("click", "Check the reverse direction"),
               ("expect_re", chain_pattern("Allison Hill", "Tyrion Lannister", 2)),
               ("expect_re", degrees_pattern(2))]},
    {"name": "network_default", "page": NETWORK,
     "steps": [("pick", "Whose network", "jon_snow")]},
    {"name": "network_scenes_on", "page": NETWORK,
     "steps": [("pick", "Whose network", "jon_snow"), ("toggle", "Shared scenes")]},
    {"name": "network_empty", "page": NETWORK,
     "steps": [("pick", "Whose network", "tyene_sand"), ("slider", "Season", 1, 1),
               ("expect", "No links to show for Tyene Sand")]},

    # UC-5 to UC-12. Keep this order: the follow and unfollow shots change the data in between.
    {"name": "uc07_following", "page": CONNECTIONS, "steps": []},
    {"name": "uc07_followers", "page": CONNECTIONS, "steps": [("tab", "Followers")], "cards": (1, 6)},
    {"name": "uc09_suggestions", "page": SUGGESTIONS, "steps": [("expect", "Beric Dondarrion")]},
    # Beric drops off Suggestions once followed; the message shows at the top of the page instead
    {"name": "uc05_follow_success", "page": SUGGESTIONS,
     "steps": [("follow", "beric_dondarrion"), ("expect", "You now follow Beric Dondarrion.")],
     "cards": (1, 4)},
    {"name": "uc05_follow_already", "page": POPULAR,
     "steps": [("follow", "jon_snow"), ("expect", "You already follow Jon Snow.")], "cards": (1, 4)},
    {"name": "uc05_follow_self", "page": SEARCH,
     "steps": [("type", "Name or username", "arya"), ("follow", "arya_stark"),
               ("expect", "You can't follow yourself.")]},
    {"name": "uc06_unfollow", "page": CONNECTIONS,
     "steps": [("unfollow", "beric_dondarrion"), ("expect", "You unfollowed Beric Dondarrion.")]},
    {"name": "uc08_mutuals", "page": MUTUALS,
     "steps": [("pick", "First person", "arya_stark"), ("pick", "Second person", "jon_snow"),
               ("expect", "followed by both Arya Stark and Jon Snow")]},
    {"name": "uc10_all_users", "page": ALL_USERS, "steps": [], "cards": (1, 5)},
    # sign-ups that sort before Arya push her to a later page, so look for her instead of fixing the page
    {"name": "uc10_all_users_you", "page": ALL_USERS,
     "steps": [("find_page", "(you)")], "cards_up_to": ("(you)", 6)},
    {"name": "uc11_search", "page": SEARCH, "steps": [("type", "Name or username", "ary")], "cards": (1, 6)},
    {"name": "uc11_search_none", "page": SEARCH,
     "steps": [("type", "Name or username", "zzz"), ("expect", 'No users match "zzz".')]},
    {"name": "uc12_popular", "page": POPULAR, "steps": []},
    {"name": "uc03_profile", "page": PROFILE, "steps": [("expect", "@arya_stark")]},
    {"name": "uc04_edit_profile", "page": PROFILE,
     "steps": [("remember", "Bio (optional)"), ("fill", "Bio (optional)", "A girl has no name."),
               ("click", "Save changes"), ("expect", "Profile updated successfully!")],
     "undo": [("restore", "Bio (optional)"), ("click", "Save changes"),
              ("expect", "Profile updated successfully!")]},
    {"name": "encounters", "page": ENCOUNTERS, "steps": []},
    {"name": "uc09_no_suggestions", "page": SUGGESTIONS, "user": NO_FOLLOWS_USER,
     "steps": [("expect", "No suggestions yet."), ("expect", "See all popular users")]},
]


LOGIN_HINT = ("The app shows the login page. Pass --user and --password: any loaded user, like "
              "arya_stark, with DEMO_PASSWORD from .env.")


def needs_login(page_text):
    """True when the login form is showing instead of the logged-in menu."""
    return "Log in" in page_text and SEPARATION not in page_text


def shots_for(user, only=None):
    """The shots to take while `user` is logged in, in SHOTS order. `only`: limit to these names.

    shots_for(SIGNED_OUT) gives the ones taken before logging in.
    """
    return [s for s in SHOTS if s.get("user", DEFAULT_USER) == user and (not only or s["name"] in only)]


def wrong_password(password):
    """A password that can't be the real one: the real one with "not-" in front."""
    return "not-" + password


def fill_in(step, new_user, password=None):
    """The step with NEW_USER replaced by the --new-user username, PASSWORD by --password and
    WRONG_PASSWORD by a password that differs from --password."""
    if (PASSWORD in step or WRONG_PASSWORD in step) and not password:
        raise RuntimeError("this shot types a login password: pass --password")
    swap = {NEW_USER: new_user, PASSWORD: password,
            WRONG_PASSWORD: wrong_password(password) if password else None}
    return tuple(swap.get(part, part) if isinstance(part, str) else part for part in step)


def logged_in_user(user, as_user=None):
    """Who the shots are taken as. The script always logs in as --user, so --as has to match it
    (a mismatch would check one user's pages against another user's names). Lowercased, like login."""
    user = user.strip().lower() if user else None
    as_user = as_user.strip().lower() if as_user else None
    if user and as_user and user != as_user:
        raise ValueError(f"--as {as_user} doesn't match --user {user}: the script logs in as --user, "
                         "so leave --as out")
    return as_user or user or DEFAULT_USER


def option_pattern(username):
    """Matches only the picker option for exactly this username ("Name (@username)")."""
    return re.compile(rf"\(@{re.escape(username)}\)$")


def handle_pattern(username):
    """Matches the name line of exactly this person's card ("Name · @username · House X")."""
    return re.compile(rf"@{re.escape(username)}(?: ·|$)")


def tab_pattern(name):
    """Matches a tab by its name, ignoring the count after it ("Following (7)")."""
    return re.compile(rf"^{re.escape(name)}(?: \(|$)")


def crop(main, first, last, from_top):
    """Clip box (page pixels) for a list cut down to the cards from `first` to `last` (bounding boxes).

    from_top keeps everything above the first card too (title, caption, controls).
    """
    bottom = last["y"] + last["height"] + CROP_PAD
    top = main["y"] if from_top else first["y"] - CROP_PAD
    return {"x": main["x"], "y": top, "width": main["width"], "height": bottom - top}


def window_up_to(card, n):
    """(first, last) for a crop that ends at `card` and keeps up to n - 1 cards before it (1-based)."""
    return max(1, card - n + 1), card


def page_shows(step, page_text):
    """True when an ("expect", text) or ("expect_re", regex) step is satisfied by the page text."""
    if step[0] == "expect_re":
        return re.search(step[1], page_text, re.MULTILINE) is not None
    return step[1] in page_text


def _widget(page, testid, label):
    """Find a Streamlit widget by its type (like "stSelectbox") and the label shown above it."""
    return page.locator(f'[data-testid="{testid}"]').filter(has_text=label).first


def _card_button(page, username, button):
    """The Follow or Unfollow button on this person's card (a visible card, so not one in a hidden tab)."""
    name_line = page.locator('[data-testid="stMarkdown"]').filter(has_text=handle_pattern(username))
    target = page.get_by_role("button", name=button, exact=True)
    card = page.locator(MAIN).locator(CARD).filter(visible=True).filter(has=name_line).filter(has=target)
    return card.first.get_by_role("button", name=button, exact=True)


_remembered = {}                  # box label -> what it held at a ("remember", label) step


def _do(page, step):
    """Do one step from SHOTS in the browser."""
    kind = step[0]
    if kind in ("fill", "remember", "restore"):
        # by label inside the main area, so "Password" is the box and not its "Show password" toggle
        box = page.locator(MAIN).get_by_label(step[1], exact=True)
        if kind == "remember":
            _remembered[step[1]] = box.input_value()
            return
        box.fill(step[2] if kind == "fill" else _remembered[step[1]])
    elif kind == "choose":
        _widget(page, "stSelectbox", step[1]).click()
        page.keyboard.type(step[2])                   # the list is long and only part of it is drawn
        page.get_by_role("option", name=step[2], exact=True).click()
    elif kind == "pick":
        box = _widget(page, "stSelectbox", step[1])
        box.click()
        page.keyboard.type(step[2])                   # search is loose: "jon_snow" also finds baby_jon_snow
        page.get_by_role("option", name=option_pattern(step[2])).first.click()
        page.wait_for_timeout(600)
        # double check the box shows the right person before taking any screenshot
        if not option_pattern(step[2]).search(box.locator("input").input_value().strip()):
            raise RuntimeError(f"picked the wrong person for {step[1]}: wanted @{step[2]}")
    elif kind in ("click", "toggle"):
        page.get_by_role("button", name=step[1], exact=True).click()
    elif kind == "slider":
        _, label, value, minimum = step
        handle = _widget(page, "stSlider", label).get_by_role("slider")
        # sliders are easier with the keyboard: Home jumps to the minimum, then step right
        handle.focus()
        page.keyboard.press("Home")
        for _ in range(value - minimum):
            page.keyboard.press("ArrowRight")
    elif kind == "type":
        box = _widget(page, "stTextInput", step[1]).locator("input")
        box.fill(step[2])
        box.press("Enter")
    elif kind in ("follow", "unfollow"):
        _card_button(page, step[1], kind.capitalize()).click()
    elif kind == "tab":
        page.get_by_role("tab", name=tab_pattern(step[1])).click()
    elif kind == "page":
        box = _widget(page, "stNumberInput", "Page").locator("input")
        box.fill(str(step[1]))
        box.press("Enter")
    elif kind == "find_page":
        widget = _widget(page, "stNumberInput", "Page")
        pages = int(re.search(r"of ([\d,]+)", widget.inner_text()).group(1).replace(",", ""))
        box = widget.locator("input")
        for n in range(1, pages + 1):
            box.fill(str(n))
            box.press("Enter")
            page.wait_for_timeout(800)
            page.wait_for_function(f"() => !document.querySelector('{STATUS}')", timeout=60000)
            if step[1] in page.locator(MAIN).inner_text():
                return
        raise RuntimeError(f'"{step[1]}" is not on any of the {pages} pages')
    elif kind in ("expect", "expect_re"):
        # a check, not an action: stop rather than save a shot of the wrong state (or the wrong user)
        for _ in range(10):
            if page_shows(step, page.locator(MAIN).inner_text()):
                return
            page.wait_for_timeout(500)
        what = "text" if kind == "expect" else "a match for"
        raise RuntimeError(f'expected {what} "{step[1]}" on the page')
    page.wait_for_timeout(1200)                       # let Streamlit rerun


def _open_page(page, title, home="Home", heading=None):
    """Go to `home` and back so every widget starts fresh (Streamlit drops state of undrawn widgets).

    Signed out, the menu has no Home, so the sign-up and login shots pass home="Log in". `heading`
    is the title to wait for when it isn't the menu label.
    """
    nav = page.locator('[data-testid="stSidebarNav"]')
    nav.get_by_text(home, exact=True).click()
    page.wait_for_timeout(800)
    nav.get_by_text(title, exact=True).click()
    page.get_by_role("heading", name=heading or title).wait_for()
    page.wait_for_timeout(800)


def _save(page, shot, path):
    """Screenshot the main area (not the sidebar), cropped to shot["cards"] or shot["cards_up_to"]."""
    page.evaluate("document.activeElement && document.activeElement.blur()")   # no red focus ring
    main = page.locator(MAIN)
    cards = main.locator(CARD).filter(visible=True)
    if "cards_up_to" in shot:
        text, n = shot["cards_up_to"]
        texts = cards.all_inner_texts()
        found = [i for i, t in enumerate(texts, start=1) if text in t]
        if not found:
            raise RuntimeError(f'no card shows "{text}"')
        first, last = window_up_to(found[0], n)
    elif "cards" in shot:
        first, last = shot["cards"]
    else:
        main.screenshot(path=path)
        return
    if cards.count() < last:
        raise RuntimeError(f"wanted cards {first} to {last} but the page has {cards.count()}")
    if first > 1:
        # center the middle card so the whole window, padding included, is inside the viewport
        cards.nth((first + last) // 2 - 1).evaluate("e => e.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(300)
    box = crop(main.bounding_box(), cards.nth(first - 1).bounding_box(), cards.nth(last - 1).bounding_box(),
               from_top=first == 1)
    page.screenshot(path=path, clip=box)


def main(argv=None):
    """Open the app in a headless Chromium, log in if needed, then take every shot for that user."""
    parser = argparse.ArgumentParser(description="Report screenshots of the app pages.")
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--user")
    parser.add_argument("--password")
    parser.add_argument("--as", dest="as_user",
                        help=f"who is logged in (default: --user, else {DEFAULT_USER}); "
                             "only that user's shots are taken. Must match --user if both are given")
    parser.add_argument("--only", help="comma-separated shot names to take (default: all of them)")
    parser.add_argument("--out", default=OUT_DIR)
    parser.add_argument("--chromium", help="path to a Chromium binary (optional)")
    parser.add_argument("--new-user", default="new_" + time.strftime("%m%d%H%M%S"),
                        help="username uc01_signup_success creates (default: new_ and the date and time)")
    args = parser.parse_args(argv)

    only = [n.strip() for n in args.only.split(",")] if args.only else None
    unknown = set(only or []) - {s["name"] for s in SHOTS}
    if unknown:
        sys.exit(f"No such shot: {', '.join(sorted(unknown))}")
    try:
        who = logged_in_user(args.user, args.as_user)
    except ValueError as e:
        sys.exit(str(e))
    shots = shots_for(who, only)
    # the sign-up shots come with the default user's run, taken before logging in
    signed_out = shots_for(SIGNED_OUT, only) if who == DEFAULT_USER else []
    if not (shots or signed_out):
        sys.exit("Nothing to take for that user. Shots and their users are listed in SHOTS.")

    # imported here, not at the top, so the tests can import this file without Playwright installed
    from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

    os.makedirs(args.out, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**({"executable_path": args.chromium} if args.chromium else {}))
        # tall window so each page fits in one shot; scale 2 = sharp 2x images for the report
        page = browser.new_page(viewport={"width": 1280, "height": 1700}, device_scale_factor=2)
        page.set_default_timeout(15000)
        page.goto(args.url)
        page.wait_for_selector('[data-testid="stApp"]')
        page.wait_for_timeout(2500)

        def take(shot, home):
            """Open the shot's page, do its steps, save it, then run its undo steps."""
            try:
                _open_page(page, shot["page"], home, shot.get("heading"))
                for step in shot["steps"]:
                    _do(page, fill_in(step, args.new_user, args.password))
                if shot["page"] == NETWORK:
                    # building the graph can take a while on a cold cache: wait for it, or for the
                    # "No links" message, before checking whether there is a graph to settle
                    page.locator('iframe, [data-testid^="stAlert"]').first.wait_for(timeout=60000)
                    if page.locator("iframe").count():
                        page.wait_for_timeout(7000)   # let the graph layout settle
                # the "Running... Stop" corner widget shows while a slow rerun is still going
                page.wait_for_function(f"() => !document.querySelector('{STATUS}')", timeout=60000)
                path = os.path.join(args.out, shot["name"] + ".png")
                _save(page, shot, path)
                print(path)
                for step in shot.get("undo", []):
                    _do(page, step)
            except PlaywrightTimeout as e:
                browser.close()
                sys.exit(f"{shot['name']}: a step's element was not found ({e.message.splitlines()[0]})")
            except RuntimeError as e:
                browser.close()
                sys.exit(f"{shot['name']}: {e}")

        for shot in signed_out:
            take(shot, "Log in")
        if signed_out:
            page.locator('[data-testid="stSidebarNav"]').get_by_text("Log in", exact=True).click()
            page.wait_for_timeout(800)
        if needs_login(page.inner_text("body")):
            if not (args.user and args.password):
                sys.exit(LOGIN_HINT)
            try:
                page.get_by_label("Username", exact=True).fill(args.user)
                page.get_by_label("Password", exact=True).fill(args.password)   # not the "Show password" toggle
                page.get_by_role("button", name="Log in", exact=True).click()
                page.locator('[data-testid="stSidebarNav"]').get_by_text(SEPARATION).wait_for()
            except PlaywrightTimeout:
                browser.close()
                sys.exit("Login failed: check --user and --password.")

        for shot in shots:
            take(shot, "Home")

        browser.close()


if __name__ == "__main__":
    main()
