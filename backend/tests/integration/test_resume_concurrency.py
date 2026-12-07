
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, text
from sqlalchemy.orm import sessionmaker

from app.models import User
from app.schemas import ResumeBase
from app.services.resume_service import (
    MAX_RESUMES_PER_USER,
    ResumeLimitExceededError,
    count_user_resumes,
    create_resume,
    delete_resume,
)


@pytest.fixture
def concurrent_session_factory(test_engine):
    with test_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        assert database_name == "careerpilot_test_db"

    return sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )


@pytest.fixture
def concurrent_owner(concurrent_session_factory):
    owner_id = uuid4()

    try:
        with concurrent_session_factory() as db:
            user = User(
                id=owner_id,
                email=f"{owner_id.hex}@example.com",
                full_name="Concurrency Test User",
                password_hash="unused-test-hash",
                is_active=True,
            )

            db.add(user)
            db.commit()

        yield owner_id

    finally:
        with concurrent_session_factory() as db:
            db.execute(
                delete(User).where(
                    User.id == owner_id
                )
            )

            db.commit()


@pytest.fixture
def resume_content():
    return b"Concurrency test resume content"


@pytest.fixture
def resume_metadata(resume_content):
    return ResumeBase(
        original_filename="resume.pdf",
        file_extension="pdf",
        mime_type="application/pdf",
        file_size=len(resume_content),
    )



def seed_resumes(
    session_factory,
    owner_id,
    metadata,
    content,
    count,
):
    with session_factory() as db:
        for _ in range(count):
            create_resume(
                db=db,
                user_id=owner_id,
                metadata=metadata,
                file_content=content,
            )


def get_resume_count(session_factory, owner_id):
    with session_factory() as db:
        return count_user_resumes(
            db,
            owner_id,
        )


def run_concurrently(worker, workers=2):
    barrier = Barrier(workers)

    with ThreadPoolExecutor(
        max_workers=workers
    ) as executor:

        futures = [
            executor.submit(worker, barrier)
            for _ in range(workers)
        ]

        return [
            future.result(timeout=30)
            for future in futures
        ]


def configure_transaction(db):
    db.execute(
        text(
            "SET TRANSACTION ISOLATION LEVEL "
            "READ COMMITTED"
        )
    )

    db.execute(
        text("SET LOCAL lock_timeout = '5s'")
    )

    db.execute(
        text("SET LOCAL statement_timeout = '10s'")
    )



# Concurrent Upload Tests


@pytest.mark.parametrize(
    "initial_count, expected_success, expected_rejected",
    [
        (0, 2, 0),
        (MAX_RESUMES_PER_USER - 1, 1, 1),
        (MAX_RESUMES_PER_USER, 0, 2),
    ],
)
def test_concurrent_resume_uploads(
    concurrent_session_factory,
    concurrent_owner,
    resume_metadata,
    resume_content,
    initial_count,
    expected_success,
    expected_rejected,
):
    owner_id = concurrent_owner

    seed_resumes(
        concurrent_session_factory,
        owner_id,
        resume_metadata,
        resume_content,
        initial_count,
    )

    assert get_resume_count(
        concurrent_session_factory,
        owner_id,
    ) == initial_count

    def upload_worker(barrier):
        with concurrent_session_factory() as db:
            configure_transaction(db)

            barrier.wait(timeout=10)

            try:
                resume = create_resume(
                    db=db,
                    user_id=owner_id,
                    metadata=resume_metadata,
                    file_content=resume_content,
                )

                return ("success", resume.id)

            except ResumeLimitExceededError:
                return ("rejected", None)

    results = run_concurrently(upload_worker)

    statuses = [
        result[0]
        for result in results
    ]

    successful_ids = [
        result[1]
        for result in results
        if result[0] == "success"
    ]

    assert statuses.count(
        "success"
    ) == expected_success

    assert statuses.count(
        "rejected"
    ) == expected_rejected

    assert len(set(successful_ids)) == expected_success

    final_count = get_resume_count(
        concurrent_session_factory,
        owner_id,
    )

    assert final_count == (
        initial_count + expected_success
    )

    assert final_count <= MAX_RESUMES_PER_USER



# Concurrent Delete Tests


def test_concurrent_delete_same_resume(
    concurrent_session_factory,
    concurrent_owner,
    resume_metadata,
    resume_content,
):
    owner_id = concurrent_owner

    with concurrent_session_factory() as db:
        resume = create_resume(
            db=db,
            user_id=owner_id,
            metadata=resume_metadata,
            file_content=resume_content,
        )

        resume_id = resume.id

    assert get_resume_count(
        concurrent_session_factory,
        owner_id,
    ) == 1

    def delete_worker(barrier):
        with concurrent_session_factory() as db:
            configure_transaction(db)

            barrier.wait(timeout=10)

            return delete_resume(
                db=db,
                resume_id=resume_id,
                user_id=owner_id,
            )

    results = run_concurrently(delete_worker)

    assert results.count(True) == 1
    assert results.count(False) == 1

    assert get_resume_count(
        concurrent_session_factory,
        owner_id,
    ) == 0
