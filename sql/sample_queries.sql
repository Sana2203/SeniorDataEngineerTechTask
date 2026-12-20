-- Analysis queries (SQLite). Tables use the default prefix `xx_`; if you ran the ETL
-- with another prefix, replace it, e.g.:  sed 's/xx_/js_/g' sql/sample_queries.sql
-- Run:  sqlite3 blog.db < sql/sample_queries.sql

-- 1. Top 5 users that post the longest posts (excluding the title).
--    A user's "longest post" = their max body length. Ties broken by user id.
SELECT
    u.id                  AS user_id,
    u.name                AS user_name,
    MAX(LENGTH(p.body))   AS longest_body_length
FROM xx_posts AS p
JOIN xx_users AS u ON u.id = p.user_id
GROUP BY u.id, u.name
ORDER BY longest_body_length DESC, u.id
LIMIT 5;

-- 2. Average post length (title + body) for those same top 5 users.
WITH top_users AS (
    SELECT user_id
    FROM xx_posts
    GROUP BY user_id
    ORDER BY MAX(LENGTH(body)) DESC, user_id
    LIMIT 5
)
SELECT
    u.id   AS user_id,
    u.name AS user_name,
    ROUND(AVG(LENGTH(p.title) + LENGTH(p.body)), 2) AS avg_post_length
FROM xx_posts AS p
JOIN top_users AS t ON t.user_id = p.user_id
JOIN xx_users  AS u ON u.id = p.user_id
GROUP BY u.id, u.name
ORDER BY avg_post_length DESC, u.id;

-- 3. Day of the week with the most `lengthy` posts.
--    Mock created date = UNIX epoch + post id days (id 1 -> 1970-01-02, a Friday).
--    RANK() keeps every weekday that ties for first place.
WITH lengthy_by_day AS (
    SELECT
        CAST(strftime('%w', p.id * 86400, 'unixepoch') AS INTEGER) AS dow,
        COUNT(*) AS lengthy_posts
    FROM xx_posts AS p
    WHERE p.status = 'lengthy'
    GROUP BY dow
),
ranked AS (
    SELECT dow, lengthy_posts, RANK() OVER (ORDER BY lengthy_posts DESC) AS rnk
    FROM lengthy_by_day
)
SELECT
    CASE dow WHEN 0 THEN 'Sunday' WHEN 1 THEN 'Monday' WHEN 2 THEN 'Tuesday'
             WHEN 3 THEN 'Wednesday' WHEN 4 THEN 'Thursday' WHEN 5 THEN 'Friday'
             WHEN 6 THEN 'Saturday' END AS day_of_week,
    lengthy_posts
FROM ranked
WHERE rnk = 1;
