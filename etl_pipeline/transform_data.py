"""Transform phase: flatten users, derive post status, enrich posts with user details."""
import logging

logger = logging.getLogger(__name__)

LENGTHY_THRESHOLD = 150  # a body strictly longer than this is "lengthy"


def _nested(data, *keys):
    """Safely walk nested dicts; returns None if any level is missing/not a dict."""
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def _to_int(value):
    """int(value) for ints / numeric strings, else None (bools are rejected)."""
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_text(value):
    return "" if value is None else str(value)


def classify_status(body: str) -> str:
    """'lengthy' if the body exceeds 150 characters, otherwise 'concise'."""
    return "lengthy" if len(body) > LENGTHY_THRESHOLD else "concise"


def transform_users(raw_users):
    """Flatten the embedded address / geo / company JSON into one row per user.

    Records that are not dicts or lack an integer ``id`` are skipped and logged.
    """
    users, skipped = {}, 0
    for raw in raw_users:
        user_id = _to_int(raw.get("id")) if isinstance(raw, dict) else None
        if user_id is None:
            skipped += 1
            logger.warning("Skipping invalid user record: %r", raw)
            continue
        users[user_id] = {
            "id": user_id,
            "name": raw.get("name"),
            "username": raw.get("username"),
            "email": raw.get("email"),
            "phone": raw.get("phone"),
            "website": raw.get("website"),
            "address_street": _nested(raw, "address", "street"),
            "address_suite": _nested(raw, "address", "suite"),
            "address_city": _nested(raw, "address", "city"),
            "address_zipcode": _nested(raw, "address", "zipcode"),
            "address_geo_lat": _to_float(_nested(raw, "address", "geo", "lat")),
            "address_geo_lng": _to_float(_nested(raw, "address", "geo", "lng")),
            "company_name": _nested(raw, "company", "name"),
            "company_catch_phrase": _nested(raw, "company", "catchPhrase"),
            "company_bs": _nested(raw, "company", "bs"),
        }
    if skipped:
        logger.warning("Skipped %d invalid user record(s)", skipped)
    return list(users.values())  # duplicate ids: last one wins


def transform_posts(raw_posts):
    """Clean posts and add the computed ``status`` field.

    Records without an integer ``id`` / ``userId`` are skipped and logged; a missing
    title or body becomes an empty string so downstream length maths stays valid.
    """
    posts, skipped = {}, 0
    for raw in raw_posts:
        post_id = _to_int(raw.get("id")) if isinstance(raw, dict) else None
        user_id = _to_int(raw.get("userId")) if isinstance(raw, dict) else None
        if post_id is None or user_id is None:
            skipped += 1
            logger.warning("Skipping invalid post record: %r", raw)
            continue
        body = _to_text(raw.get("body"))
        posts[post_id] = {
            "id": post_id,
            "user_id": user_id,
            "title": _to_text(raw.get("title")),
            "body": body,
            "status": classify_status(body),
        }
    if skipped:
        logger.warning("Skipped %d invalid post record(s)", skipped)
    return list(posts.values())


def enrich_posts(posts, users):
    """Left-join posts to users on user_id. Orphan posts keep NULL user columns."""
    users_by_id = {u["id"]: u for u in users}
    enriched, orphans = [], 0
    for post in posts:
        user = users_by_id.get(post["user_id"])
        if user is None:
            orphans += 1
            user = {}
        enriched.append({
            "post_id": post["id"],
            "user_id": post["user_id"],
            "title": post["title"],
            "body": post["body"],
            "status": post["status"],
            "user_name": user.get("name"),
            "user_username": user.get("username"),
            "user_email": user.get("email"),
            "user_phone": user.get("phone"),
            "user_website": user.get("website"),
            "user_city": user.get("address_city"),
            "user_company_name": user.get("company_name"),
        })
    if orphans:
        logger.warning("%d post(s) reference a user that does not exist", orphans)
    return enriched
