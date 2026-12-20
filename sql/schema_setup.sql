-- SQLite schema for the ETL. `{prefix}` is replaced by the pipeline (default `xx_`).
-- Every statement is idempotent so the pipeline can be re-run safely.

CREATE TABLE IF NOT EXISTS {prefix}users (
    id                   INTEGER PRIMARY KEY,
    name                 TEXT,
    username             TEXT,
    email                TEXT,
    phone                TEXT,
    website              TEXT,
    address_street       TEXT,
    address_suite        TEXT,
    address_city         TEXT,
    address_zipcode      TEXT,
    address_geo_lat      REAL,
    address_geo_lng      REAL,
    company_name         TEXT,
    company_catch_phrase TEXT,
    company_bs           TEXT
);

CREATE TABLE IF NOT EXISTS {prefix}posts (
    id      INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    title   TEXT    NOT NULL,
    body    TEXT    NOT NULL,
    status  TEXT    NOT NULL CHECK (status IN ('lengthy', 'concise'))
);
CREATE INDEX IF NOT EXISTS idx_{prefix}posts_user_id ON {prefix}posts (user_id);

-- Posts combined with their author's details (the "enriched post records").
CREATE TABLE IF NOT EXISTS {prefix}enriched_posts (
    post_id           INTEGER PRIMARY KEY,
    user_id           INTEGER NOT NULL,
    title             TEXT    NOT NULL,
    body              TEXT    NOT NULL,
    status            TEXT    NOT NULL CHECK (status IN ('lengthy', 'concise')),
    user_name         TEXT,
    user_username     TEXT,
    user_email        TEXT,
    user_phone        TEXT,
    user_website      TEXT,
    user_city         TEXT,
    user_company_name TEXT
);
