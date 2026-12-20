import json
from unittest.mock import MagicMock

import pytest
import requests

import api_client


def _session(payload=None, status_error=None, json_error=None, get_error=None):
    response = MagicMock()
    if status_error:
        response.raise_for_status.side_effect = status_error
    if json_error:
        response.json.side_effect = json_error
    else:
        response.json.return_value = payload
    session = MagicMock()
    session.get.side_effect = get_error or (lambda *a, **k: response)
    return session


def test_fetch_json_list_returns_payload_and_builds_url():
    session = _session([{"id": 1}])
    assert api_client.fetch_json_list("posts", session=session) == [{"id": 1}]
    assert session.get.call_args.args[0] == "https://jsonplaceholder.typicode.com/posts"
    assert session.get.call_args.kwargs["timeout"] == api_client.DEFAULT_TIMEOUT


def test_fetch_posts_and_users_use_right_endpoints():
    session = _session([])
    api_client.fetch_posts(session=session)
    api_client.fetch_users(session=session)
    urls = [c.args[0] for c in session.get.call_args_list]
    assert urls[0].endswith("/posts") and urls[1].endswith("/users")


def test_http_error_raises_api_error():
    session = _session(status_error=requests.HTTPError("500"))
    with pytest.raises(api_client.ApiError, match="failed"):
        api_client.fetch_json_list("posts", session=session)


def test_connection_error_raises_api_error():
    session = _session(get_error=requests.ConnectionError("boom"))
    with pytest.raises(api_client.ApiError):
        api_client.fetch_json_list("posts", session=session)


def test_invalid_json_raises_api_error():
    session = _session(json_error=ValueError("bad json"))
    with pytest.raises(api_client.ApiError, match="not valid JSON"):
        api_client.fetch_json_list("posts", session=session)


def test_non_list_payload_raises_api_error():
    session = _session({"id": 1})
    with pytest.raises(api_client.ApiError, match="Expected a JSON list"):
        api_client.fetch_json_list("posts", session=session)


def test_build_session_mounts_retrying_adapter():
    adapter = api_client.build_session(retries=5).get_adapter("https://x.test")
    assert adapter.max_retries.total == 5
    assert 503 in adapter.max_retries.status_forcelist


def test_read_fixture(tmp_path):
    (tmp_path / "posts.json").write_text(json.dumps([{"id": 1}]))
    assert api_client.read_fixture("posts", tmp_path) == [{"id": 1}]


def test_read_fixture_missing_or_invalid(tmp_path):
    with pytest.raises(api_client.ApiError):
        api_client.read_fixture("posts", tmp_path)
    (tmp_path / "posts.json").write_text("{not json")
    with pytest.raises(api_client.ApiError):
        api_client.read_fixture("posts", tmp_path)
    (tmp_path / "posts.json").write_text('{"a": 1}')
    with pytest.raises(api_client.ApiError):
        api_client.read_fixture("posts", tmp_path)
