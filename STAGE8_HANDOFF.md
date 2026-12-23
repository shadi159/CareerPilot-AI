# Stage 8 — Skill Gap & Courses

GET /api/v1/analyses/{analysis_id}/jobs/{job_id}/learning returns a personalized
learning plan for a reviewed profile and active listing, including the exact
profile revision, gaps, free-to-read official learning materials and uncovered
skills. The catalog is versioned, curated and deterministic. It recommends
resources greedily by the number of remaining skill mentions they cover without
duplicates. It never enrolls, buys, creates accounts or claims that an unknown
skill is absent. The catalog includes university courses and official tutorials
(labeled as such). It is not an exhaustive search engine; current course access
and optional credential/account/compute terms must be checked at source.
