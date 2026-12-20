"""Run sql/sample_queries.sql against the ETL database (no sqlite3 CLI needed).

    python etl_pipeline/run_analysis.py --db blog.db --prefix js_
"""
import argparse
import sqlite3
from pathlib import Path

import load_to_database

QUERIES = Path(__file__).resolve().parent.parent / "sql" / "sample_queries.sql"


def run(db_path, prefix):
    load_to_database.validate_prefix(prefix)
    sql = QUERIES.read_text(encoding="utf-8").replace("xx_", prefix)
    sql = "\n".join(l for l in sql.splitlines() if not l.lstrip().startswith("--"))
    with sqlite3.connect(db_path) as conn:
        for number, stmt in enumerate((s for s in sql.split(";") if s.strip()), start=1):
            cur = conn.execute(stmt)
            print(f"-- Query {number}")
            print(" | ".join(d[0] for d in cur.description))
            for row in cur.fetchall():
                print(" | ".join(str(v) for v in row))
            print()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="blog.db")
    p.add_argument("--prefix", default=load_to_database.DEFAULT_PREFIX)
    a = p.parse_args()
    run(a.db, a.prefix)
