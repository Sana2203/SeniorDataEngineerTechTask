# Senior Data Engineer Tech Task – JSONPlaceholder ETL

Extracts `/posts` and `/users` from [JSONPlaceholder](https://jsonplaceholder.typicode.com/), transforms them, and loads them into a local **SQLite** database, followed by three SQL analysis queries.

## Setup
```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r etl_pipeline/requirements.txt
```
Python 3.9+ (SQLite 3.25+ is needed for window functions; bundled with modern Python).

## Run
Run everything from the repository root. **Use your own initials as the table prefix** (the task asks for e.g. `js_`):
```bash
python etl_pipeline/main.py --prefix js_ --db blog.db          # live API
python etl_pipeline/main.py --prefix js_ --db blog.db --fixture-dir _evidence/sample_data   # offline
python etl_pipeline/run_analysis.py --db blog.db --prefix js_  # the 3 analysis queries
python -m pytest -v                                            # unit tests
```
The default prefix is `xx_`. `sql/sample_queries.sql` also uses `xx_`; to run it by hand with your prefix:
`sed 's/xx_/js_/g' sql/sample_queries.sql | sqlite3 blog.db` (or use `run_analysis.py`).

## Design
```
API ──extract──▶ transform ──▶ load (SQLite)
api_client.py   transform_data.py   load_to_database.py     orchestrated by main.py
```
| Step | What happens |
|---|---|
| Extract | `requests` session with retries/backoff on 429/5xx and a timeout. Non-list, non-JSON or HTTP-error responses raise `ApiError`. |
| Transform | Nested `address` / `geo` / `company` JSON flattened into columns. `status` = `lengthy` if `len(body) > 150`, else `concise`. Posts are left-joined to users on `userId` for enriched records. |
| Load | Tables `<prefix>users`, `<prefix>posts`, `<prefix>enriched_posts`, created from `sql/schema_setup.sql`. All writes are in one transaction using `INSERT OR REPLACE`, so re-runs are idempotent and a failure leaves no partial data. |

## Error handling
- Transient HTTP failures are retried; permanent ones exit with code 1 and a clear log line.
- Records that are not objects or lack an integer `id` (and `userId` for posts) are skipped and logged, not fatal.
- Missing title/body become `""`; missing nested address/company/geo become `NULL`; unparsable geo values become `NULL`.
- Posts whose `userId` has no matching user are kept, with `NULL` user columns, and a warning is logged.
- Table prefix is validated (`^[a-z][a-z0-9]*_$`) because it is used in SQL identifiers.

## Assumptions
- Post "length" is the character count (`LENGTH`) – body only for the `status` flag and Q1, title + body for Q2. Newlines in bodies count as characters.
- "Exceeds 150 characters" means strictly greater than 150.
- Q1: users are ranked by their single longest body; ties broken by lower user id. Q3: `RANK()` returns all weekdays tied for first. Details in [`sql/sample_queries_answers.md`](sql/sample_queries_answers.md).
- No foreign key is enforced on `posts.user_id` so orphan posts can still be loaded.
- Enriched posts are materialised as a table (rather than a view) so they can be queried directly.

## Tests (`test/`)
34 pytest tests, no network needed (HTTP is mocked): API client (success, HTTP/connection/JSON/shape errors, retry config, fixtures), transforms (status boundary at 150/151, flattening, bad records, orphans), loader (schema/columns, idempotency, rollback on failure, prefix validation), end-to-end run, exit codes, and the analysis SQL against hand-computed expectations.

## Evidence
See `_evidence/`. **Note:** See `_evidence/`: live ETL run log, analysis query output and unit test output.

## What I'd do with more time
- Incremental/ELT variant: land raw JSON in a staging table, build the enriched table with SQL.
- Pagination/`If-Modified-Since` handling for larger APIs, and a dead-letter table for rejected records instead of log-only.
- Data-quality checks (row counts vs. API, uniqueness) and a CI workflow running the tests.
- Swap SQLite for BigQuery/Postgres behind the same loader interface.

---

# Original task brief

## Introduction
This technical challenge is designed to test your expertise in Python and SQL for ETL. 

As a Senior Data Engineer, your task is to design a robust ETL pipeline to extract data from an open source API, carry out specified transformations (alternatively, transformations after loading), and load the data into a local database (open for your choice e.g. sqlite3) for analysis. Specifically, you will work with JSONPlaceholder (https://jsonplaceholder.typicode.com/) to simulate working with data from a simple blogging platform.

**!!! NOTE: You are not required to spend more than 1.5 Hrs on this task. You are not expected to fully complete this task in this timeframe so if you get stuck, simply proceed with another part of this task and note in your README what steps you would have taken to complete the task.**

## Getting Started
1. Read through all the instructions before starting.
2. Clone this repository. Placeholder directories and files have been created to get you started.
3. Set up a new Python virtual environment and install required dependencies.
4. Follow the instructions outlined in the [Task Details](#task-details) section.
   1. [ETL Challenge](#etl-challenge) - Build an ETL pipeline using Python and SQL.
   2. [Analysis Challenge](#analysis-challenge) - Write SQL queries to answer the posed questions
5. Write unit tests to cover your code.

## Task Details
### ETL Challenge

You may opt to use ELT processes instead of ETL. If you do, use your personal judgement on which steps should follow the 'Load' Step.

1. **Extract**: Retrieve all posts and user data from the `/posts` and `/users` endpoints of JSONPlaceholder API.
2. **Transform**:
   - Parse any embedded JSON structures into a format suitable for your database.
   - Add a computed `status` field to posts: if a post body exceeds 150 characters, set `status` to `lengthy`, and `concise` otherwise.
   - Combine posts with user details based on `userId` to create enriched post records.
3. **Load**:
   - In your database, load the data into table(s) prefixed with your initials, e.g. John Smith will create tables prefixed `js_` 

### Analysis Challenge
Write SQL queries to answer the following questions:
1. Find the top 5 users that post the longest posts (excl. the post title).
2. For each of these top 5 users, calculate their average post length (incl. the post title).
3. Identify the day of the week when the most `lengthy` posts are created (mock date using the `id` of posts as the day offset from the UNIX epoch).

Make sure that your queries can be run against the database created in the ETL.

## Deliverables
1. [ ] **Python ETL** - A Python ETL pipeline script `main.py` that is ready to run.
2. [ ] **Unit Tests** - A collection of unit tests for your ETL pipeline.
3. [ ] **SQL** - SQL schema creation file and any additional SQL query files.
4. [ ] **SQL Answers** - Answers to the SQL analysis challenge questions in a Markdown file, including the SQL queries used.
5. [ ] **Evidence** - Evidence of successful ETL processing, such as unit test outputs, screenshots, and data files.
6. [ ] **README** - A detailed README.md that includes all required documentation.
7. [ ] Any additional documentation you think would be helpful for understanding your approach.

## Evaluation Criteria
1. [ ] **Code Quality**: Efficient data manipulation with Python and SQL. Clear, well-structured code that follows best practice to a reasonable extent.
2. [ ] **SQL Proficiency**: Demonstrate query optimization and complexity in SQL through the analysis challenge.
3. [ ] **Error Handling**: Gracefully handle potential errors or irregularities in inputs.
4. [ ] **Testing**: Include unit tests to verify each part of the ETL process.
5. [ ] **Documentation**: A clear README.md that explains setup, execution, any assumptions made, and any other information you would include in a README.

## How To Submit Your Solution
Fork the repository.
Branch this repository following this format `applicant-[yourGithubUsername]`, e.g. user `john-smith` should create a branch `applicant-john-smith`. Commit your changes to your branch, and send a pull request to the main branch. We will review your submission and get back to you with our feedback.

Good luck!
