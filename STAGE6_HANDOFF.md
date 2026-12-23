# Stage 6 — job discovery

Public ATS import, no paid API or automatic applications. Configure an operator-owned
JSON file with entries such as {"provider":"greenhouse","slug":"company-board","company":"Company"}
or the corresponding Ashby board. From backend run `python -m app.jobs.sync job_boards.example.json`.
Use only actual company board slugs. Official public API documentation:
[Greenhouse](https://developers.greenhouse.io/job-board.html) and
[Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api).

Run `alembic upgrade head` first. Job records use stable provider/board/external ID,
transactional upsert and mark absent listings inactive only after a successful complete
board download. A failed source does not change the existing catalog. The authenticated
GET /api/v1/jobs supports title/company, location, workplace, age and pagination; GET
/api/v1/jobs/{id} returns plain text and the original posting URL. Unknown publication
dates are not replaced with refresh times; age filters exclude unknown/future dates.
Unknown workplace remains unknown. There is no arbitrary URL fetching or HTML rendering.
Coverage is limited to configured supported public boards; neither LinkedIn nor Workday
is scraped. Live listing availability can change; follow the original URL to verify.

The `region=north_israel` filter uses explicit Hebrew/English northern locality
aliases, and can be combined with the other filters. It is not a geocoding
service; ambiguous/missing locations are not classified as north.

Verification: Python 3.12, PostgreSQL 16.2 isolated test and development databases.
Migrated to revision 15b6e9a40123 with Alembic no-drift check. Live public API
smoke returned 6 Ashby Huskeys and 182 Greenhouse Astera Labs listings at test
time; these counts are not fixed expectations. Targeted API and normalization
tests pass; the final full-project regression remains for Stage 12.
