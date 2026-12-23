"""Run from backend: python -m app.jobs.sync path/to/boards.json."""
import argparse
from pathlib import Path
from app.core.database import SessionLocal
from app.core.config import settings
from app.automation.make_pull import fetch_through_make
from .discovery import fetch
from app.automation.job_refresh import load_boards
from .repository import refresh

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--via-make", action="store_true", help="Use the configured Make custom webhook")
    args = parser.parse_args()
    if args.via_make and (settings.MAKE_WEBHOOK_URL is None or settings.MAKE_WEBHOOK_KEY is None):
        parser.error("Configure MAKE_WEBHOOK_URL and MAKE_WEBHOOK_KEY in the local environment")
    try:
        boards=load_boards(args.config)
    except (ValueError,OSError):
        parser.error("Invalid board configuration; use 1–20 unique boards")
    failed = False
    for board in boards:
        try:
            postings = (fetch_through_make(board, settings.MAKE_WEBHOOK_URL.get_secret_value(),
                                          settings.MAKE_WEBHOOK_KEY.get_secret_value())
                        if args.via_make else fetch(board))
            with SessionLocal() as session:
                count = refresh(session, board, postings)
            print(f"{board.provider}/{board.slug}: {count} open postings")
        except Exception as exc:
            failed = True
            print(f"{board.provider}/{board.slug}: refresh failed ({type(exc).__name__})")
    return int(failed)

if __name__ == "__main__":
    raise SystemExit(main())
