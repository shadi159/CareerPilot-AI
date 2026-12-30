
"""Geographic integration tests for matching and learning."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import pymupdf
import pytest
from sqlalchemy import select

from app.jobs.discovery import Board, Posting
from app.jobs.repository import refresh
from app.models.job import Job
from app.services.analysis_service import process_analysis
from test_resumes import create_authenticated_user


@pytest.fixture
def reviewed_profile(client, db_session):
    owner = create_authenticated_user(client)
    headers = owner["headers"]

    with pymupdf.open() as pdf:
        pdf.new_page().insert_text(
            (40, 40),
            "Example Person\nSkills: Python",
        )
        data = pdf.tobytes()

    uploaded = client.post(
        "/api/v1/resumes",
        headers=headers,
        files={"file": ("cv.pdf", data, "application/pdf")},
    )

    assert uploaded.status_code == 201

    requested = client.post(
        f"/api/v1/resumes/{uploaded.json()['id']}/analyses",
        headers=headers,
    )

    assert requested.status_code == 202

    assert process_analysis(
        db_session,
        UUID(requested.json()["id"]),
    )

    path = requested.headers["location"]

    response = client.get(
        path + "/profile",
        headers=headers,
    )

    assert response.status_code == 200

    profile = response.json()

    profile["profile_data"]["skills"][0][
        "review_status"
    ] = "confirmed"

    assert client.put(
        path + "/profile",
        headers=headers,
        json={
            "revision": 1,
            "profile_data": profile["profile_data"],
        },
    ).status_code == 200

    assert client.post(
        path + "/profile/confirm",
        headers=headers,
        json={"revision": 2},
    ).status_code == 200

    return headers, path


@pytest.fixture
def matching_catalog(db_session):
    board = Board(
        provider="ashby",
        slug="matching-geographic-test",
        company="Synthetic",
    )

    now = datetime.now(timezone.utc)

    cases = [
        ("north", "Haifa", "hybrid", now),
        ("north-he", "יקנעם", "onsite", now),
        ("center", "Tel Aviv", "hybrid", now),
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
            url=f"https://example.com/matching/{key}",
            published_at=date,
        )
        for key, location, workplace, date in cases
    ]

    refresh(db_session, board, postings)


def get_matches(client, reviewed_profile, **params):
    headers, path = reviewed_profile

    response = client.get(
        path + "/matches",
        headers=headers,
        params=params,
    )

    assert response.status_code == 200

    return response.json()["items"]


def match_keys(items):
    return {
        item["job"]["title"].removeprefix(
            "Python Developer "
        )
        for item in items
    }


def test_matching_israel_only(
    client,
    reviewed_profile,
    matching_catalog,
):
    items = get_matches(client, reviewed_profile)

    assert match_keys(items) == {
        "north",
        "north-he",
        "center",
        "remote-il",
        "unknown-date",
        "old",
    }


def test_matching_north_only(
    client,
    reviewed_profile,
    matching_catalog,
):
    items = get_matches(
        client,
        reviewed_profile,
        region="north_israel",
    )

    assert match_keys(items) == {
        "north",
        "north-he",
        "unknown-date",
        "old",
    }


def test_matching_remote_israel_only(
    client,
    reviewed_profile,
    matching_catalog,
):
    items = get_matches(
        client,
        reviewed_profile,
        workplace="remote",
    )

    assert match_keys(items) == {"remote-il"}


def test_matching_combined_filters(
    client,
    reviewed_profile,
    matching_catalog,
):
    items = get_matches(
        client,
        reviewed_profile,
        region="north_israel",
        workplace="hybrid",
        max_age_days=14,
    )

    assert match_keys(items) == {
        "north",
        "unknown-date",
    }


def test_matching_foreign_location(
    client,
    reviewed_profile,
    matching_catalog,
):
    assert get_matches(
        client,
        reviewed_profile,
        location="Taiwan",
    ) == []


def test_geographic_filter_before_candidate_limit(
    client,
    db_session,
    reviewed_profile,
):
    board = Board(
        provider="ashby",
        slug="matching-candidate-limit",
        company="Synthetic",
    )

    now = datetime.now(timezone.utc)

    foreign_jobs = [
        Posting(
            external_id=f"foreign-{i}",
            title=f"Python Developer foreign-{i}",
            location="New York, USA",
            description="Python",
            url=f"https://example.com/foreign/{i}",
            published_at=now,
        )
        for i in range(105)
    ]

    israel_job = Posting(
        external_id="israel",
        title="Python Developer israel",
        location="Haifa",
        description="Python",
        url="https://example.com/matching/israel",
        published_at=now - timedelta(days=1),
    )

    refresh(
        db_session,
        board,
        foreign_jobs + [israel_job],
    )

    items = get_matches(
        client,
        reviewed_profile,
        limit=1,
    )

    assert match_keys(items) == {"israel"}


@pytest.mark.parametrize(
    "key",
    ["taiwan", "usa", "remote-us", "remote-unknown", "unknown"],
)
def test_foreign_job_learning_blocked(
    client,
    db_session,
    reviewed_profile,
    matching_catalog,
    key,
):
    headers, path = reviewed_profile

    job = db_session.scalar(
        select(Job).where(
            Job.title == f"Python Developer {key}"
        )
    )

    assert job is not None

    response = client.get(
        path + f"/jobs/{job.id}/learning",
        headers=headers,
    )

    assert response.status_code == 404


def test_israeli_job_learning_allowed(
    client,
    db_session,
    reviewed_profile,
    matching_catalog,
):
    headers, path = reviewed_profile

    job = db_session.scalar(
        select(Job).where(
            Job.title == "Python Developer north"
        )
    )

    assert job is not None

    response = client.get(
        path + f"/jobs/{job.id}/learning",
        headers=headers,
    )

    assert response.status_code == 200
