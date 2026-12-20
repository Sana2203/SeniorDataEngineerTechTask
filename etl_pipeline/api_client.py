"""Extract phase: fetch raw posts / users from JSONPlaceholder (or a local fixture)."""
import json
import logging
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

BASE_URL = "https://jsonplaceholder.typicode.com"
DEFAULT_TIMEOUT = 10  # seconds


class ApiError(Exception):
    """Raised when an endpoint cannot be read or returns an unusable payload."""


def build_session(retries: int = 3, backoff: float = 0.5) -> requests.Session:
    """Session that retries transient failures (429/5xx, connection errors) with backoff."""
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def fetch_json_list(endpoint, session=None, base_url=BASE_URL, timeout=DEFAULT_TIMEOUT):
    """GET ``{base_url}/{endpoint}`` and return the decoded JSON list.

    Raises ApiError on network failure, HTTP error, invalid JSON or a non-list payload.
    """
    url = f"{base_url.rstrip('/')}/{endpoint.lstrip('/')}"
    session = session or build_session()
    try:
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise ApiError(f"Request to {url} failed: {exc}") from exc
    except ValueError as exc:  # json decode error
        raise ApiError(f"Response from {url} was not valid JSON: {exc}") from exc

    if not isinstance(payload, list):
        raise ApiError(f"Expected a JSON list from {url}, got {type(payload).__name__}")
    logger.info("Fetched %d records from %s", len(payload), url)
    return payload


def fetch_posts(session=None, **kwargs):
    return fetch_json_list("posts", session=session, **kwargs)


def fetch_users(session=None, **kwargs):
    return fetch_json_list("users", session=session, **kwargs)


def read_fixture(endpoint, fixture_dir):
    """Offline alternative to the API: read ``<fixture_dir>/<endpoint>.json``."""
    path = Path(fixture_dir) / f"{endpoint}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ApiError(f"Could not read fixture {path}: {exc}") from exc
    if not isinstance(payload, list):
        raise ApiError(f"Fixture {path} must contain a JSON list")
    logger.info("Read %d records from fixture %s", len(payload), path)
    return payload
