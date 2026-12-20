import pytest

import transform_data as td

RAW_USER = {
    "id": 1, "name": "Leanne", "username": "Bret", "email": "l@x.org",
    "phone": "1-770", "website": "x.org",
    "address": {"street": "Kulas", "suite": "Apt. 556", "city": "Gwenborough",
                "zipcode": "92998", "geo": {"lat": "-37.3159", "lng": "81.1496"}},
    "company": {"name": "Romaguera", "catchPhrase": "Multi-layered", "bs": "harness"},
}


@pytest.mark.parametrize("length,expected", [(0, "concise"), (150, "concise"), (151, "lengthy")])
def test_classify_status_boundary(length, expected):
    assert td.classify_status("a" * length) == expected


def test_transform_users_flattens_nested_json():
    (user,) = td.transform_users([RAW_USER])
    assert user["address_city"] == "Gwenborough"
    assert user["address_geo_lat"] == -37.3159
    assert user["address_geo_lng"] == 81.1496
    assert user["company_catch_phrase"] == "Multi-layered"
    assert "address" not in user and "company" not in user


def test_transform_users_tolerates_missing_nested_and_bad_records():
    users = td.transform_users([{"id": 2, "name": "No address"}, "junk", {"name": "no id"}, None])
    assert len(users) == 1
    assert users[0]["address_city"] is None and users[0]["address_geo_lat"] is None


def test_transform_users_bad_geo_becomes_null():
    raw = {"id": 3, "address": {"geo": {"lat": "abc", "lng": None}}}
    (user,) = td.transform_users([raw])
    assert user["address_geo_lat"] is None and user["address_geo_lng"] is None


def test_transform_users_duplicate_id_last_wins():
    users = td.transform_users([{"id": 1, "name": "a"}, {"id": 1, "name": "b"}])
    assert [u["name"] for u in users] == ["b"]


def test_transform_posts_adds_status():
    posts = td.transform_posts([
        {"userId": 1, "id": 1, "title": "t", "body": "x" * 151},
        {"userId": 1, "id": 2, "title": "t", "body": "short"},
    ])
    assert [p["status"] for p in posts] == ["lengthy", "concise"]
    assert posts[0]["user_id"] == 1 and "userId" not in posts[0]


def test_transform_posts_skips_invalid_and_defaults_missing_text():
    posts = td.transform_posts([
        {"id": 1, "userId": 1},                       # no title/body -> empty strings
        {"id": None, "userId": 1, "body": "x"},       # invalid id
        {"id": 3, "body": "x"},                        # missing userId
        "garbage",
        {"id": "4", "userId": "2", "title": None, "body": None},  # numeric strings ok
    ])
    assert [p["id"] for p in posts] == [1, 4]
    assert posts[0]["title"] == "" and posts[0]["body"] == "" and posts[0]["status"] == "concise"
    assert posts[1]["user_id"] == 2


def test_enrich_posts_joins_user_details():
    users = td.transform_users([RAW_USER])
    posts = td.transform_posts([{"userId": 1, "id": 10, "title": "t", "body": "b"}])
    (row,) = td.enrich_posts(posts, users)
    assert row["post_id"] == 10
    assert row["user_name"] == "Leanne" and row["user_city"] == "Gwenborough"
    assert row["user_company_name"] == "Romaguera"


def test_enrich_posts_keeps_orphans_with_null_user_fields():
    posts = td.transform_posts([{"userId": 99, "id": 1, "title": "t", "body": "b"}])
    (row,) = td.enrich_posts(posts, [])
    assert row["user_id"] == 99 and row["user_name"] is None
