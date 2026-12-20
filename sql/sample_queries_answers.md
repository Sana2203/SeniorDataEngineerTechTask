# Analysis Challenge – SQL Answers

Queries live in [`sample_queries.sql`](sample_queries.sql) (SQLite). They are written with the placeholder prefix `xx_`; the results below were produced with the table prefix `ca_` by running `python etl_pipeline/run_analysis.py --db blog.db --prefix ca_`, which swaps the prefix in automatically. The queries below show `ca_`.

## Interpretation notes
- "Length" = `LENGTH()` in characters. Post length incl. title = `LENGTH(title) + LENGTH(body)`.
- Q1: a user's "longest post" is their **maximum** body length; users are ranked by it (ties go to the lower user id).
- Q3: created date = `1970-01-01 + id days` (`strftime('%w', id * 86400, 'unixepoch')`). Post id 1 is 1970-01-02, a Friday. `RANK()` returns every weekday that ties for first.

## 1. Top 5 users that post the longest posts (excluding title)
```sql
SELECT u.id AS user_id, u.name AS user_name, MAX(LENGTH(p.body)) AS longest_body_length
FROM ca_posts AS p
JOIN ca_users AS u ON u.id = p.user_id
GROUP BY u.id, u.name
ORDER BY longest_body_length DESC, u.id
LIMIT 5;
```
| user_id | user_name | longest_body_length |
|---|---|---|
| 2 | Ervin Howell | 225 |
| 7 | Kurtis Weissnat | 218 |
| 10 | Clementina DuBuque | 215 |
| 4 | Patricia Lebsack | 212 |
| 1 | Leanne Graham | 206 |

## 2. Average post length (title + body) for those users
```sql
WITH top_users AS (
    SELECT user_id FROM ca_posts
    GROUP BY user_id
    ORDER BY MAX(LENGTH(body)) DESC, user_id
    LIMIT 5
)
SELECT u.id AS user_id, u.name AS user_name,
       ROUND(AVG(LENGTH(p.title) + LENGTH(p.body)), 2) AS avg_post_length
FROM ca_posts AS p
JOIN top_users AS t ON t.user_id = p.user_id
JOIN ca_users  AS u ON u.id = p.user_id
GROUP BY u.id, u.name
ORDER BY avg_post_length DESC, u.id;
```
| user_id | user_name | avg_post_length |
|---|---|---|
| 4 | Patricia Lebsack | 217.4 |
| 2 | Ervin Howell | 202.9 |
| 7 | Kurtis Weissnat | 200.9 |
| 1 | Leanne Graham | 198.3 |
| 10 | Clementina DuBuque | 190.1 |

## 3. Weekday with the most `lengthy` posts
```sql
WITH lengthy_by_day AS (
    SELECT CAST(strftime('%w', p.id * 86400, 'unixepoch') AS INTEGER) AS dow,
           COUNT(*) AS lengthy_posts
    FROM ca_posts AS p
    WHERE p.status = 'lengthy'
    GROUP BY dow
),
ranked AS (
    SELECT dow, lengthy_posts, RANK() OVER (ORDER BY lengthy_posts DESC) AS rnk
    FROM lengthy_by_day
)
SELECT CASE dow WHEN 0 THEN 'Sunday' WHEN 1 THEN 'Monday' WHEN 2 THEN 'Tuesday'
                WHEN 3 THEN 'Wednesday' WHEN 4 THEN 'Thursday' WHEN 5 THEN 'Friday'
                WHEN 6 THEN 'Saturday' END AS day_of_week,
       lengthy_posts
FROM ranked WHERE rnk = 1;
```
| day_of_week | lengthy_posts |
|---|---|
| Wednesday | 12 |