
import re
import streamlit as st
import db
from auth import require_login
from user_card import avatar_html


# Retrieve the authenticated user's profile.
username = require_login()
user = db.get_user(username)

st.title("My Profile")

if user is None:
    st.error("User profile could not be found.")
    st.stop()

# Display confirmation after a successful profile update.
if st.session_state.pop("profile_saved_for", None) == username:
    st.success("Profile updated successfully!")


# UC-3: View profile.
with st.container(border=True):

    avatar_col, info_col = st.columns(
        [1, 9],
        vertical_alignment="center"
    )

    with avatar_col:
        st.html(avatar_html(user))

    with info_col:
        st.text(user["name"])
        st.text(f"@{user['username']}")

    followers_col, following_col = st.columns(2)

    with followers_col:
        st.metric("Followers", user["followers"])

    with following_col:
        st.metric("Following", user["following"])

    st.divider()

    st.caption("Email")
    st.text(user["email"])

    st.caption("Bio")
    st.text(user["bio"] or "No bio provided.")


# UC-4: Edit profile.
st.subheader("Edit Profile")

with st.form(f"profile_form_{username}"):

    name = st.text_input(
        "Full name",
        value=user["name"]
    )

    st.text_input(
        "Username",
        value=username,
        disabled=True
    )

    email = st.text_input(
        "Email",
        value=user["email"]
    )

    bio = st.text_area(
        "Bio (optional)",
        value=user["bio"]
    )

    submitted = st.form_submit_button(
        "Save changes",
        type="primary"
    )


if submitted:

    name = name.strip()
    email = email.strip()
    bio = bio.strip()

    # Validate the updated information.
    if not name or not email:
        st.error("Name and email are required.")

    elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        st.error("Please enter a valid email address.")

    else:
        updated = db.update_profile(
            username=username,
            name=name,
            email=email,
            bio=bio
        )

        if updated:
            st.session_state["profile_saved_for"] = username
            st.rerun()

        else:
            st.error("Unable to update profile.")
