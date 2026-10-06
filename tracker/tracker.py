"""
Standalone dev utility to fetch the tracker's skills list.

Credentials are read from the environment (or a project-level .env file) —
never hardcode them here. See .env.example for the variable names.
"""

import os
from pathlib import Path

import requests as req


def load_env_file() -> None:
    """Load environment variables from the project-level .env file if present."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()

API = os.getenv("SKILLAB_TRACKER_API", "https://skillab-tracker.csd.auth.gr/api")
USERNAME = os.getenv("SKILLAB_TRACKER_USERNAME")
PASSWORD = os.getenv("SKILLAB_TRACKER_PASSWORD")


def get_token() -> str:
    if not USERNAME or not PASSWORD:
        raise RuntimeError(
            "Missing tracker credentials. Set SKILLAB_TRACKER_USERNAME and "
            "SKILLAB_TRACKER_PASSWORD in the environment or .env file."
        )
    res = req.post(f"{API}/login", json={"username": USERNAME, "password": PASSWORD})
    return res.text.replace('"', "")


if __name__ == "__main__":
    token = get_token()
    skills = req.post(f"{API}/skills", headers={"Authorization": f"Bearer {token}"})
    print(skills.json())
