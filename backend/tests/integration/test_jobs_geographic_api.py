
"""API integration tests for Israeli job market filtering."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, func

from app.jobs.discovery import Board, Posting
from app.jobs.repository import refresh
from app.models.job import Job
from test_resumes import create_authenticated_user


@pytest.fixture
def geographic_catalog(client, db_session):
    owner = create_authenticated_user(client)

    board = Board(
        provider="ashby",
        slug="geographic-api-test",
        company="Synthetic",
    )

    now = datetime.now(timezone.utc)

    cases = [
        ("north", "Haifa", "hybrid", now),
        ("north-he", "יקנעם", "onsite", now),
        ("center", "Tel Aviv", "hybrid", now),
        ("south", "Beer Sheva", "onsite", now),
        ("remote-il", "Remote - Israel", "remote", now),
        ("unknown-date", "Haifa", "hybrid", None),
        ("old", "Haifa", "hybrid", now - timedelta(days=30)),
        ("taiwan", "Taipei, Taiwan", "onsite", now),
        ("usa", "New York, USA", "hybrid", now),
        ("remote-us", "Remote - USA", "remote", now),
        ("remote-unknown", "Remote", "remote", now),
        ("unknown", "Unknown", "unknown", now),
    ]

    postings = [
        Posting(
            external_id=key,
            title=f"Python Developer {key}",
            location=location,
            workplace=workplace,
            description="Python",
            url=f"https://example.com/jobs/{key}",
            published_at=date,
        )
        for key, location, workplace, date in cases
    ]

    refresh(db_session, board, postings)

    return owner["headers"]


def get_jobs(client, headers, **params):
    response = client.get(
        "/api/v1/jobs",
        headers=headers,
        params=params,
    )

    assert response.status_code == 200
    return response.json()


def job_keys(jobs):
    return {
        job["title"].removeprefix("Python Developer ")
        for job in jobs
    }


def test_default_israel_only(client, geographic_catalog):
    jobs = get_jobs(client, geographic_catalog)

    assert job_keys(jobs) == {
        "north",
        "north-he",
        "center",
        "south",
        "remote-il",
        "unknown-date",
        "old",
    }


def test_north_israel_only(client, geographic_catalog):
    jobs = get_jobs(
        client,
        geographic_catalog,
        region="north_israel",
    )

    assert job_keys(jobs) == {
        "north",
        "north-he",
        "unknown-date",
        "old",
    }


@pytest.mark.parametrize(
    "location",
    ["Taiwan", "USA", "New York", "Unknown"],
)
def test_foreign_location_search(
    client,
    geographic_catalog,
    location,
):
    assert get_jobs(
        client,
        geographic_catalog,
        location=location,
    ) == []


def test_israeli_city_search(client, geographic_catalog):
    jobs = get_jobs(
        client,
        geographic_catalog,
        location="Tel Aviv",
    )

    assert job_keys(jobs) == {"center"}


def test_remote_israel_only(client, geographic_catalog):
    jobs = get_jobs(
        client,
        geographic_catalog,
        workplace="remote",
    )

    assert job_keys(jobs) == {"remote-il"}


def test_combined_filters(client, geographic_catalog):
    jobs = get_jobs(
        client,
        geographic_catalog,
        region="north_israel",
        workplace="hybrid",
        max_age_days=14,
        query="Python",
    )

    assert job_keys(jobs) == {
        "north",
        "unknown-date",
    }


def test_geographic_filter_before_pagination(
    client,
    geographic_catalog,
):
    all_jobs = get_jobs(client, geographic_catalog)

    assert len(all_jobs) == 7

    collected = []

    for offset in range(0, 7, 2):
        page = get_jobs(
            client,
            geographic_catalog,
            limit=2,
            offset=offset,
        )

        assert len(page) == min(2, 7 - offset)
        collected.extend(page)

    collected_ids = [job["id"] for job in collected]

    assert len(collected_ids) == 7
    assert len(set(collected_ids)) == 7

    assert set(collected_ids) == {
        job["id"] for job in all_jobs
    }

    assert get_jobs(
        client,
        geographic_catalog,
        limit=2,
        offset=7,
    ) == []


def test_foreign_job_direct_access_blocked(
    client,
    db_session,
    geographic_catalog,
):
    foreign_job = db_session.scalar(
        select(Job).where(
            Job.title == "Python Developer taiwan"
        )
    )

    assert foreign_job is not None

    response = client.get(
        f"/api/v1/jobs/{foreign_job.id}",
        headers=geographic_catalog,
    )

    assert response.status_code == 404


def test_israeli_job_direct_access_allowed(
    client,
    db_session,
    geographic_catalog,
):
    israeli_job = db_session.scalar(
        select(Job).where(
            Job.title == "Python Developer north"
        )
    )

    assert israeli_job is not None

    response = client.get(
        f"/api/v1/jobs/{israeli_job.id}",
        headers=geographic_catalog,
    )

    assert response.status_code == 200


def test_foreign_jobs_preserved_in_database(
    client,
    db_session,
    geographic_catalog,
):
    jobs = get_jobs(client, geographic_catalog)

    total = db_session.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.active.is_(True))
    )

    assert total == 12
    assert len(jobs) == 7
