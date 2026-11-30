"""
Take the report screenshots of the UC-13 and network pages from the running app.

    uv run python -m streamlit run app/Home.py                        # in one terminal
    uvx --with playwright python -m playwright install chromium       # once per machine
    uvx --with playwright python report/screenshots.py [--user U --password P]

Playwright comes from uvx, so it is not a project dependency. The script clicks through the
sidebar like a person (opening a URL directly would start a new, logged-out session). Pass
--user/--password once the login page works. Until then, add
st.session_state.setdefault("username", "arya_stark") to app/Home.py temporarily (don't commit it).
PNGs (2x) go to report/screenshots/, which git ignores.
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "screenshots")

SEPARATION, NETWORK = "Degrees of separation", "Network graph"

# Each step: ("pick", widget label, username) | ("click", button text) | ("toggle", pill text)
#            | ("slider", label, value, minimum)
SHOTS = [
    {"name": "uc13_path_found", "page": SEPARATION,
     "steps": [("pick", "From", "tyene_sand"), ("pick", "To", "hodor"), ("click", "Find path")]},
    {"name": "uc13_no_path", "page": SEPARATION,
     "steps": [("pick", "From", "emily_bennett"), ("pick", "To", "bryan_gomez"), ("click", "Find path")]},
    {"name": "uc13_same_user", "page": SEPARATION,
     "steps": [("pick", "From", "jon_snow"), ("pick", "To", "jon_snow"), ("click", "Find path")]},
    {"name": "uc13_reverse", "page": SEPARATION,
     "steps": [("pick", "From", "tyrion_lannister"), ("pick", "To", "allison_hill"), ("click", "Find path"),
               ("click", "Check the reverse direction")]},
    {"name": "network_default", "page": NETWORK,
     "steps": [("pick", "Whose network", "jon_snow")]},
    {"name": "network_scenes_on", "page": NETWORK,
     "steps": [("pick", "Whose network", "jon_snow"), ("toggle", "Shared scenes")]},
    {"name": "network_empty", "page": NETWORK,
     "steps": [("pick", "Whose network", "tyene_sand"), ("slider", "Season", 1, 1)]},
]


LOGIN_HINT = ("The app shows the login page. Pass --user and --password, or until auth works add "
              'st.session_state.setdefault("username", "arya_stark") to app/Home.py temporarily '
              "(don't commit it).")


def needs_login(page_text):
    """True when the login form is showing instead of the logged-in menu."""
    return "Log in" in page_text and SEPARATION not in page_text


def option_pattern(username):
    """Matches only the picker option for exactly this username ("Name (@username)")."""
    return re.compile(rf"\(@{re.escape(username)}\)$")


def _widget(page, testid, label):
    """Find a Streamlit widget by its type (like "stSelectbox") and the label shown above it."""
    return page.locator(f'[data-testid="{testid}"]').filter(has_text=label).first


def _do(page, step):
    """Do one step from SHOTS in the browser: pick a user, click a button, toggle a pill or move a slider."""
    kind = step[0]
    if kind == "pick":
        box = _widget(page, "stSelectbox", step[1])
        box.click()
        page.keyboard.type(step[2])                   # search is loose: "jon_snow" also finds baby_jon_snow
        page.get_by_role("option", name=option_pattern(step[2])).first.click()
        page.wait_for_timeout(600)
        # double check the box shows the right person before taking any screenshot
        if not option_pattern(step[2]).search(box.locator("input").input_value().strip()):
            raise RuntimeError(f"picked the wrong person for {step[1]}: wanted @{step[2]}")
    elif kind == "click":
        page.get_by_role("button", name=step[1], exact=True).click()
    elif kind == "toggle":
        page.get_by_role("button", name=step[1], exact=True).click()
    elif kind == "slider":
        _, label, value, minimum = step
        handle = _widget(page, "stSlider", label).get_by_role("slider")
        # sliders are easier with the keyboard: Home jumps to the minimum, then step right
        handle.focus()
        page.keyboard.press("Home")
        for _ in range(value - minimum):
            page.keyboard.press("ArrowRight")
    page.wait_for_timeout(1200)                       # let Streamlit rerun


def _open_page(page, title):
    """Go Home and back so every widget starts fresh (Streamlit drops state of undrawn widgets)."""
    nav = page.locator('[data-testid="stSidebarNav"]')
    nav.get_by_text("Home", exact=True).click()
    page.wait_for_timeout(800)
    nav.get_by_text(title, exact=True).click()
    page.get_by_role("heading", name=title).wait_for()


def main(argv=None):
    """Open the app in a headless Chromium, log in if needed, then take every shot in SHOTS."""
    parser = argparse.ArgumentParser(description="Report screenshots of the UC-13 and network pages.")
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--user")
    parser.add_argument("--password")
    parser.add_argument("--out", default=OUT_DIR)
    parser.add_argument("--chromium", help="path to a Chromium binary (optional)")
    args = parser.parse_args(argv)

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
        if needs_login(page.inner_text("body")):
            if not (args.user and args.password):
                sys.exit(LOGIN_HINT)
            try:
                page.get_by_label("Username", exact=True).fill(args.user)
                page.get_by_label("Password", exact=True).fill(args.password)   # not the "Show password" toggle
                button = page.get_by_role("button", name="Log in", exact=True)
                if button.is_disabled():
                    sys.exit("The Log in button is disabled (auth isn't wired up yet). " + LOGIN_HINT)
                button.click()
                page.locator('[data-testid="stSidebarNav"]').get_by_text(SEPARATION).wait_for()
            except PlaywrightTimeout:
                browser.close()
                sys.exit("Login failed: check --user and --password.")

        for shot in SHOTS:
            try:
                _open_page(page, shot["page"])
                for step in shot["steps"]:
                    _do(page, step)
                if shot["page"] == NETWORK and page.locator("iframe").count():
                    page.wait_for_timeout(7000)       # let the graph layout settle
                path = os.path.join(args.out, shot["name"] + ".png")
                # screenshot only the main area, not the sidebar
                page.locator('[data-testid="stMainBlockContainer"]').screenshot(path=path)
                print(path)
            except PlaywrightTimeout as e:
                browser.close()
                sys.exit(f"{shot['name']}: a step's element was not found ({e.message.splitlines()[0]})")
            except RuntimeError as e:
                browser.close()
                sys.exit(f"{shot['name']}: {e}")
        browser.close()


if __name__ == "__main__":
    main()
