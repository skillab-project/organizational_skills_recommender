"""
* Please don't leak these, if you want to put them into a public repo or share them with someone use a .env file or something similar.
* If you don't want to pass auth headers in every request, you can find a way to patch the requests library to add them automatically, search the net for it.
"""

import requests as req


API = "https://skillab-tracker.csd.auth.gr/api"
USERNAME = "skillab_staff"
PASSWORD = "skillroadtrip00"


def get_token() -> str:
    res = req.post(f"{API}/login", json={"username": USERNAME, "password": PASSWORD})
    return res.text.replace('"', "")


token = get_token()
skills = req.post(f"{API}/skills", headers={"Authorization": f"Bearer {token}"})
print(skills.json())
