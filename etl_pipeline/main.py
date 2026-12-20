"""ETL entry point: JSONPlaceholder -> transform -> SQLite.

Run from the repository root:
    python etl_pipeline/main.py --prefix js_ --db blog.db
"""
import argparse
import logging
import sys

import api_client
import load_to_database
import transform_data

logger = logging.getLogger("etl")


def run_etl(db_path, prefix, fixture_dir=None):
    # Extract
    if fixture_dir:
        raw_posts = api_client.read_fixture("posts", fixture_dir)
        raw_users = api_client.read_fixture("users", fixture_dir)
    else:
        session = api_client.build_session()
        raw_posts = api_client.fetch_posts(session=session)
        raw_users = api_client.fetch_users(session=session)

    # Transform
    users = transform_data.transform_users(raw_users)
    posts = transform_data.transform_posts(raw_posts)
    enriched = transform_data.enrich_posts(posts, users)

    # Load
    load_to_database.load_all(db_path, users, posts, enriched, prefix=prefix)
    return {"users": len(users), "posts": len(posts), "enriched_posts": len(enriched)}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="JSONPlaceholder -> SQLite ETL")
    parser.add_argument("--db", default="blog.db", help="SQLite file to write (default: blog.db)")
    parser.add_argument("--prefix", default=load_to_database.DEFAULT_PREFIX,
                        help="table prefix = your initials, e.g. js_ (default: %(default)s)")
    parser.add_argument("--fixture-dir", help="read posts.json/users.json from this folder instead of the API")
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    logging.basicConfig(level=args.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logger.info("ETL Job Started")
    try:
        counts = run_etl(args.db, args.prefix, args.fixture_dir)
    except (api_client.ApiError, ValueError) as exc:
        logger.error("ETL Job Failed: %s", exc)
        return 1
    except Exception:
        logger.exception("ETL Job Failed with an unexpected error")
        return 1
    logger.info("ETL Job Finished: %s", counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
