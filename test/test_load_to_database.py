import sqlite3
from pathlib import Path

import pytest

import api_client
import load_to_database as ld
import main as etl_main
import transform_data as td

ROOT = Path(__file__).resolve().parent.parent
P = "t_"


def _data():
    users = td.transform_users([
        {"id": 1, "name": "A", "address": {"city": "X"}, "company": {"name": "C"}},
        {"id": 2, "name": "B"},
    ])
    posts = td.transform_posts([
        {"id": 1, "userId": 1, "title": "t1", "body": "b" * 200},
        {"id": 2, "userId": 2, "title": "t2", "body": "short"},
    ])
    return users, posts, td.enrich_posts(posts, users)


def _count(db, table):
    with sqlite3.connect(db) as conn:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_load_all_creates_prefixed_tables_and_rows(tmp_path):
    db = tmp_path / "t.db"
    ld.load_all(db, *_data(), prefix=P)
    assert _count(db, "t_users") == 2
    assert _count(db, "t_posts") == 2
    assert _count(db, "t_enriched_posts") == 2
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT status FROM t_posts WHERE id=1").fetchone() == ("lengthy",)
        assert conn.execute("SELECT user_city FROM t_enriched_posts WHERE post_id=1").fetchone() == ("X",)


def test_load_is_idempotent(tmp_path):
    db = tmp_path / "t.db"
    for _ in range(3):
        ld.load_all(db, *_data(), prefix=P)
    assert _count(db, "t_posts") == 2


def test_rerun_updates_changed_rows(tmp_path):
    db = tmp_path / "t.db"
    users, posts, enriched = _data()
    ld.load_all(db, users, posts, enriched, prefix=P)
    posts[1]["title"] = "changed"
    ld.load_all(db, users, posts, enriched, prefix=P)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT title FROM t_posts WHERE id=2").fetchone() == ("changed",)


def test_failed_load_rolls_back(tmp_path):
    db = tmp_path / "t.db"
    users, posts, enriched = _data()
    bad_posts = posts + [{"id": 3, "user_id": 1, "title": "t", "body": "b", "status": "INVALID"}]
    with pytest.raises(sqlite3.IntegrityError):
        ld.load_all(db, users, bad_posts, enriched, prefix=P)
    assert _count(db, "t_users") == 0  # users insert was rolled back too


@pytest.mark.parametrize("bad", ["", "JS_", "js", "js_; DROP TABLE x", "1a_", "a-b_"])
def test_invalid_prefix_rejected(tmp_path, bad):
    with pytest.raises(ValueError):
        ld.load_all(tmp_path / "t.db", [], [], [], prefix=bad)


def test_column_lists_match_schema(tmp_path):
    db = tmp_path / "t.db"
    with sqlite3.connect(db) as conn:
        ld.create_schema(conn, P)
        for table, cols in [("t_users", ld.USER_COLUMNS), ("t_posts", ld.POST_COLUMNS),
                            ("t_enriched_posts", ld.ENRICHED_COLUMNS)]:
            actual = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
            assert list(cols) == actual


# ---- end-to-end via main.run_etl using a fixture directory -------------------------
def test_run_etl_end_to_end_with_fixture(tmp_path):
    import json
    (tmp_path / "users.json").write_text(json.dumps([{"id": 1, "name": "A"}]))
    (tmp_path / "posts.json").write_text(json.dumps([
        {"id": 1, "userId": 1, "title": "t", "body": "b"},
        {"id": 2, "userId": 1},          # tolerated
        {"userId": 1},                   # skipped
    ]))
    counts = etl_main.run_etl(tmp_path / "o.db", P, fixture_dir=tmp_path)
    assert counts == {"users": 1, "posts": 2, "enriched_posts": 2}


def test_main_returns_nonzero_on_failure(tmp_path):
    assert etl_main.main(["--db", str(tmp_path / "o.db"), "--fixture-dir", str(tmp_path / "nope")]) == 1
    assert etl_main.main(["--db", str(tmp_path / "o.db"), "--prefix", "BAD", "--fixture-dir", str(tmp_path)]) == 1


# ---- analysis SQL ----------------------------------------------------------------
def _run_queries(db, prefix):
    sql = (ROOT / "sql" / "sample_queries.sql").read_text().replace("xx_", prefix)
    sql = "\n".join(l for l in sql.splitlines() if not l.lstrip().startswith("--"))
    statements = [s for s in sql.split(";") if "SELECT" in s]
    with sqlite3.connect(db) as conn:
        return [conn.execute(s).fetchall() for s in statements]


def _analysis_db(tmp_path):
    """3 users. ids 1..7 -> days Fri,Sat,Sun,Mon,Tue,Wed,Thu (epoch day 0 is a Thursday)."""
    users = [{"id": i, "name": f"U{i}"} for i in (1, 2, 3)]
    long_, short = "x" * 200, "y" * 10
    raw_posts = [
        {"id": 1, "userId": 1, "title": "tt", "body": long_},      # Fri lengthy
        {"id": 2, "userId": 1, "title": "tt", "body": short},      # Sat
        {"id": 3, "userId": 2, "title": "tt", "body": "z" * 300},  # Sun lengthy
        {"id": 8, "userId": 2, "title": "tt", "body": long_},      # Fri lengthy
        {"id": 4, "userId": 3, "title": "tt", "body": short},      # Mon
    ]
    u = td.transform_users(users)
    p = td.transform_posts(raw_posts)
    db = tmp_path / "a.db"
    ld.load_all(db, u, p, td.enrich_posts(p, u), prefix="xx_")
    return db


def test_sql_top5_avg_and_weekday(tmp_path):
    q1, q2, q3 = _run_queries(_analysis_db(tmp_path), "xx_")
    assert q1 == [(2, "U2", 300), (1, "U1", 200), (3, "U3", 10)]
    assert q2 == [(2, "U2", 252.0), (1, "U1", 107.0), (3, "U3", 12.0)]
    assert q3 == [("Friday", 2)]          # posts 1 and 8 are both Fridays
