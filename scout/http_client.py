"""Tiny resilient HTTP layer: rate-limited, cached, key-aware.

Nothing here is a mock — every call hits the live API. The cache only
prevents re-hammering the same endpoint within CACHE_TTL_SEC so a re-run
stays inside the public rate limits.
"""

import hashlib
import json
import os
import time

import requests

from . import config

_session = requests.Session()
_session.headers.update({
    "Accept": "application/json",
    "User-Agent": config.USER_AGENT,
})
if config.COINGECKO_API_KEY:
    header = "x-cg-pro-api-key" if config.USE_PRO_HEADER else "x-cg-demo-api-key"
    _session.headers[header] = config.COINGECKO_API_KEY

_last_call = 0.0


def _cache_path(url: str) -> str:
    os.makedirs(config.CACHE_DIR, exist_ok=True)
    digest = hashlib.sha256(url.encode()).hexdigest()[:16]
    return os.path.join(config.CACHE_DIR, digest + ".json")


def get_json(url: str, use_cache: bool = True):
    """GET url and return parsed JSON. Returns None on any failure."""
    global _last_call
    if use_cache:
        path = _cache_path(url)
        if os.path.exists(path):
            try:
                with open(path) as f:
                    blob = json.load(f)
                if time.time() - blob["ts"] < config.CACHE_TTL_SEC:
                    return blob["data"]
            except Exception:
                pass

    # polite rate limiting
    wait = config.REQUEST_DELAY_SEC - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()

    try:
        resp = _session.get(url, timeout=25)
        if resp.status_code == 429:
            time.sleep(15)
            resp = _session.get(url, timeout=25)
        if resp.status_code != 200:
            return None
        data = resp.json()
    except Exception:
        return None

    if use_cache:
        try:
            with open(path, "w") as f:
                json.dump({"ts": time.time(), "data": data}, f)
        except Exception:
            pass
    return data


def post_json(url: str, payload: dict):
    """POST JSON payload, return parsed JSON or None."""
    global _last_call
    wait = config.REQUEST_DELAY_SEC - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()
    try:
        resp = _session.post(url, json=payload, timeout=25)
        if resp.status_code != 200:
            return None
        return resp.json()
    except Exception:
        return None
