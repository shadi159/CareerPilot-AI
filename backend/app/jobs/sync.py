"""Run from backend: python -m app.jobs.sync path/to/boards.json."""
import argparse
import json
from pathlib import Path
from app.core.database import SessionLocal
from .discovery import Board, fetch
from .repository import refresh

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    boards = [Board.model_validate(row) for row in json.loads(args.config.read_text(encoding="utf-8"))]
    if len(boards) > 100:
        parser.error("Maximum 100 boards per invocation")
    failed = False
    for board in boards:
        try:
            postings = fetch(board)
            with SessionLocal() as session:
                count = refresh(session, board, postings)
            print(f"{board.provider}/{board.slug}: {count} open postings")
        except Exception as exc:
            failed = True
            print(f"{board.provider}/{board.slug}: refresh failed ({type(exc).__name__})")
    return int(failed)

if __name__ == "__main__":
    raise SystemExit(main())
