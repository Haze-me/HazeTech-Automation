"""Admin commands. There is no public sign-up.

    python -m app.cli create-admin
    python -m app.cli reset-password
"""
import argparse
import getpass
import sys

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import select

from .database import SessionLocal
from .models import User
from .security import MIN_PASSWORD_LENGTH, hash_password


def ask_password() -> str:
    first = getpass.getpass(f"Password (at least {MIN_PASSWORD_LENGTH} characters, hidden as you type): ")
    if not MIN_PASSWORD_LENGTH <= len(first) <= 200:
        sys.exit(f"The password must be {MIN_PASSWORD_LENGTH} to 200 characters.")
    if getpass.getpass("Repeat password: ") != first:
        sys.exit("The passwords do not match.")
    return first


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    parser.add_argument("command", choices=["create-admin", "reset-password"])
    command = parser.parse_args().command

    email = input("Email: ").strip().lower()
    try:
        TypeAdapter(EmailStr).validate_python(email)
    except ValueError:
        sys.exit("That is not a valid email address.")

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if command == "create-admin":
            if user:
                sys.exit("That account already exists. Use reset-password instead.")
            name = input("Your name: ").strip()
            if not name:
                sys.exit("A name is required.")
            db.add(User(email=email, full_name=name[:120], password_hash=hash_password(ask_password())))
            message = "Account created."
        else:
            if not user:
                sys.exit("No account with that email.")
            user.password_hash = hash_password(ask_password())
            user.token_version += 1
            message = "Password changed. All sessions were signed out."
        db.commit()
    print(message)


if __name__ == "__main__":
    main()
