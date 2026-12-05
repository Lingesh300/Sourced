"""Calls to Applicant's Supabase project using the public client credential."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException

PROJECT_URL = os.getenv("SUPABASE_URL", "https://twxnsymosuacxjugpgjr.supabase.co")
PUBLIC_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_ecCqTU01SBqJi8HgzHmKFw_HYsgj9GY")


def request_project(path: str, *, token: str | None = None, post: bool = False):
    headers = {"apikey": PUBLIC_KEY, "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(PROJECT_URL.rstrip("/") + path, data=b"{}" if post else None, headers=headers)
    try:
        with urlopen(request, timeout=8) as response:
            return json.load(response)
    except HTTPError as error:
        if token and error.code in (401, 403):
            raise HTTPException(401, "Please sign in again.") from error
        raise HTTPException(503, "Sourced's account service is unavailable.") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise HTTPException(503, "Sourced could not reach Supabase.") from error

