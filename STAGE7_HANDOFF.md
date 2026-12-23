# Stage 7 — AI matching

`GET /api/v1/analyses/{analysis_id}/matches` ranks active catalog jobs for the
authenticated owner of a completed, currently reviewed profile. The skill score
is the fraction of recognizable job skill mentions confirmed by the user.
Mentions are evidence, not necessarily mandatory requirements. Missing means
not confirmed, not proven absent. Unknown coverage is null. The response gives
the profile revision, matched and missing skills, and explicitly reports
whether the latest-first candidate pool is truncated (bounded to 100).

Optional `method=hybrid` combines 80% skill coverage and 20% clipped cosine
similarity between confirmed skill names and job titles using Stage 5's pinned
multilingual E5 offline encoder. It does not send CVs or any other data to an AI
provider; the model must be provisioned locally as described in README.
Unavailable model returns 503 rather than substituting a hidden score. Scores
are uncalibrated heuristics, not hiring probabilities or eligibility judgments.
Region, location, workplace and age filters apply before ranking.

Final enhancements: ranking accepts technology/title query and conservative
junior-title filters. Hybrid mode considers job title plus a bounded text
excerpt. Experience and education mentions are extracted as evidence for
manual review, not silently converted into mandatory criteria or inaccurate
years-of-experience estimates; the score remains explicitly skill-based.
