"""Transactional board refresh; failed downloads never expire existing records."""
from datetime import datetime, timezone
from sqlalchemy import update, text
from sqlalchemy.dialects.postgresql import insert
from app.models.job import Job
from .discovery import Board, Posting

def refresh(db, board: Board, postings: list[Posting]) -> int:
    timestamp = datetime.now(timezone.utc)
    # Serialize refreshes of the same board for the duration of the transaction.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
               {"key": f"jobs:{board.provider}:{board.slug}"})
    # Coordinate with verified-lead imports for exact URL deduplication.
    db.execute(text("SELECT pg_advisory_xact_lock(724985012)"))
    try:
        scope = (Job.provider == board.provider, Job.board == board.slug)
        db.execute(update(Job).where(*scope).values(active=False))
        for posting in postings:
            values = posting.model_dump()
            values.update(provider=board.provider, board=board.slug, company=board.company,
                          seen_at=timestamp, active=True)
            stmt = insert(Job).values(**values)
            changes = {key: getattr(stmt.excluded, key) for key in values
                       if key not in {"provider", "board", "external_id"}}
            db.execute(stmt.on_conflict_do_update(constraint="uq_jobs_source_id", set_=changes))
            db.execute(update(Job).where(Job.provider=="verified", Job.url==posting.url).values(active=False))
        db.commit()
        return len(postings)
    except Exception:
        db.rollback()
        raise
