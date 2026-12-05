
import streamlit as st
import db
from auth import hash_password, signup_error


# Clear the form after successful registration.
registered = st.session_state.pop("registration_success", False)

# Reset form values after successful registration.
if registered:
    for key in [
        "signup_name",
        "signup_username",
        "signup_email",
        "signup_password",
        "signup_confirm_password",
        "signup_bio"
    ]:
        st.session_state[key] = ""

    st.session_state["signup_location"] = None


with st.container(border=True):
    st.title("Sign up")

    if registered:
        st.success("Account created successfully! You can now log in.")

    # Collect registration information.
    with st.form("signup_form"):
        name = st.text_input("Full name", key="signup_name")
        username = st.text_input("Username", key="signup_username")
        email = st.text_input("Email", key="signup_email")

        password = st.text_input(
            "Password",
            type="password",
            key="signup_password"
        )

        confirm_password = st.text_input(
            "Confirm password",
            type="password",
            key="signup_confirm_password"
        )

        bio = st.text_area(
            "Bio (optional)",
            key="signup_bio"
        )

        # Retrieve available regions from Neo4j.
        home_location = st.selectbox(
            "Home region",
            db.list_locations(),
            index=None,
            placeholder="Select your home region",
            key="signup_location"
        )

        submitted = st.form_submit_button(
            "Create account",
            type="primary"
        )

    if submitted:
        name = name.strip()
        # login lowercases whatever is typed, so store usernames the same way
        username = username.strip().lower()
        email = email.strip()
        bio = bio.strip()

        error = signup_error(name, username, email, password,
                             confirm_password, home_location)

        if error:
            st.error(error)

        else:
            # Hash the password before passing it to the database.
            password_hash = hash_password(password)

            created = db.create_user(
                username=username,
                name=name,
                email=email,
                password_hash=password_hash,
                bio=bio,
                home_location=home_location
            )

            if created:
                st.session_state["registration_success"] = True
                st.rerun()
            else:
                st.error("Username already exists.")


st.page_link(
    "pages/login.py",
    label="Already have an account? Log in!"
)
